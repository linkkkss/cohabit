<script setup lang="ts" generic="T">
/**
 * DomeGallery —— React Bits `DomeGallery` 的 Vue 移植（去掉了 @use-gesture 依赖）。
 *
 * 原理照搬：把 `segments × segments` 的经纬网格铺成一个球面，每块用
 * rotateY/rotateX + translateZ(radius) 固定在自己的位置上，整颗球再
 * translateZ(-radius) 推回可视区；拖动时只改球的 rotateX/rotateY，
 * 所以 140 块卡片不会逐帧重排。
 *
 * 与 React 版的差别（本项目的需要）：
 * - 每一块的内容走 `#tile` 插槽（这里放寝室卡片，而不是图片）；
 * - 不做「点开放大」，点一下直接交给调用方（打开寝室详情）；
 * - 少内容时自动补位，而不是渲染一堆空块。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    items: T[]
    fit?: number
    fitBasis?: 'auto' | 'min' | 'max' | 'width' | 'height'
    minRadius?: number
    maxRadius?: number
    padFactor?: number
    overlayBlurColor?: string
    maxVerticalRotationDeg?: number
    dragSensitivity?: number
    segments?: number
    dragDampening?: number
    tileScale?: number
    /** 初始水平角，用来错开第一眼的位置 */
    startAngle?: number
  }>(),
  {
    fit: 0.8,
    fitBasis: 'auto',
    minRadius: 900,
    maxRadius: Infinity,
    padFactor: 0.25,
    overlayBlurColor: '#150e06',
    maxVerticalRotationDeg: 20,
    dragSensitivity: 20,
    segments: 28,
    dragDampening: 3,
    tileScale: 1.35,
    startAngle: 0,
  },
)

const emit = defineEmits<{ open: [item: T, el?: HTMLElement] }>()

const root = ref<HTMLElement | null>(null)
const sphere = ref<HTMLElement | null>(null)

const rotation = { x: 0, y: props.startAngle }
let raf = 0

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const wrapAngleSigned = (deg: number) => {
  const a = (((deg + 180) % 360) + 360) % 360
  return a - 180
}

/* ---------------- 网格 ---------------- */

/**
 * 列间距固定 2 个半格：`segments` 列正好绕一圈。
 * 原版把起点写死成 -37（只对 35~38 列成立），这里按列数居中。
 */
const slots = computed(() => {
  const seg = Math.max(6, Math.round(props.segments))
  const evenYs = [-4, -2, 0, 2, 4]
  const oddYs = [-3, -1, 1, 3]
  const out: { x: number; y: number; sizeX: number; sizeY: number }[] = []
  for (let i = 0; i < seg; i++) {
    const x = -(seg - 1) + i * 2
    const ys = i % 2 === 0 ? evenYs : oddYs
    for (const y of ys) out.push({ x, y, sizeX: 2, sizeY: 2 })
  }
  return out
})

/** 内容不够时循环补位，并且打散，避免同一种卡挨在一起 */
const tiles = computed(() => {
  const pool = props.items
  if (!pool.length) return []
  const used = slots.value.map((_, i) => pool[i % pool.length])
  for (let i = 1; i < used.length; i++) {
    if (used[i] === used[i - 1]) {
      const j = used.findIndex((item, k) => k > i && item !== used[i])
      if (j > i) [used[i], used[j]] = [used[j], used[i]]
    }
  }
  return slots.value.map((slot, i) => ({ ...slot, item: used[i], index: i }))
})

const unit = computed(() => 360 / Math.max(6, Math.round(props.segments)) / 2)

/* ---------------- 尺寸 ---------------- */

const radius = ref(props.minRadius)

function measure(): void {
  const el = root.value
  if (!el) return
  const w = Math.max(1, el.clientWidth)
  const h = Math.max(1, el.clientHeight)
  const minDim = Math.min(w, h)
  const maxDim = Math.max(w, h)
  const aspect = w / h

  let basis: number
  switch (props.fitBasis) {
    case 'min':
      basis = minDim
      break
    case 'max':
      basis = maxDim
      break
    case 'width':
      basis = w
      break
    case 'height':
      basis = h
      break
    default:
      basis = aspect >= 1.3 ? w : minDim
  }

  let r = basis * props.fit
  r = Math.min(r, h * 1.35)
  /** 900 的圆顶放进 390 宽的屏幕只剩巴掌大一块，窄屏按容器宽度收一收 */
  const floor = w < 720 ? Math.min(props.minRadius, w * 1.15) : props.minRadius
  r = clamp(r, floor, props.maxRadius)
  radius.value = Math.round(r)

  el.style.setProperty('--dg-radius', `${radius.value}px`)
  el.style.setProperty('--dg-pad', `${Math.max(8, Math.round(minDim * props.padFactor))}px`)
  el.style.setProperty('--dg-blur-color', props.overlayBlurColor)
  applyTransform()
}

let ro: ResizeObserver | null = null

function applyTransform(): void {
  const el = sphere.value
  if (!el) return
  el.style.transform = `translateZ(calc(var(--dg-radius) * -1)) rotateX(${rotation.x}deg) rotateY(${rotation.y}deg)`
}

/* ---------------- 拖动与惯性 ---------------- */

let dragging = false
let moved = false
let start = { x: 0, y: 0, rx: 0, ry: 0 }
let lastDragEndAt = 0
let lastMove = { t: 0, x: 0, y: 0, dx: 0, dy: 0 }
let pointerTarget: HTMLElement | null = null

function stopInertia(): void {
  if (raf) cancelAnimationFrame(raf)
  raf = 0
}

function startInertia(vx: number, vy: number): void {
  const MAX_V = 1.4
  let vX = clamp(vx, -MAX_V, MAX_V) * 80
  let vY = clamp(vy, -MAX_V, MAX_V) * 80
  let frames = 0
  const d = clamp(props.dragDampening ?? 0.6, 0, 1)
  const friction = 0.94 + 0.055 * d
  const stopAt = 0.015 - 0.01 * d
  const maxFrames = Math.round(90 + 270 * d)

  const step = () => {
    vX *= friction
    vY *= friction
    if (Math.abs(vX) < stopAt && Math.abs(vY) < stopAt) {
      raf = 0
      return
    }
    if (++frames > maxFrames) {
      raf = 0
      return
    }
    rotation.x = clamp(rotation.x - vY / 200, -props.maxVerticalRotationDeg, props.maxVerticalRotationDeg)
    rotation.y = wrapAngleSigned(rotation.y + vX / 200)
    applyTransform()
    raf = requestAnimationFrame(step)
  }

  stopInertia()
  raf = requestAnimationFrame(step)
}

function onPointerDown(e: PointerEvent): void {
  if (e.button !== 0) return
  stopInertia()
  dragging = true
  moved = false
  start = { x: e.clientX, y: e.clientY, rx: rotation.x, ry: rotation.y }
  lastMove = { t: performance.now(), x: e.clientX, y: e.clientY, dx: 0, dy: 0 }
  pointerTarget = e.currentTarget as HTMLElement
}

function onPointerMove(e: PointerEvent): void {
  if (!dragging) return
  const dx = e.clientX - start.x
  const dy = e.clientY - start.y
  if (!moved && dx * dx + dy * dy > 16) {
    moved = true
    try {
      pointerTarget?.setPointerCapture(e.pointerId)
    } catch {
      /* 合成事件下可能没有捕获 */
    }
  }
  if (!moved) return

  const nextX = clamp(start.rx - dy / props.dragSensitivity, -props.maxVerticalRotationDeg, props.maxVerticalRotationDeg)
  const nextY = wrapAngleSigned(start.ry + dx / props.dragSensitivity)
  rotation.x = nextX
  rotation.y = nextY
  applyTransform()

  const now = performance.now()
  const dt = Math.max(1, now - lastMove.t)
  lastMove = { t: now, x: e.clientX, y: e.clientY, dx: (e.clientX - lastMove.x) / dt, dy: (e.clientY - lastMove.y) / dt }
}

function onPointerUp(e: PointerEvent): void {
  if (!dragging) return
  dragging = false
  try {
    pointerTarget?.releasePointerCapture(e.pointerId)
  } catch {
    /* 忽略 */
  }
  if (moved) {
    lastDragEndAt = performance.now()
    const vx = lastMove.dx
    const vy = lastMove.dy
    if (Math.abs(vx) > 0.05 || Math.abs(vy) > 0.05) startInertia(vx, vy)
  }
}

function onTileClick(item: T, el?: HTMLElement): void {
  if (moved) return
  if (performance.now() - lastDragEndAt < 80) return
  emit('open', item, el)
}

function onWheel(e: WheelEvent): void {
  // 竖直滚动留给页面：只有横向滚轮（触控板横扫）才转圆顶
  if (Math.abs(e.deltaX) <= Math.abs(e.deltaY)) return
  e.preventDefault()
  rotation.y = wrapAngleSigned(rotation.y - e.deltaX / 6)
  applyTransform()
}

onMounted(() => {
  measure()
  applyTransform()
  if (typeof ResizeObserver !== 'undefined' && root.value) {
    ro = new ResizeObserver(measure)
    ro.observe(root.value)
  }
})

onBeforeUnmount(() => {
  stopInertia()
  ro?.disconnect()
})

watch(
  () => [props.fit, props.fitBasis, props.minRadius, props.maxRadius, props.segments],
  () => measure(),
)
</script>

<template>
  <div
    ref="root"
    class="dg-root"
    :style="{
      '--dg-segments': segments,
      '--dg-unit': `${unit}deg`,
      '--dg-tile-scale': tileScale,
    }"
  >
    <main
      class="dg-main"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerUp"
      @wheel="onWheel"
    >
      <div class="dg-stage">
        <div ref="sphere" class="dg-sphere">
          <div
            v-for="tile in tiles"
            :key="tile.index"
            class="dg-item"
            :style="{
              '--ox': tile.x,
              '--oy': tile.y,
              '--sx': tile.sizeX,
              '--sy': tile.sizeY,
            }"
          >
            <div
              class="dg-tile"
              role="link"
              tabindex="0"
              :aria-label="`查看寝室 ${tile.index + 1}`"
              @click="onTileClick(tile.item, $event.currentTarget as HTMLElement | undefined)"
              @keydown.enter="emit('open', tile.item)"
            >
              <slot name="tile" :item="tile.item" :index="tile.index" :x="tile.x" :y="tile.y" />
            </div>
          </div>
        </div>
      </div>

      <div class="dg-overlay" aria-hidden="true" />
      <div class="dg-overlay dg-overlay--blur" aria-hidden="true" />
      <div class="dg-fade dg-fade--top" aria-hidden="true" />
      <div class="dg-fade dg-fade--bottom" aria-hidden="true" />
    </main>
  </div>
</template>

<style scoped>
.dg-root {
  --dg-radius: 900px;
  --dg-pad: 72px;
  --dg-blur-color: #150e06;
  --dg-tile-scale: 1.35;
  --dg-circ: calc(var(--dg-radius) * 3.14);
  --dg-rot-y: calc(var(--dg-unit));
  --dg-rot-x: calc(var(--dg-unit));
  --dg-w: calc(var(--dg-circ) / var(--dg-segments) * var(--dg-tile-scale));
  --dg-h: calc(var(--dg-circ) / var(--dg-segments) * var(--dg-tile-scale));

  position: relative;
  width: 100%;
  height: 100%;
}

.dg-root * {
  box-sizing: border-box;
}

.dg-main {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  overflow: hidden;
  background: var(--dg-blur-color);
  touch-action: pan-y;
  user-select: none;
  -webkit-user-select: none;
  cursor: grab;
}

.dg-main:active {
  cursor: grabbing;
}

.dg-stage {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  perspective: calc(var(--dg-radius) * 2);
  perspective-origin: 50% 50%;
  contain: layout paint size;
}

.dg-sphere {
  position: relative;
  width: 0;
  height: 0;
  transform-style: preserve-3d;
  will-change: transform;
}

.dg-item {
  position: absolute;
  top: 0;
  left: 0;
  width: var(--dg-w);
  height: var(--dg-h);
  margin: calc(var(--dg-h) / -2) 0 0 calc(var(--dg-w) / -2);
  transform-style: preserve-3d;
  backface-visibility: hidden;
  transform: rotateY(calc(var(--dg-rot-y) * (var(--ox) + ((var(--sx) - 1) / 2))))
    rotateX(calc(var(--dg-rot-x) * (var(--oy) - ((var(--sy) - 1) / 2)))) translateZ(var(--dg-radius));
}

.dg-tile {
  position: absolute;
  inset: 5px;
  overflow: hidden;
  border-radius: var(--dg-tile-radius, 10px);
  backface-visibility: hidden;
  cursor: pointer;
  transition: transform 220ms ease;
  -webkit-tap-highlight-color: transparent;
}

.dg-tile:hover,
.dg-tile:focus-visible {
  transform: translateZ(14px);
}

.dg-tile:focus-visible {
  outline: 2px solid var(--coral, #ff8a00);
  outline-offset: 2px;
}

.dg-main::before {
  position: absolute;
  inset: 0 0 auto;
  height: 55%;
  background: radial-gradient(70% 100% at 50% 0%, rgba(255, 138, 0, 0.26), transparent 70%);
  content: '';
  pointer-events: none;
  z-index: 2;
}

.dg-overlay,
.dg-fade {
  position: absolute;
  pointer-events: none;
}

.dg-overlay {
  inset: 0;
  z-index: 3;
  background-image: radial-gradient(rgba(235, 235, 235, 0) 62%, var(--dg-blur-color) 100%);
}

.dg-overlay--blur {
  -webkit-mask-image: radial-gradient(rgba(235, 235, 235, 0) 68%, var(--dg-blur-color) 92%);
  mask-image: radial-gradient(rgba(235, 235, 235, 0) 68%, var(--dg-blur-color) 92%);
  backdrop-filter: blur(3px);
}

.dg-fade {
  left: 0;
  right: 0;
  height: 152px;
  z-index: 5;
  background: linear-gradient(to bottom, transparent 0%, var(--dg-blur-color) 78%);
}

.dg-fade--top {
  top: 0;
  transform: rotate(180deg);
}

.dg-fade--bottom {
  bottom: 0;
}
</style>

<script setup lang="ts" generic="T">
import { computed, onBeforeUnmount, onMounted, ref, watch, type ComponentPublicInstance } from 'vue'

/**
 * 漂流墙（移植自 React Bits 的 DriftWall）。
 *
 * 一列一列的小方块在斜置的平面上缓慢上浮/下沉，边缘会被蒙版吃掉，
 * 指针靠近时整面墙会轻微转向，指针停在某一块上那一块会浮起来。
 *
 * 与 React 版本的差异：这里不绑定图片，块里放什么由 `#tile` 插槽决定
 * （广场里放的是寝室编号/标题/标签）。动效全部走 rAF + 直接改 style，
 * 不走响应式，避免每帧触发组件更新。
 */
const props = withDefaults(
  defineProps<{
    items: T[]
    /** 列数；'auto' 时按容器宽度算。 */
    columns?: number | 'auto'
    tileWidth?: number
    tileHeight?: number
    gap?: number
    radius?: number
    /** 平面俯仰（rotateX）。 */
    tilt?: number
    /** 平面偏航（rotateY）。 */
    turn?: number
    /** 平面自转（rotateZ）。 */
    roll?: number
    perspective?: number
    depth?: number
    speed?: number
    direction?: 'up' | 'down'
    /** 各列速度差异，0–1。 */
    variance?: number
    /** 指针跟随强度，0 关闭。 */
    parallax?: number
    pauseOnHover?: boolean
    /** 悬停时朝观察者抬起多少像素。 */
    lift?: number
    /** 边缘溶解强度，0–1。 */
    fade?: number
    /** 静止时的不透明度。 */
    dim?: number
  }>(),
  {
    columns: 'auto',
    tileWidth: 210,
    tileHeight: 138,
    gap: 16,
    radius: 14,
    tilt: 12,
    turn: -10,
    roll: 0,
    perspective: 1300,
    depth: 90,
    speed: 26,
    direction: 'up',
    variance: 0.4,
    parallax: 0.6,
    pauseOnHover: false,
    lift: 56,
    fade: 0.55,
    dim: 0.7,
  },
)

const root = ref<HTMLElement | null>(null)
const plane = ref<HTMLElement | null>(null)
const tracks = ref<HTMLElement[]>([])

const containerWidth = ref(1200)
const containerHeight = ref(600)
/** 窄屏按比例缩小块，否则 390 宽的屏幕上只放得下不到两列 */
const narrow = ref(false)
const tileW = computed(() => (narrow.value ? Math.round(props.tileWidth * 0.78) : props.tileWidth))
const tileH = computed(() => (narrow.value ? Math.round(props.tileHeight * 1.02) : props.tileHeight))

function syncNarrow(): void {
  narrow.value = typeof window !== 'undefined' && window.matchMedia('(max-width: 640px)').matches
}
const hoveredColumn = ref(-1)

/** 按住拖动的状态：只有鼠标拖，触屏留给页面滚动 */
const SNAP_MIN = 180

const drag = {
  active: false,
  pointerId: -1,
  column: -1,
  lastY: 0,
  moved: 0,
  lastTs: 0,
  velocity: 0,
  captured: false,
}
let suppressClickUntil = 0
const hoveredKey = ref<string | null>(null)
const wallHovered = ref(false)

/** 每列一份数据，块按顺序轮流分到各列。块太少时只开够用的列，不复制凑数。 */
const columnItems = computed<T[][]>(() => {
  const usable = Math.max(1, Math.min(12, props.items.length))
  const total = Math.max(1, Math.min(columnCount.value, usable))
  const cols: T[][] = Array.from({ length: total }, () => [])
  props.items.forEach((item, index) => {
    cols[index % total].push(item)
  })
  return cols
})

/** 内容太少时不循环滚动，整面墙静止展示，避免同一间寝室刷满整屏。 */
const canLoop = computed(() => props.items.length >= columnCount.value * 2)

const columnCount = computed(() => {
  if (typeof props.columns === 'number') return props.columns
  const unit = tileW.value + props.gap
  return Math.max(3, Math.min(8, Math.round(containerWidth.value / unit)))
})

/** 每列一个循环单元的高度 + 需要复制几份才能铺满并首尾相接。 */
const columnMeta = computed(() => {
  const unit = tileH.value + props.gap
  return columnItems.value.map((col) => {
    const copyHeight = Math.max(unit, col.length * unit)
    const copies = canLoop.value
      ? Math.max(2, Math.ceil((containerHeight.value * 1.7) / copyHeight) + 1)
      : 1
    return { copyHeight, copies }
  })
})

/** 每列速度：奇偶列反向，再叠一点伪随机差异。 */
const columnSpeeds = computed(() => {
  const dirSign = props.direction === 'up' ? 1 : -1
  return columnItems.value.map((_, index) => {
    const pseudo = ((index * 0.6180339887 + 0.35) % 1) * 2 - 1
    const factor = 1 + props.variance * pseudo
    if (!canLoop.value) return 0
    const altSign = index % 2 === 0 ? 1 : -1
    return props.speed * factor * dirSign * altSign
  })
})

const reachedMaskEdge = computed(() => `${Math.max(0, (1 - props.fade) * 100)}%`)

const offsets: number[] = []
const velocities: number[] = []
// 快速甩动松手后，列会滑到最近一块的整数位置；这里是每列的目标位移
const snapTargets: (number | null)[] = []
const pointer = { x: 0, y: 0 }
const pointerDamped = { x: 0, y: 0 }

let frame = 0
let lastTs = 0
let reduced = false
let visible = true
let resizeObserver: ResizeObserver | null = null
let intersectionObserver: IntersectionObserver | null = null

function resetOffsets(): void {
  columnMeta.value.forEach((meta, index) => {
    offsets[index] = meta.copyHeight * ((index * 0.37) % 1)
    velocities[index] = 0
    snapTargets[index] = null
  })
  applyTrackTransforms()
}

function setTrack(el: Element | ComponentPublicInstance | null, column: number): void {
  const list = tracks.value.slice()
  if (el) list[column] = el as HTMLElement
  else delete list[column]
  tracks.value = list
}

function applyTrackTransforms(): void {
  tracks.value.forEach((el, index) => {
    if (!el) return
    el.style.transform = `translate3d(0, ${-(offsets[index] ?? 0)}px, 0)`
  })
}

function applyPlane(px: number, py: number): void {
  const el = plane.value
  if (!el) return
  el.style.transform =
    `translate(-50%, -50%) scale(1.16) ` +
    `rotateX(${props.tilt + py}deg) rotateY(${props.turn + px}deg) rotateZ(${props.roll}deg) ` +
    `translateZ(${-props.depth}px)`
}

function tick(ts: number): void {
  if (!lastTs) lastTs = ts
  const dt = Math.min(0.05, Math.max(0, ts - lastTs) / 1000)
  lastTs = ts

  // 指针视差
  if (props.parallax > 0 && !reduced) {
    const maxTilt = props.parallax * 7
    const targetX = pointer.x * maxTilt
    const targetY = -pointer.y * maxTilt
    const damp = 1 - Math.exp(-dt / 0.12)
    pointerDamped.x += (targetX - pointerDamped.x) * damp
    pointerDamped.y += (targetY - pointerDamped.y) * damp
  } else {
    pointerDamped.x = 0
    pointerDamped.y = 0
  }
  applyPlane(pointerDamped.x, pointerDamped.y)

  if (!reduced) {
    const meta = columnMeta.value
    const activeColumn = wallHovered.value ? hoveredColumn.value : -1
    for (let c = 0; c < meta.length; c += 1) {
      const column = meta[c]
      if (!column) continue
      const paused = wallHovered.value && props.pauseOnHover
      // 指针压在某列上时：这一列照常走（还能用滚轮拨），其余列停下来
      const othersIdle = activeColumn >= 0 && activeColumn !== c
      const factor = paused || othersIdle ? 0 : 1
      const target = (columnSpeeds.value[c] ?? 0) * factor
      const ease = 1 - Math.exp(-dt / (target === 0 ? 0.16 : 0.3))
      velocities[c] = (velocities[c] ?? 0) + (target - (velocities[c] ?? 0)) * ease
      let next = (offsets[c] ?? 0) + (velocities[c] ?? 0) * dt

      // 甩动松手后的吸附：沿最近的路径滑到目标块位，到了就把控制权还给漂移
      const snapTo = snapTargets[c]
      if (snapTo !== null && snapTo !== undefined) {
        const size = column.copyHeight
        const half = size / 2
        let diff = snapTo - next
        diff = ((((diff + half) % size) + size) % size) - half
        next += diff * (1 - Math.exp(-dt / 0.12))
        if (Math.abs(diff) < 0.6) {
          next = snapTo
          velocities[c] = 0
          snapTargets[c] = null
        }
      }

      next = ((next % column.copyHeight) + column.copyHeight) % column.copyHeight
      offsets[c] = next
      const el = tracks.value[c]
      if (el) el.style.transform = `translate3d(0, ${-next}px, 0)`
    }
  }

  frame = requestAnimationFrame(tick)
}

function start(): void {
  if (frame) return
  cancelAnimationFrame(frame)
  frame = requestAnimationFrame(tick)
}

function stop(): void {
  if (frame) cancelAnimationFrame(frame)
  frame = 0
  lastTs = 0
}

function onVisibility(): void {
  if (document.hidden) stop()
  else if (visible) start()
}

function onPointerMove(event: PointerEvent): void {
  const rect = root.value?.getBoundingClientRect()
  if (!rect || props.parallax <= 0 || reduced || drag.active) return
  pointer.x = (event.clientX - rect.left) / rect.width - 0.5
  pointer.y = (event.clientY - rect.top) / rect.height - 0.5
}

function wrapOffset(value: number, size: number): number {
  return ((value % size) + size) % size
}

/** 滚轮拨动指针所在的那一列，其余列此时是静止的。 */
function onWheel(event: WheelEvent): void {
  const column = hoveredColumn.value
  if (column < 0 || reduced || document.hidden) return
  const column_ = columnMeta.value[column]
  if (!column_) return
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 320 : 1
  const delta = event.deltaY * unit
  if (!delta) return
  event.preventDefault()
  snapTargets[column] = null
  const next = wrapOffset((offsets[column] ?? 0) - delta, column_.copyHeight)
  offsets[column] = next
  // 给一点惯性，滚完还会顺势滑一小段
  const kicked = (velocities[column] ?? 0) - delta * 1.2
  velocities[column] = Math.max(-700, Math.min(700, kicked))
  const el = tracks.value[column]
  if (el) el.style.transform = `translate3d(0, ${-next}px, 0)`
}

function onPointerDown(event: PointerEvent): void {
  if (event.pointerType === 'touch' || event.button !== 0) return
  const column = hoveredColumn.value
  if (column < 0 || reduced) return
  drag.active = true
  drag.pointerId = event.pointerId
  drag.column = column
  drag.lastY = event.clientY
  drag.moved = 0
  drag.velocity = 0
  drag.lastTs = performance.now()
  drag.captured = false
  pointer.x = 0
  pointer.y = 0
  // 拖动期间位移由自己算，先停掉这一列的自动速度，免得和手指打架
  velocities[column] = 0
  snapTargets[column] = null
  // 这里不抢指针捕获：一旦捕获，pointerup 会改派到根节点，
  // 轻轻一点的 click 就到不了链接上了。等真的开始拖动再捕获。
  // 也不能 preventDefault，同样会吞掉 click。
}

function onDragMove(event: PointerEvent): void {
  if (!drag.active || event.pointerId !== drag.pointerId) return
  const column = columnMeta.value[drag.column]
  if (!column) return
  const dy = event.clientY - drag.lastY
  drag.lastY = event.clientY
  drag.moved += Math.abs(dy)
  if (!dy) return
  if (!drag.captured && drag.moved > 2) {
    root.value?.setPointerCapture?.(event.pointerId)
    drag.captured = true
  }
  const next = wrapOffset((offsets[drag.column] ?? 0) - dy, column.copyHeight)
  offsets[drag.column] = next
  const now = performance.now()
  const dt = Math.max(12, now - drag.lastTs) / 1000
  drag.lastTs = now
  // 指数平滑一下，只用最后一帧算惯性会抖
  drag.velocity = drag.velocity * 0.72 + (-dy / dt) * 0.28
  const el = tracks.value[drag.column]
  if (el) el.style.transform = `translate3d(0, ${-next}px, 0)`
}

function onPointerUp(event: PointerEvent): void {
  if (!drag.active || event.pointerId !== drag.pointerId) return
  const moved = drag.moved
  const column = drag.column
  const fling = Math.max(-1400, Math.min(1400, drag.velocity * 0.55))
  drag.active = false
  drag.pointerId = -1
  drag.column = -1
  if (drag.captured) root.value?.releasePointerCapture?.(event.pointerId)
  drag.captured = false
  if (moved > 4) {
    // 拖过就别把它当成点击，否则松手会跳进寝室详情
    suppressClickUntil = performance.now() + 400
    if (column >= 0 && !reduced) {
      const unit = tileH.value + props.gap
      const meta = columnMeta.value[column]
      // 甩得够快就瞄准最近的一块，慢慢拖就只做惯性滑行
      if (Math.abs(drag.velocity) > SNAP_MIN && meta) {
        const projected = (offsets[column] ?? 0) + drag.velocity * 0.16
        const target = Math.round(projected / unit) * unit
        const size = meta.copyHeight
        snapTargets[column] = ((target % size) + size) % size
        velocities[column] = 0
      } else {
        velocities[column] = fling
      }
    }
  }
}

function onClickCapture(event: MouseEvent): void {
  if (performance.now() < suppressClickUntil) {
    event.preventDefault()
    event.stopPropagation()
  }
}

function onPointerLeaveWall(): void {
  wallHovered.value = false
  pointer.x = 0
  pointer.y = 0
  hoveredColumn.value = -1
  hoveredKey.value = null
}

function onTileEnter(key: string, column: number): void {
  hoveredKey.value = key
  hoveredColumn.value = column
}

function onTileLeave(key: string): void {
  if (hoveredKey.value === key) hoveredKey.value = null
  // 列不在这里清空：指针从一块挪到同列另一块时会路过间隙，
  // 清空会让整面墙闪一下。离开整面墙时才重置（onPointerLeaveWall）。
}

function tileClass(column: number, copyIndex: number): string[] {
  return [`is-tone-${(column + copyIndex) % 3}`]
}

watch(
  () => [props.items, columnMeta.value] as const,
  () => resetOffsets(),
  { flush: 'post' },
)

onMounted(() => {
  const narrowQuery = window.matchMedia?.('(max-width: 640px)')
  syncNarrow()
  narrowQuery?.addEventListener?.('change', syncNarrow)

  const mq = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  reduced = mq?.matches ?? false
  mq?.addEventListener?.('change', (event) => {
    reduced = event.matches
    if (reduced) applyTrackTransforms()
  })

  resizeObserver = new ResizeObserver(([entry]) => {
    if (!entry) return
    containerHeight.value = Math.max(240, entry.contentRect.height || 600)
    containerWidth.value = Math.max(320, entry.contentRect.width || 1200)
  })
  if (root.value) resizeObserver.observe(root.value)

  intersectionObserver = new IntersectionObserver(
    ([entry]) => {
      visible = entry?.isIntersecting ?? true
      if (visible) start()
      else stop()
    },
    { threshold: 0.05 },
  )
  if (root.value) intersectionObserver.observe(root.value)

  document.addEventListener('visibilitychange', onVisibility)
  root.value?.addEventListener('wheel', onWheel, { passive: false })
  root.value?.addEventListener('pointermove', onDragMove)
  root.value?.addEventListener('pointerup', onPointerUp)
  root.value?.addEventListener('pointercancel', onPointerUp)
  root.value?.addEventListener('click', onClickCapture, true)
  applyPlane(0, 0)
  resetOffsets()
  start()
})

onBeforeUnmount(() => {
  window.matchMedia?.('(max-width: 640px)')?.removeEventListener?.('change', syncNarrow)
  stop()
  resizeObserver?.disconnect()
  intersectionObserver?.disconnect()
  document.removeEventListener('visibilitychange', onVisibility)
  root.value?.removeEventListener('wheel', onWheel)
  root.value?.removeEventListener('pointermove', onDragMove)
  root.value?.removeEventListener('pointerup', onPointerUp)
  root.value?.removeEventListener('pointercancel', onPointerUp)
  root.value?.removeEventListener('click', onClickCapture, true)
})
</script>

<template>
  <div
    ref="root"
    class="drift-wall"
    :style="{
      '--dw-tile-w': `${tileW}px`,
      '--dw-tile-h': `${tileH}px`,
      '--dw-gap': `${gap}px`,
      '--dw-radius': `${radius}px`,
      '--dw-perspective': `${perspective}px`,
      '--dw-lift': `${lift}px`,
      '--dw-dim': dim,
      '--dw-edge': reachedMaskEdge,
    }"
    role="group"
    aria-label="寝室漂流墙"
    @pointermove="onPointerMove"
    @pointerdown="onPointerDown"
    @pointerenter="wallHovered = true"
    @pointerleave="onPointerLeaveWall"
  >
    <div ref="plane" class="dw-plane">
      <div v-for="(col, column) in columnItems" :key="`col-${column}`" class="dw-col">
        <div :ref="(el) => setTrack(el, column)" class="dw-track">
          <template v-for="copyIndex in columnMeta[column]?.copies ?? 2" :key="`copy-${copyIndex}`">
            <div
              v-for="(item, itemIndex) in col"
              :key="`${column}-${copyIndex}-${itemIndex}`"
              class="dw-tile"
              :class="[
                tileClass(column, copyIndex ?? 0),
                { 'is-active': hoveredKey === `${column}-${copyIndex}-${itemIndex}` },
              ]"
              @pointerenter="onTileEnter(`${column}-${copyIndex}-${itemIndex}`, column)"
              @pointerleave="onTileLeave(`${column}-${copyIndex}-${itemIndex}`)"
              @focusin="onTileEnter(`${column}-${copyIndex}-${itemIndex}`, column)"
              @focusout="onTileLeave(`${column}-${copyIndex}-${itemIndex}`)"
            >
              <div class="dw-tile-inner">
                <slot name="tile" :item="item" :column="column" :index="itemIndex" />
              </div>
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.drift-wall {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
  perspective: var(--dw-perspective, 1300px);
  perspective-origin: 50% 50%;
  -webkit-mask-image:
    radial-gradient(ellipse 82% 86% at 50% 46%, #000 var(--dw-edge, 45%), transparent 100%),
    linear-gradient(to top, #000 var(--dw-edge, 45%), transparent 100%);
  -webkit-mask-composite: source-in;
  mask-image:
    radial-gradient(ellipse 82% 86% at 50% 46%, #000 var(--dw-edge, 45%), transparent 100%),
    linear-gradient(to top, #000 var(--dw-edge, 45%), transparent 100%);
  mask-composite: intersect;
}

.dw-plane {
  position: absolute;
  top: 50%;
  left: 50%;
  display: flex;
  flex-direction: row;
  transform-style: preserve-3d;
  transform-origin: 50% 50%;
  will-change: transform;
}

.dw-col {
  position: relative;
  width: calc(var(--dw-tile-w) + var(--dw-gap));
  transform-style: preserve-3d;
}

.dw-track {
  display: flex;
  flex-direction: column;
  transform-style: preserve-3d;
  will-change: transform;
}

.dw-tile {
  position: relative;
  display: block;
  width: 100%;
  height: calc(var(--dw-tile-h) + var(--dw-gap));
  flex: 0 0 auto;
  transform-style: preserve-3d;
}

.dw-tile-inner {
  position: absolute;
  inset: calc(var(--dw-gap) / 2);
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  border-radius: var(--dw-radius);
  border: 2px solid rgba(54, 54, 54, 0.9);
  background: #fdf2e0;
  color: #2b1b08;
  overflow: hidden;
  opacity: var(--dw-dim, 0.7);
  transform: translateZ(0);
  transition:
    transform 0.42s cubic-bezier(0.22, 1, 0.36, 1),
    opacity 0.42s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.42s cubic-bezier(0.22, 1, 0.36, 1);
}

.dw-tile.is-tone-1 .dw-tile-inner {
  background: #38312a;
  border-color: rgba(253, 242, 224, 0.28);
  color: #f6e3cd;
}

.dw-tile.is-tone-2 .dw-tile-inner {
  background: #ff8a00;
  border-color: rgba(43, 27, 8, 0.85);
  color: #2b1b08;
}

.dw-tile.is-active .dw-tile-inner,
.dw-tile:focus-within .dw-tile-inner {
  opacity: 1;
  transform: translateZ(var(--dw-lift, 56px));
  box-shadow:
    0 24px 54px -18px rgba(0, 0, 0, 0.66),
    3px 3px 0 rgba(0, 0, 0, 0.55);
}

@media (prefers-reduced-motion: reduce) {
  .dw-plane,
  .dw-track {
    will-change: auto;
  }
}
</style>

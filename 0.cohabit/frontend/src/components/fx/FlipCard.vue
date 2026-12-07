<script setup lang="ts">
/**
 * FlipCard —— React Bits `FlipCard` 的 Vue 移植。
 *
 * 原来依赖 `motion`（animate/useMotionValue/useSpring），这里换成一套内置的
 * 弹簧积分器：同样用 stiffness/damping 描述手感，但只在本组件里跑 rAF，
 * 静止即停，不引入任何新依赖。
 *
 * 行为与 React 版一致：点击翻面、拖拽手动转、松手带速度甩到最近的一面、
 * 悬停轻微倾斜 + 跟随指针的高光、按下略放大；Enter/Space 也能翻。
 */
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    flipped?: boolean
    defaultFlipped?: boolean
    axis?: 'x' | 'y'
    flipOnClick?: boolean
    draggable?: boolean
    dragDistance?: number
    tilt?: boolean
    tiltMax?: number
    glare?: boolean
    glareOpacity?: number
    hoverScale?: number
    perspective?: number
    stiffness?: number
    damping?: number
    width?: number
    height?: number
    radius?: number
    background?: string
    color?: string
    shadow?: boolean
    shadowColor?: string
    shadowOpacity?: number
    disabled?: boolean
    ariaLabel?: string
  }>(),
  {
    flipped: undefined,
    defaultFlipped: false,
    axis: 'y',
    flipOnClick: true,
    draggable: true,
    dragDistance: 0,
    tilt: true,
    tiltMax: 12,
    glare: true,
    glareOpacity: 0.22,
    hoverScale: 1.03,
    perspective: 1100,
    stiffness: 170,
    damping: 20,
    width: 300,
    height: 400,
    radius: 22,
    background: '#27272a',
    color: '#f5f5f5',
    shadow: true,
    shadowColor: '#000000',
    shadowOpacity: 0.45,
    disabled: false,
    ariaLabel: '翻转卡片',
  },
)

const emit = defineEmits<{ 'flip-change': [flipped: boolean] }>()

/* ---------------- 弹簧 ---------------- */

interface Spring {
  x: number
  v: number
  target: number
  k: number
  d: number
}

const TILT_SPRING = { k: 240, d: 24 }
const LIFT_SPRING = { k: 320, d: 26 }

/** 用 reactive 包一层：转子角度是 computed 读出来的，必须让 x 变化能触发重渲染 */
function makeSpring(x: number, k: number, d: number): Spring {
  return reactive({ x, v: 0, target: x, k, d })
}

const SLOP = { fine: 4, coarse: 8 }
const FLING = 0.16
const HISTORY_MS = 90

const turn = makeSpring(0, props.stiffness, props.damping)
const tiltX = makeSpring(0, TILT_SPRING.k, TILT_SPRING.d)
const tiltY = makeSpring(0, TILT_SPRING.k, TILT_SPRING.d)
const lift = makeSpring(1, LIFT_SPRING.k, LIFT_SPRING.d)
const sheen = makeSpring(0, LIFT_SPRING.k, LIFT_SPRING.d)

const shown = ref(props.flipped ?? props.defaultFlipped)
const dragging = ref(false)
const gx = ref(50)
const gy = ref(50)

const reduced = ref(false)

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const snap = (deg: number) => Math.round(deg / 180) * 180
const isBack = (deg: number) => Math.abs(Math.round(deg / 180)) % 2 === 1

const rotorStyle = computed(() => {
  const tiltPart =
    props.axis === 'x'
      ? `rotateY(${tiltY.x}deg) rotateX(${turn.x + tiltX.x}deg)`
      : `rotateX(${tiltX.x}deg) rotateY(${turn.x + tiltY.x}deg)`
  return {
    transform: reduced.value
      ? undefined
      : `perspective(${props.perspective}px) scale(${lift.x}) ${tiltPart}`,
    '--fc-gx': `${gx.value}%`,
    '--fc-gy': `${gy.value}%`,
    '--fc-sheen': String(sheen.x),
  }
})

/** 转到侧面时阴影收窄、变淡 */
const facing = computed(() => Math.abs(Math.cos((turn.x * Math.PI) / 180)))
const shadowStyle = computed(() => {
  const spread = 0.08 + 0.92 * facing.value
  const shade = 0.1 + 0.9 * facing.value * facing.value
  return props.axis === 'x'
    ? { transform: `scaleY(${spread})`, opacity: String(shade) }
    : { transform: `scaleX(${spread})`, opacity: String(shade) }
})

/* ---------------- 帧循环 ---------------- */

let raf = 0
let last = 0

function atRest(s: Spring): boolean {
  return Math.abs(s.x - s.target) < 0.05 && Math.abs(s.v) < 0.5
}

function tick(now: number): void {
  const dt = Math.min(1 / 30, (now - last) / 1000)
  last = now
  for (const s of [turn, tiltX, tiltY, lift, sheen]) {
    const a = -s.k * (s.x - s.target) - s.d * s.v
    s.v += a * dt
    s.x += s.v * dt
  }
  if ([turn, tiltX, tiltY, lift, sheen].every(atRest)) {
    for (const s of [turn, tiltX, tiltY, lift, sheen]) {
      s.x = s.target
      s.v = 0
    }
    raf = 0
    return
  }
  raf = requestAnimationFrame(tick)
}

function start(): void {
  if (raf || reduced.value) return
  last = performance.now()
  raf = requestAnimationFrame(tick)
}

function settle(to: number, velocity = 0, instant = false): void {
  turn.target = to
  turn.v = velocity
  if (instant || reduced.value) {
    turn.x = to
    turn.v = 0
  } else {
    start()
  }
  const next = isBack(to)
  if (next === shown.value) return
  shown.value = next
  emit('flip-change', next)
}

function flip(instant = false): void {
  const base = snap(turn.x)
  settle(isBack(base) ? base - 180 : base + 180, 0, instant)
}

function rest(): void {
  tiltX.target = 0
  tiltY.target = 0
  sheen.target = 0
  lift.target = 1
  start()
}

/* ---------------- 指针 ---------------- */

interface Grip {
  id: number
  x: number
  y: number
  base: number
  moved: boolean
  slop: number
  hist: { t: number; v: number }[]
}

let grip: Grip | null = null
const root = ref<HTMLElement | null>(null)

/** 卡片里的按钮/链接不该触发翻面 */
function interactive(target: EventTarget | null): boolean {
  return !!(target as HTMLElement | null)?.closest?.(
    'button, a, input, select, textarea, label, [data-no-flip]',
  )
}

function onPointerDown(e: PointerEvent): void {
  if (props.disabled || e.button !== 0 || interactive(e.target)) return
  try {
    ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  } catch {
    /* 某些浏览器在合成事件里不给捕获 */
  }
  turn.target = turn.x
  turn.v = 0
  grip = {
    id: e.pointerId,
    x: e.clientX,
    y: e.clientY,
    base: turn.x,
    moved: false,
    slop: e.pointerType === 'touch' ? SLOP.coarse : SLOP.fine,
    hist: [],
  }
  if (!reduced.value) {
    lift.target = props.hoverScale
    start()
  }
}

function onPointerMove(e: PointerEvent): void {
  const g = grip
  if (g && g.id === e.pointerId) {
    const d = props.axis === 'x' ? e.clientY - g.y : e.clientX - g.x
    if (!g.moved) {
      if (Math.abs(d) < g.slop || !props.draggable || reduced.value) return
      g.moved = true
      dragging.value = true
      tiltX.target = 0
      tiltY.target = 0
      sheen.target = 0
    }
    const span =
      props.dragDistance > 0
        ? props.dragDistance
        : props.axis === 'x'
          ? props.height
          : props.width
    const deg = g.base + ((props.axis === 'x' ? -1 : 1) * (d / span)) * 180
    turn.x = deg
    const now = performance.now()
    g.hist.push({ t: now, v: deg })
    while (g.hist.length > 2 && now - g.hist[0].t > HISTORY_MS) g.hist.shift()
    return
  }

  if (!props.tilt || reduced.value || props.disabled || e.pointerType === 'touch') return
  const el = e.currentTarget as HTMLElement
  const r = el.getBoundingClientRect()
  const px = clamp((e.clientX - r.left) / r.width, 0, 1)
  const py = clamp((e.clientY - r.top) / r.height, 0, 1)
  tiltX.target = (0.5 - py) * 2 * props.tiltMax
  tiltY.target = (px - 0.5) * 2 * props.tiltMax
  gx.value = px * 100
  gy.value = py * 100
  sheen.target = 1
  start()
}

function release(e: PointerEvent, cancelled: boolean): void {
  const g = grip
  if (!g || g.id !== e.pointerId) return
  grip = null
  try {
    const el = e.currentTarget as HTMLElement
    if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId)
  } catch {
    /* 忽略 */
  }
  dragging.value = false
  if (e.pointerType === 'touch' || !root.value?.matches(':hover')) rest()

  if (!g.moved) {
    if (!cancelled && props.flipOnClick) flip(false)
    else settle(turn.target, 0, false)
    return
  }

  const here = turn.x
  let velocity = 0
  const a = g.hist[0]
  const b = g.hist[g.hist.length - 1]
  if (!cancelled && a && b && b.t > a.t && performance.now() - b.t < 60) {
    velocity = ((b.v - a.v) / (b.t - a.t)) * 1000
  }
  const to = cancelled
    ? snap(g.base)
    : clamp(snap(here + velocity * FLING), snap(here) - 180, snap(here) + 180)
  settle(to, velocity, false)
}

function onKeydown(e: KeyboardEvent): void {
  if (props.disabled || (e.key !== 'Enter' && e.key !== ' ')) return
  e.preventDefault()
  if (!e.repeat) flip(true)
}

/* ---------------- 受控与生命周期 ---------------- */

watch(
  () => props.flipped,
  (next) => {
    if (next === undefined) return
    if (isBack(turn.target) === next) return
    const base = turn.target
    const to = isBack(base) ? base - 180 : base + 180
    turn.target = to
    if (reduced.value) {
      turn.x = to
    } else {
      start()
    }
    if (next !== shown.value) {
      shown.value = next
      emit('flip-change', next)
    }
  },
)

onMounted(() => {
  reduced.value =
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  if (props.flipped !== undefined) {
    turn.x = props.flipped ? 180 : 0
    turn.target = turn.x
    shown.value = props.flipped
  } else if (props.defaultFlipped) {
    turn.x = 180
    turn.target = 180
  }
})

onBeforeUnmount(() => {
  if (raf) cancelAnimationFrame(raf)
  raf = 0
})
</script>

<template>
  <div
    ref="root"
    class="flip-card"
    role="button"
    :tabindex="disabled ? -1 : 0"
    :aria-pressed="shown"
    :aria-label="ariaLabel"
    :aria-disabled="disabled || undefined"
    :data-axis="axis"
    :data-draggable="draggable && !disabled && !reduced ? '' : undefined"
    :data-dragging="dragging ? '' : undefined"
    :data-disabled="disabled ? '' : undefined"
    :data-fade="reduced ? (shown ? 'back' : 'front') : undefined"
    :style="{
      '--fc-w': `${width}px`,
      '--fc-h': `${height}px`,
      '--fc-radius': `${radius}px`,
      '--fc-bg': background,
      '--fc-ink': color,
      '--fc-shadow': shadowColor,
      '--fc-shadow-o': shadowOpacity,
      '--fc-glare': glareOpacity,
    }"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="release($event, false)"
    @pointercancel="release($event, true)"
    @lostpointercapture="release($event, true)"
    @pointerenter="!reduced && !disabled && $event.pointerType !== 'touch' && ((lift.target = hoverScale), start())"
    @pointerleave="!grip && rest()"
    @keydown="onKeydown"
    @click="$event.detail === 0 && !disabled && flip(true)"
    @dragstart.prevent
  >
    <span v-if="shadow" class="flip-card__shadow" aria-hidden="true" :style="shadowStyle" />

    <div class="flip-card__rotor" :style="rotorStyle">
      <div class="flip-card__face flip-card__face--front" :aria-hidden="shown" :inert="shown">
        <slot name="front" />
        <span v-if="glare" class="flip-card__glare" aria-hidden="true" />
      </div>
      <div class="flip-card__face flip-card__face--back" :aria-hidden="!shown" :inert="!shown">
        <slot name="back" />
        <span v-if="glare" class="flip-card__glare" aria-hidden="true" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.flip-card {
  position: relative;
  display: inline-block;
  width: var(--fc-w);
  max-width: 100%;
  height: var(--fc-h);
  border-radius: var(--fc-radius);
  outline: none;
  cursor: pointer;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
  -webkit-tap-highlight-color: transparent;
  touch-action: pan-y;
}

.flip-card:focus-visible {
  outline: 2px solid var(--coral-dark, #a85a00);
  outline-offset: 3px;
}

.flip-card[data-axis='x'] {
  touch-action: pan-x;
}

.flip-card[data-draggable] {
  cursor: grab;
}

.flip-card[data-dragging] {
  cursor: grabbing;
}

.flip-card[data-disabled] {
  cursor: default;
  opacity: 0.6;
}

.flip-card__shadow {
  position: absolute;
  inset: 12% 9% -5%;
  border-radius: var(--fc-radius);
  background: color-mix(in srgb, var(--fc-shadow) calc(var(--fc-shadow-o) * 100%), transparent);
  filter: blur(22px);
  pointer-events: none;
  transform-origin: 50% 50%;
}

.flip-card__rotor {
  position: absolute;
  inset: 0;
  transform-style: preserve-3d;
  will-change: transform;
}

.flip-card__face {
  position: absolute;
  inset: 0;
  overflow: hidden;
  border-radius: var(--fc-radius);
  background: var(--fc-bg);
  color: var(--fc-ink);
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
}

.flip-card__face :deep(img) {
  -webkit-user-drag: none;
}

.flip-card__face--back {
  transform: rotateY(180deg);
}

.flip-card[data-axis='x'] .flip-card__face--back {
  transform: rotateX(180deg);
}

.flip-card__glare {
  position: absolute;
  inset: 0;
  background: radial-gradient(
    circle farthest-side at var(--fc-gx, 50%) var(--fc-gy, 50%),
    rgba(255, 255, 255, var(--fc-glare)) 0%,
    rgba(255, 255, 255, calc(var(--fc-glare) * 0.76)) 12%,
    rgba(255, 255, 255, calc(var(--fc-glare) * 0.5)) 26%,
    rgba(255, 255, 255, calc(var(--fc-glare) * 0.28)) 42%,
    rgba(255, 255, 255, calc(var(--fc-glare) * 0.12)) 60%,
    rgba(255, 255, 255, calc(var(--fc-glare) * 0.04)) 78%,
    rgba(255, 255, 255, 0) 100%
  );
  opacity: var(--fc-sheen, 0);
  pointer-events: none;
}

/* 减少动态：不转，直接淡入淡出 */
.flip-card[data-fade] .flip-card__face {
  transform: none;
  opacity: 0;
  backface-visibility: visible;
  -webkit-backface-visibility: visible;
  transition: opacity 200ms ease;
}

.flip-card[data-fade='front'] .flip-card__face--front,
.flip-card[data-fade='back'] .flip-card__face--back {
  opacity: 1;
}
</style>

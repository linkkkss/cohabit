<script setup lang="ts">
/**
 * Magnet（React Bits 移植）：光标靠近时，内容朝光标方向被「吸」过去一点。
 *
 * 只在光标进入 padding 范围后才启动 rAF，离开即回弹归位；
 * 位移被 maxOffset 钳住，避免按钮在长文档里乱跑。
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    padding?: number
    strength?: number
    maxOffset?: number
    axis?: 'both' | 'x' | 'y'
    scale?: number
    disabled?: boolean
  }>(),
  {
    padding: 90,
    strength: 3.2,
    maxOffset: 16,
    axis: 'both',
    scale: 1,
    disabled: false,
  },
)

const wrap = ref<HTMLSpanElement | null>(null)
const inner = ref<HTMLSpanElement | null>(null)

let raf = 0
let running = false
const current = { x: 0, y: 0, s: 1 }
const goal = { x: 0, y: 0, s: 1 }
let reduceMotion = false

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

function paint() {
  const el = inner.value
  if (!el) return
  const scale = current.s
  el.style.transform =
    `translate3d(${current.x.toFixed(2)}px, ${current.y.toFixed(2)}px, 0)` +
    (Math.abs(scale - 1) > 0.0005 ? ` scale(${scale.toFixed(4)})` : '')
}

function settle() {
  running = false
  raf = 0
  current.x = goal.x
  current.y = goal.y
  current.s = goal.s
  paint()
}

function tick() {
  raf = 0
  if (!running) return
  let moving = false
  for (const key of ['x', 'y', 's'] as const) {
    const diff = goal[key] - current[key]
    if (Math.abs(diff) > 0.02) {
      current[key] += diff * 0.18
      moving = true
    } else {
      current[key] = goal[key]
    }
  }
  paint()
  if (moving) raf = requestAnimationFrame(tick)
  else settle()
}

function wake() {
  if (raf || reduceMotion) return
  running = true
  raf = requestAnimationFrame(tick)
}

function reset() {
  goal.x = 0
  goal.y = 0
  goal.s = 1
  wake()
}

function onPointerMove(event: PointerEvent) {
  if (props.disabled || reduceMotion || !wrap.value) return
  if (event.pointerType === 'touch') return
  const rect = wrap.value.getBoundingClientRect()
  const dx = event.clientX - (rect.left + rect.width / 2)
  const dy = event.clientY - (rect.top + rect.height / 2)
  const outsideX = Math.max(Math.abs(dx) - rect.width / 2, 0)
  const outsideY = Math.max(Math.abs(dy) - rect.height / 2, 0)
  const outside = Math.hypot(outsideX, outsideY)
  if (outside > props.padding) {
    reset()
    return
  }
  // 靠近边缘时拉力递减，避免「一步跳进来」的生硬感。
  const pull = props.padding > 0 ? 1 - clamp(outside / props.padding, 0, 1) : 1
  const nx = props.axis === 'y' ? 0 : (dx / props.strength) * pull
  const ny = props.axis === 'x' ? 0 : (dy / props.strength) * pull
  const length = Math.hypot(nx, ny)
  const cap = props.maxOffset
  const ratio = length > cap && length > 0 ? cap / length : 1
  goal.x = nx * ratio
  goal.y = ny * ratio
  goal.s = 1 + (props.scale - 1) * pull
  wake()
}

function onPointerLeave() {
  reset()
}

onMounted(() => {
  reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  if (reduceMotion) return
  window.addEventListener('pointermove', onPointerMove, { passive: true })
  document.documentElement.addEventListener('pointerleave', onPointerLeave)
})

onBeforeUnmount(() => {
  window.removeEventListener('pointermove', onPointerMove)
  document.documentElement.removeEventListener('pointerleave', onPointerLeave)
  if (raf) cancelAnimationFrame(raf)
  raf = 0
  running = false
})
</script>

<template>
  <span ref="wrap" class="magnet">
    <span ref="inner" class="magnet-inner">
      <slot />
    </span>
  </span>
</template>

<style scoped>
.magnet {
  display: inline-flex;
  max-width: 100%;
}

.magnet-inner {
  display: inline-flex;
  max-width: 100%;
  will-change: transform;
}
</style>

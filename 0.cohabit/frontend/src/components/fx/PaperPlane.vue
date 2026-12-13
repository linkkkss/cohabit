<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { paperPlaneState, sendPaperPlane } from '@/composables/usePaperPlane'

/**
 * 纸飞机投递浮层：从按钮起飞，沿一条二次贝塞尔曲线飞进「请求」入口，
 * 一路留下虚线航迹，落点处轻微放大提示。
 * 只挂一次（AppShell），靠 paperPlaneState 触发。
 */
const layer = ref<HTMLElement | null>(null)
const plane = ref<HTMLElement | null>(null)
const trail = ref<SVGPathElement | null>(null)
const trailPath = ref('')
const visible = ref(false)
let animations: Animation[] = []
let hideTimer = 0

const REDUCED = typeof window !== 'undefined' && window.matchMedia
  ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
  : false

function bezier(from: { x: number; y: number }, to: { x: number; y: number }) {
  const dx = to.x - from.x
  const dy = to.y - from.y
  // 控制点抬高，形成一条抛物线航迹；跨得越远抬得越高
  const lift = Math.min(220, Math.hypot(dx, dy) * 0.42)
  return {
    // 控制点别飞出视口，否则弧线会被裁成一条直线
    control: {
      x: from.x + dx * 0.45,
      y: Math.max(72, Math.min(from.y, to.y) - lift),
    },
  }
}

function pointAt(t: number, from: { x: number; y: number }, to: { x: number; y: number }) {
  const { control } = bezier(from, to)
  const mt = 1 - t
  return {
    x: mt * mt * from.x + 2 * mt * t * control.x + t * t * to.x,
    y: mt * mt * from.y + 2 * mt * t * control.y + t * t * to.y,
  }
}

function angleAt(t: number, from: { x: number; y: number }, to: { x: number; y: number }) {
  const a = pointAt(Math.max(0, t - 0.02), from, to)
  const b = pointAt(Math.min(1, t + 0.02), from, to)
  return (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI
}

function pulseTarget() {
  const target = paperPlaneState.target
  if (!target) return
  target.classList.add('is-receiving')
  window.setTimeout(() => target.classList.remove('is-receiving'), 720)
}

async function play(): Promise<void> {
  const from = { ...paperPlaneState.from }
  const to = { ...paperPlaneState.to }
  const { control } = bezier(from, to)
  trailPath.value = `M ${from.x} ${from.y} Q ${control.x} ${control.y} ${to.x} ${to.y}`

  if (REDUCED) {
    pulseTarget()
    visible.value = false
    return
  }

  // 进 top layer：弹层是 <dialog>，普通 z-index 压不过它
  const host = layer.value
  if (host && typeof host.showPopover === 'function') {
    try {
      host.showPopover()
    } catch {
      /* 已经打开或浏览器不支持，退回 z-index */
    }
  }

  visible.value = true
  // 等一帧：浮层刚挂上时 ref 还是 null，直接取会拿不到节点，动画就不会启动
  await nextTick()
  const node = plane.value
  if (!node) return

  const steps = 40
  const frames: Keyframe[] = []
  for (let i = 0; i <= steps; i += 1) {
    const t = i / steps
    const point = pointAt(t, from, to)
    const angle = angleAt(t, from, to)
    const scale = 1 - t * 0.45
    frames.push({
      offset: t,
      transform: `translate(${point.x - from.x}px, ${point.y - from.y}px) rotate(${angle}deg) scale(${scale})`,
      opacity: t > 0.82 ? String(1 - (t - 0.82) / 0.18 * 0.35) : '1',
    })
  }

  animations.forEach((item) => item.cancel())
  animations = []
  const flight = node.animate(frames, { duration: 980, easing: 'linear', fill: 'both' })
  animations.push(flight)

  const path = trail.value
  if (path) {
    const length = path.getTotalLength()
    path.style.strokeDasharray = `${length}`
    path.style.strokeDashoffset = `${length}`
    const draw = path.animate(
      [{ strokeDashoffset: length }, { strokeDashoffset: 0 }],
      { duration: 980, easing: 'linear', fill: 'both' },
    )
    animations.push(draw)
  }

  window.clearTimeout(hideTimer)
  flight.finished
    .then(() => {
      pulseTarget()
      hideTimer = window.setTimeout(() => {
        visible.value = false
        paperPlaneState.active = false
        try {
          layer.value?.hidePopover()
        } catch {
          /* ignore */
        }
      }, 180)
    })
    .catch(() => {
      visible.value = false
      try {
        layer.value?.hidePopover()
      } catch {
        /* ignore */
      }
    })
}

watch(
  () => paperPlaneState.token,
  () => {
    if (paperPlaneState.active) {
      void play()
    }
  },
)

// 开发环境暴露一个入口，方便单独验证飞行动画（生产构建会被摇掉）
if (import.meta.env.DEV) {
  ;(window as unknown as Record<string, unknown>).__paperPlane = (from?: Element | DOMRect | null) =>
    sendPaperPlane(from ?? null)
}

onBeforeUnmount(() => {
  animations.forEach((item) => item.cancel())
  window.clearTimeout(hideTimer)
})
</script>

<template>
  <Teleport to="body">
    <div ref="layer" popover="manual" class="paper-plane" aria-hidden="true">
      <svg class="paper-plane__trail-svg">
        <path ref="trail" :d="trailPath" class="paper-plane__trail" />
      </svg>
      <div
        v-show="visible"
        ref="plane"
        class="paper-plane__body"
        :style="{ left: `${paperPlaneState.from.x}px`, top: `${paperPlaneState.from.y}px` }"
      >
        <svg viewBox="0 0 32 32" class="paper-plane__glyph">
          <path
            d="M2 14.2 29.4 3.1c.6-.2 1.1.4.9 1L22 28.6c-.2.6-1 .7-1.4.2l-6-8-6.9 3.9c-.5.3-1.1-.1-1-.7l1.6-7.1L2.7 15c-.6-.1-.9-.6-.7-.8Z"
            fill="currentColor"
          />
        </svg>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.paper-plane {
  position: fixed;
  inset: 0;
  z-index: 90;
  width: 100vw;
  height: 100vh;
  max-width: none;
  max-height: none;
  margin: 0;
  padding: 0;
  border: 0;
  background: transparent;
  pointer-events: none;
  overflow: visible;
}

.paper-plane__trail-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
}

.paper-plane__trail {
  fill: none;
  stroke: rgba(43, 27, 8, 0.45);
  stroke-width: 2;
  stroke-linecap: round;
  stroke-dasharray: 5 7;
}

.paper-plane__body {
  position: absolute;
  width: 38px;
  height: 38px;
  margin: -19px 0 0 -19px;
  color: var(--coral-dark, #c25a00);
  filter: drop-shadow(0 6px 10px rgba(43, 27, 8, 0.24));
  transform-origin: 50% 50%;
  will-change: transform, opacity;
}

.paper-plane__glyph {
  width: 100%;
  height: 100%;
  transform: rotate(-12deg);
}
</style>

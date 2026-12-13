<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * React Bits 《ScrollExpand》的 Vue 移植：滚动时把一帧画面从中间张开到满屏。
 * 这里把进度用 `@progress` 抛给外层，方便同时驱动别的层（比如光隧道）。
 */
const props = withDefaults(
  defineProps<{
    src?: string
    mediaType?: 'image' | 'video'
    poster?: string
    alt?: string
    title?: string
    scrollHint?: string
    startWidth?: number
    startHeight?: number
    endWidth?: number
    endHeight?: number
    startRadius?: number
    endRadius?: number
    mediaZoom?: number
    /** 'zoom'：媒体按 mediaZoom→1 放大（照片用）；'frame'：媒体始终贴合当前窗口（logo 用） */
    mediaSizing?: 'zoom' | 'frame'
    scrollDistance?: number
    holdDistance?: number
    smoothing?: number
    overlayScrim?: number
    useWindowScroll?: boolean
    enabled?: boolean
  }>(),
  {
    src: '',
    mediaType: 'image',
    poster: '',
    alt: '',
    title: '',
    scrollHint: '',
    startWidth: 42,
    startHeight: 58,
    endWidth: 100,
    endHeight: 100,
    startRadius: 24,
    endRadius: 0,
    mediaZoom: 1.35,
    mediaSizing: 'zoom',
    scrollDistance: 1.2,
    holdDistance: 0.35,
    smoothing: 0.1,
    overlayScrim: 0.45,
    useWindowScroll: false,
    enabled: true,
  },
)

const emit = defineEmits<{ (event: 'progress', value: number): void }>()

const clamp = (v: number, a: number, b: number) => (v < a ? a : v > b ? b : v)
const smoothstep = (edge0: number, edge1: number, x: number) => {
  const t = clamp((x - edge0) / (edge1 - edge0 || 1e-6), 0, 1)
  return t * t * (3 - 2 * t)
}

const root = ref<HTMLDivElement | null>(null)
const track = ref<HTMLDivElement | null>(null)
const stage = ref<HTMLDivElement | null>(null)
const frame = ref<HTMLDivElement | null>(null)
const media = ref<HTMLImageElement | HTMLVideoElement | null>(null)
const titleEl = ref<HTMLDivElement | null>(null)
const overlay = ref<HTMLDivElement | null>(null)
const scrim = ref<HTMLDivElement | null>(null)
const hint = ref<HTMLDivElement | null>(null)

let stop: (() => void) | null = null

function applyProgress(p: number): void {
  const box = frame.value
  const img = media.value
  if (!box || !img) return

  const e = smoothstep(0, 1, p)
  const w = props.startWidth + (props.endWidth - props.startWidth) * e
  const h = props.startHeight + (props.endHeight - props.startHeight) * e
  const ix = Math.max(0, (100 - w) / 2)
  const iy = Math.max(0, (100 - h) / 2)
  const r = props.startRadius + (props.endRadius - props.startRadius) * e
  box.style.clipPath = `inset(${iy}% ${ix}% ${iy}% ${ix}% round ${r}px)`
  // 'frame' 模式让媒体贴合当前窗口（logo 不跟着放大到被裁）
  const mediaScale =
    props.mediaSizing === 'frame' ? w / 100 : props.mediaZoom + (1 - props.mediaZoom) * e
  img.style.transform = `scale(${mediaScale})`

  if (scrim.value) scrim.value.style.opacity = `${props.overlayScrim * e}`

  if (titleEl.value) {
    const out = smoothstep(0.4, 0.88, p)
    titleEl.value.style.opacity = `${1 - out}`
    titleEl.value.style.transform = `translate3d(0, ${-28 * out}px, 0) scale(${1 + 0.06 * out})`
  }

  if (hint.value) {
    const gone = smoothstep(0, 0.12, p)
    hint.value.style.opacity = `${1 - gone}`
    hint.value.style.transform = `translate3d(0, ${8 * gone}px, 0)`
  }

  if (overlay.value) {
    const inn = smoothstep(0.68, 1, p)
    overlay.value.style.opacity = `${inn}`
    overlay.value.style.transform = `translate3d(0, ${18 * (1 - inn)}px, 0)`
    overlay.value.style.pointerEvents = inn > 0.55 ? 'auto' : 'none'
  }

  emit('progress', p)
}

onMounted(() => {
  const host = root.value
  const rail = track.value
  const board = stage.value
  if (!host || !rail || !board) return

  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

  let raf = 0
  let current = 0
  let target = 0
  let stageH = 0
  let running = false

  const measure = () => {
    stageH = props.useWindowScroll ? window.innerHeight : host.clientHeight
    if (stageH <= 0) return
    board.style.height = `${stageH}px`
    rail.style.height = `${stageH * (1 + Math.max(0, props.scrollDistance) + Math.max(0, props.holdDistance))}px`
    const w = host.clientWidth || stageH
    board.style.setProperty('--se-title-size', `${clamp(w * 0.075, 20, 84)}px`)
  }

  const readProgress = () => {
    if (!props.enabled) return 1
    const span = stageH * Math.max(0.01, props.scrollDistance)
    if (props.useWindowScroll) {
      const top = rail.getBoundingClientRect().top
      return clamp(-top / span, 0, 1)
    }
    return clamp(host.scrollTop / span, 0, 1)
  }

  const tick = () => {
    const k = props.smoothing <= 0 ? 1 : 1 - Math.exp(-1 / (60 * props.smoothing))
    current += (target - current) * k
    if (Math.abs(target - current) < 0.0004) {
      current = target
      running = false
    }
    applyProgress(current)
    raf = running ? requestAnimationFrame(tick) : 0
  }

  const kick = () => {
    if (running) return
    running = true
    if (!raf) raf = requestAnimationFrame(tick)
  }

  const onScroll = () => {
    target = readProgress()
    if (props.smoothing <= 0 || reduceMotion) {
      current = target
      applyProgress(current)
      return
    }
    kick()
  }

  const onResize = () => {
    measure()
    target = readProgress()
    current = target
    applyProgress(current)
  }

  measure()
  target = readProgress()
  current = target
  applyProgress(current)

  const scroller: HTMLElement | Window = props.useWindowScroll ? window : host
  scroller.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('resize', onResize)
  const ro = new ResizeObserver(onResize)
  ro.observe(host)

  stop = () => {
    if (raf) cancelAnimationFrame(raf)
    scroller.removeEventListener('scroll', onScroll)
    window.removeEventListener('resize', onResize)
    ro.disconnect()
  }
})

onBeforeUnmount(() => {
  stop?.()
})

watch(
  () => [
    props.startWidth,
    props.startHeight,
    props.endWidth,
    props.endHeight,
    props.mediaZoom,
    props.mediaSizing,
    props.enabled,
  ],
  () => {
    measureScroll()
  },
)

function measureScroll(): void {
  // 只是把当前滚动位置重新映射一次，避免改参数后画面停在旧状态。
  const host = root.value
  if (!host) return
  const span = Math.max(1, host.clientHeight * Math.max(0.01, props.scrollDistance))
  applyProgress(props.enabled ? clamp(host.scrollTop / span, 0, 1) : 1)
}
</script>

<template>
  <div ref="root" class="scroll-expand" :class="{ 'scroll-expand--scroller': !useWindowScroll }">
    <div ref="track" class="scroll-expand__track">
      <div ref="stage" class="scroll-expand__stage">
        <div ref="frame" class="scroll-expand__frame">
          <img
            v-if="mediaType === 'image'"
            ref="media"
            class="scroll-expand__media"
            :src="src"
            :alt="alt"
            draggable="false"
          />
          <video
            v-else
            ref="media"
            class="scroll-expand__media"
            :src="src"
            :poster="poster"
            autoplay
            muted
            loop
            playsinline
          />
          <div ref="scrim" class="scroll-expand__scrim" />
          <div ref="overlay" class="scroll-expand__overlay">
            <slot />
          </div>
        </div>

        <div v-if="title" ref="titleEl" class="scroll-expand__title">{{ title }}</div>
        <div v-if="scrollHint" ref="hint" class="scroll-expand__hint">{{ scrollHint }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.scroll-expand {
  position: relative;
  width: 100%;
  height: 100%;
}

.scroll-expand--scroller {
  overflow-y: auto;
  overflow-x: hidden;
  scrollbar-width: none;
  -ms-overflow-style: none;
  overscroll-behavior: contain;
}

.scroll-expand--scroller::-webkit-scrollbar {
  display: none;
}

.scroll-expand__track {
  position: relative;
  width: 100%;
}

.scroll-expand__stage {
  position: sticky;
  top: 0;
  width: 100%;
  overflow: hidden;
  --se-title-size: 4rem;
}

.scroll-expand__frame {
  position: absolute;
  inset: 0;
  clip-path: inset(21% 29% 21% 29% round 24px);
  will-change: clip-path;
}

.scroll-expand__media {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  will-change: transform;
  transform-origin: center;
  user-select: none;
  -webkit-user-drag: none;
}

.scroll-expand__scrim {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: linear-gradient(to top, rgba(0, 0, 0, 0.75), rgba(0, 0, 0, 0.1) 45%, rgba(0, 0, 0, 0.35));
  opacity: 0;
}

.scroll-expand__overlay {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 6%;
  opacity: 0;
  pointer-events: none;
  will-change: opacity, transform;
}

.scroll-expand__title {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 6%;
  text-align: center;
  font-size: var(--se-title-size);
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1;
  color: #fff;
  text-shadow: 0 2px 24px rgba(0, 0, 0, 0.45);
  pointer-events: none;
  will-change: opacity, transform;
}

.scroll-expand__hint {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 1.25rem;
  text-align: center;
  font-size: 0.8125rem;
  letter-spacing: 0.02em;
  color: rgba(255, 255, 255, 0.55);
  pointer-events: none;
  will-change: opacity, transform;
}
</style>

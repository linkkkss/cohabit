<script setup lang="ts">
/**
 * ProfileCard（React Bits 的 Vue 移植）：镭射箔片 + 光斑 + 倾斜视差的个人卡片。
 *
 * 移植要点：
 * - 所有视觉量走 `--pc-*` 变量，React 版的 `THEMES` / `FOILS` 表原样搬过来；
 * - 指针弹簧（x / y 各自临界阻尼）与光斑缓动放在同一个 rAF 里，静止后自停；
 * - 原来的 `@hugeicons/react` 换成内联 SVG，项目不引新依赖；
 * - 比原版多一个 `#overlay` 插槽（渲染在照片之上、遮罩之下），用来放首字与分数，
 *   它会跟着卡片一起倾斜。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

type Theme = 'dark' | 'light'

const props = withDefaults(
  defineProps<{
    avatarUrl?: string
    iconUrl?: string
    miniAvatarUrl?: string
    name?: string
    title?: string
    handle?: string
    status?: string
    statusColor?: string
    contactText?: string
    showUserInfo?: boolean
    theme?: Theme
    backdropColor?: string
    radius?: number
    holo?: number
    glare?: number
    enableTilt?: boolean
    tiltStrength?: number
    parallax?: number
    enableMobileTilt?: boolean
    mobileTiltSensitivity?: number
    intro?: boolean
    className?: string
    /** 卡片宽度；对话框里需要按列宽走，所以留一个口子 */
    width?: string
    /** 覆盖外框底色（默认走主题表），用来贴站点的暖色 */
    frameColor?: string
  }>(),
  {
    avatarUrl: '',
    iconUrl: undefined,
    miniAvatarUrl: undefined,
    name: '',
    title: '',
    handle: '',
    status: '',
    statusColor: '#22c55e',
    contactText: 'Contact',
    showUserInfo: true,
    theme: 'dark',
    backdropColor: undefined,
    radius: 16,
    holo: 0.8,
    glare: 0.5,
    enableTilt: true,
    tiltStrength: 12,
    parallax: 8,
    enableMobileTilt: false,
    mobileTiltSensitivity: 5,
    intro: true,
    className: '',
    width: '340px',
    frameColor: undefined,
  },
)

const emit = defineEmits<{ (event: 'contact-click'): void }>()

const THEMES: Record<Theme, Record<string, string>> = {
  dark: {
    '--pc-frame': 'rgba(38, 35, 46, 0.66)',
    '--pc-frame-edge': 'rgba(255, 255, 255, 0.08)',
    '--pc-frame-highlight': 'rgba(255, 255, 255, 0.07)',
    '--pc-frame-shadow': '0 22px 44px -20px rgba(0, 0, 0, 0.8), 0 6px 16px -8px rgba(0, 0, 0, 0.5)',
    '--pc-tile': 'linear-gradient(180deg, #3a3644 0%, #27242f 100%)',
    '--pc-tile-edge': 'rgba(255, 255, 255, 0.07)',
    '--pc-tile-highlight': 'rgba(255, 255, 255, 0.12)',
    '--pc-tile-shadow': '0 4px 10px -4px rgba(0, 0, 0, 0.7)',
    '--pc-ink': '#f4f4f5',
    '--pc-muted': 'rgba(244, 244, 245, 0.6)',
    '--pc-hover': 'brightness(1.12)',
    '--pc-press': 'brightness(0.8)',
    '--pc-shade': 'rgba(0, 0, 0, 0.4)',
  },
  light: {
    '--pc-frame': 'rgba(240, 240, 243, 0.8)',
    '--pc-frame-edge': 'rgba(24, 24, 27, 0.07)',
    '--pc-frame-highlight': 'rgba(255, 255, 255, 0.95)',
    '--pc-frame-shadow': '0 22px 44px -22px rgba(24, 24, 27, 0.3), 0 6px 16px -10px rgba(24, 24, 27, 0.16)',
    '--pc-tile': 'linear-gradient(180deg, #ffffff 0%, #f6f6f8 100%)',
    '--pc-tile-edge': 'rgba(24, 24, 27, 0.08)',
    '--pc-tile-highlight': 'rgba(255, 255, 255, 1)',
    '--pc-tile-shadow': '0 4px 10px -5px rgba(24, 24, 27, 0.25)',
    '--pc-ink': '#27272a',
    '--pc-muted': 'rgba(39, 39, 42, 0.6)',
    '--pc-hover': 'brightness(0.97)',
    '--pc-press': 'brightness(0.92)',
    '--pc-shade': 'rgba(24, 24, 27, 0.14)',
  },
}

const FOILS: Record<Theme, Record<string, string>> = {
  dark: {
    '--pc-blend': 'color-dodge',
    '--pc-holo-filter': 'hue-rotate(0deg)',
    '--pc-sheen': 'rgba(255, 255, 255, 0.16)',
  },
  light: {
    '--pc-blend': 'multiply',
    '--pc-holo-filter': 'invert(1) hue-rotate(180deg)',
    '--pc-sheen': 'rgba(255, 255, 255, 0)',
  },
}

const GRAIN = `url("data:image/svg+xml,${encodeURIComponent(
  "<svg xmlns='http://www.w3.org/2000/svg' width='500' height='500'><filter id='g' x='0' y='0' width='100%' height='100%' color-interpolation-filters='sRGB'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0.55 0 0 0 -0.24 0.55 0 0 0 -0.24 0.55 0 0 0 -0.24 0 0 0 0 1'/></filter><rect width='100%' height='100%' filter='url(#g)'/></svg>",
)}")`

const clamp = (value: number, min: number, max: number): number => Math.min(max, Math.max(min, value))

function isDark(color: string): boolean | null {
  const match = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(color).trim())
  if (!match) return null
  const raw = match[1]!
  const hex = raw.length === 3 ? raw.replace(/./g, (digit) => digit + digit) : raw
  const parts = [0, 2, 4].map((index) => parseInt(hex.slice(index, index + 2), 16) / 255)
  const [r = 0, g = 0, b = 0] = parts
  return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.5
}

const rootRef = ref<HTMLElement | null>(null)

const palette = computed<Theme>(() => (props.theme === 'light' ? 'light' : 'dark'))
const foil = computed<Theme>(() => {
  if (!props.backdropColor) return palette.value
  const dark = isDark(props.backdropColor)
  return (dark ?? palette.value === 'dark') ? 'dark' : 'light'
})
const backdrop = computed(() =>
  props.backdropColor
    ? `linear-gradient(180deg, color-mix(in srgb, ${props.backdropColor}, #ffffff 12%) 0%, color-mix(in srgb, ${props.backdropColor}, #000000 18%) 100%)`
    : 'var(--pc-tile)',
)

const rootStyle = computed<Record<string, string>>(() => ({
  ...THEMES[palette.value],
  ...FOILS[foil.value],
  '--pc-radius': `${Math.max(0, props.radius)}px`,
  '--pc-backdrop': backdrop.value,
  '--pc-holo': String(clamp(props.holo, 0, 1)),
  '--pc-glare': String(clamp(props.glare, 0, 1)),
  '--pc-parallax': `${Math.max(0, props.parallax)}px`,
  '--pc-status': props.statusColor,
  '--pc-grain': GRAIN,
  '--pc-pattern': props.iconUrl ? `url("${props.iconUrl}")` : 'linear-gradient(#000, #000)',
  '--pc-pattern-size': props.iconUrl ? '180% auto' : '100% 100%',
  '--pc-holo-gain': props.iconUrl ? '1.25' : '0.75',
  '--pc-holo-detail': props.iconUrl && foil.value === 'dark' ? '1' : '0',
  '--pc-width': props.width,
  ...(props.frameColor ? { '--pc-frame': props.frameColor } : {}),
}))

/* ---------- 动效引擎 ---------- */

type Axis = { p: number; v: number; target: number }

/** 测试环境（jsdom）没有 matchMedia / ResizeObserver，组件要能在这种环境里安静地退化成静态卡片 */
function prefersReduced(): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
    : false
}

let raf = 0
let last = 0
let slowUntil = 0
let touchId: number | null = null
let observer: ResizeObserver | null = null
const size = { width: 0, height: 0 }
const x: Axis = { p: 0, v: 0, target: 0 }
const y: Axis = { p: 0, v: 0, target: 0 }
const light = { p: 0, target: 0 }

function write(): void {
  const root = rootRef.value
  if (!root) return
  const reduced = prefersReduced()
  const angle = props.enableTilt && !reduced ? props.tiltStrength : 0
  const depth = reduced ? 0 : props.parallax
  const tilt = Math.min(1, Math.hypot(x.p, y.p))
  const style = root.style
  style.setProperty('--pc-light-x', `${((x.p + 1) * 0.5 * size.width).toFixed(1)}px`)
  style.setProperty('--pc-light-y', `${((y.p + 1) * 0.5 * size.height).toFixed(1)}px`)
  style.setProperty('--pc-pointer-x', `${((x.p + 1) * 50).toFixed(2)}%`)
  style.setProperty('--pc-pointer-y', `${((y.p + 1) * 50).toFixed(2)}%`)
  style.setProperty('--pc-band-x', `${(50 + x.p * 15).toFixed(2)}%`)
  style.setProperty('--pc-band-y', `${(50 + y.p * 15).toFixed(2)}%`)
  style.setProperty('--pc-rotate-x', `${(y.p * angle).toFixed(3)}deg`)
  style.setProperty('--pc-rotate-y', `${(-x.p * angle).toFixed(3)}deg`)
  style.setProperty('--pc-shift-x', `${(x.p * depth).toFixed(2)}px`)
  style.setProperty('--pc-shift-y', `${(y.p * depth).toFixed(2)}px`)
  style.setProperty('--pc-reach', tilt.toFixed(4))
  style.setProperty('--pc-tilt', (tilt * light.p).toFixed(4))
  style.setProperty('--pc-active', light.p.toFixed(4))
}

function frame(now: number): void {
  const dt = Math.min(0.05, (now - last) / 1000 || 0)
  last = now
  const slow = now < slowUntil
  const stiffness = slow ? 24 : 120
  const damping = slow ? 9 : 16
  const steps = Math.max(1, Math.ceil(dt / (1 / 120)))
  const h = dt / steps
  for (let i = 0; i < steps; i++) {
    for (const axis of [x, y]) {
      axis.v += (stiffness * (axis.target - axis.p) - damping * axis.v) * h
      axis.p += axis.v * h
    }
  }
  const tau = light.target > light.p ? 0.18 : slow ? 0.9 : 0.45
  light.p += (light.target - light.p) * (1 - Math.exp(-dt / tau))
  write()
  const moving =
    Math.abs(x.target - x.p) > 0.0005 ||
    Math.abs(y.target - y.p) > 0.0005 ||
    Math.abs(x.v) > 0.0005 ||
    Math.abs(y.v) > 0.0005 ||
    Math.abs(light.target - light.p) > 0.002
  if (moving) {
    raf = requestAnimationFrame(frame)
  } else {
    x.p = x.target
    y.p = y.target
    light.p = light.target
    write()
    raf = 0
  }
}

function wake(): void {
  if (raf) return
  last = performance.now()
  raf = requestAnimationFrame(frame)
}

function aim(nx: number, ny: number, on = true): void {
  x.target = clamp(nx, -1, 1)
  y.target = clamp(ny, -1, 1)
  light.target = on ? 1 : 0
  slowUntil = 0
  wake()
}

function aimAt(event: PointerEvent): void {
  const root = rootRef.value
  if (!root) return
  const rect = root.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  aim(((event.clientX - rect.left) / rect.width) * 2 - 1, ((event.clientY - rect.top) / rect.height) * 2 - 1)
}

const release = (): void => aim(0, 0, false)

function onEnter(event: PointerEvent): void {
  if (event.pointerType === 'mouse') aimAt(event)
}
function onMove(event: PointerEvent): void {
  if (event.pointerType === 'mouse' || event.pointerId === touchId) aimAt(event)
}
function onLeave(event: PointerEvent): void {
  if (event.pointerType === 'mouse') release()
}
function onDown(event: PointerEvent): void {
  if (event.pointerType === 'mouse') return
  touchId = event.pointerId
  aimAt(event)
}
function onUp(event: PointerEvent): void {
  if (event.pointerId !== touchId) return
  touchId = null
  release()
}

/* ---------- 手机陀螺仪（需要授权与 HTTPS） ---------- */

let orientationListening = false
function onOrientation(event: DeviceOrientationEvent): void {
  if (event.beta == null || event.gamma == null) return
  const sensitivity = props.mobileTiltSensitivity
  aim((event.gamma * sensitivity) / 150, ((event.beta - 20) * sensitivity) / 150)
}
function listenOrientation(): void {
  if (orientationListening) return
  orientationListening = true
  window.addEventListener('deviceorientation', onOrientation)
}
function onCardClick(): void {
  if (!props.enableMobileTilt) return
  const motion = window.DeviceOrientationEvent as unknown as { requestPermission?: () => Promise<string> } | undefined
  if (motion && typeof motion.requestPermission === 'function') {
    motion
      .requestPermission()
      .then((state) => {
        if (state === 'granted') listenOrientation()
      })
      .catch(() => {})
  } else {
    listenOrientation()
  }
}

onMounted(() => {
  const root = rootRef.value
  if (!root) return
  size.width = root.offsetWidth
  size.height = root.offsetHeight
  root.addEventListener('pointerenter', onEnter)
  root.addEventListener('pointermove', onMove)
  root.addEventListener('pointerleave', onLeave)
  root.addEventListener('pointerdown', onDown)
  root.addEventListener('pointerup', onUp)
  root.addEventListener('pointercancel', onUp)
  root.addEventListener('click', onCardClick)

  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => {
      if (!rootRef.value) return
      size.width = rootRef.value.offsetWidth
      size.height = rootRef.value.offsetHeight
      write()
    })
    observer.observe(root)
  }

  const reduced = prefersReduced()
  if (props.intro && !reduced) {
    x.p = 0.62
    y.p = -0.55
    light.p = 1
    slowUntil = performance.now() + 1400
    write()
    wake()
  } else {
    write()
  }
})

onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  raf = 0
  observer?.disconnect()
  observer = null
  const root = rootRef.value
  if (root) {
    root.removeEventListener('pointerenter', onEnter)
    root.removeEventListener('pointermove', onMove)
    root.removeEventListener('pointerleave', onLeave)
    root.removeEventListener('pointerdown', onDown)
    root.removeEventListener('pointerup', onUp)
    root.removeEventListener('pointercancel', onUp)
    root.removeEventListener('click', onCardClick)
  }
  window.removeEventListener('deviceorientation', onOrientation)
})

watch(() => [props.enableTilt, props.tiltStrength, props.parallax], write)

function onContact(): void {
  emit('contact-click')
}
</script>

<template>
  <div ref="rootRef" class="profile-card" :class="className" :style="rootStyle">
    <div class="profile-card__body">
      <div class="profile-card__tile">
        <span class="profile-card__sheen" />
        <span class="profile-card__holo">
          <span class="profile-card__holo-glow" />
          <span class="profile-card__holo-shift" />
        </span>
        <img
          v-if="avatarUrl"
          class="profile-card__photo"
          :src="avatarUrl"
          :alt="name"
          loading="lazy"
          draggable="false"
        />
        <!-- 自定义层：跟着卡片一起倾斜，用来放首字、分数这类装饰 -->
        <slot name="overlay" />
        <template v-if="name || title">
          <span class="profile-card__scrim" />
          <div class="profile-card__info">
            <h3 v-if="name" class="profile-card__name">{{ name }}</h3>
            <p v-if="title" class="profile-card__title">{{ title }}</p>
          </div>
        </template>
        <span class="profile-card__tile-rim" />
      </div>

      <div v-if="showUserInfo" class="profile-card__footer">
        <span v-if="miniAvatarUrl" class="profile-card__avatar">
          <img :src="miniAvatarUrl" alt="" loading="lazy" draggable="false" />
        </span>
        <div class="profile-card__meta">
          <span v-if="handle" class="profile-card__handle">{{ handle }}</span>
          <span v-if="status" class="profile-card__status">{{ status }}</span>
        </div>
        <button
          v-if="contactText"
          type="button"
          class="profile-card__contact"
          :aria-label="name ? `${contactText} ${name}` : contactText"
          @click="onContact"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <rect x="3" y="5.5" width="18" height="13" rx="2.5" />
            <path d="m4.5 7.5 7.5 5.4 7.5-5.4" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          {{ contactText }}
        </button>
      </div>

      <span class="profile-card__glare" />
      <span class="profile-card__shade" />
      <span class="profile-card__rim" />
    </div>
  </div>
</template>

<style scoped>
.profile-card {
  --pc-light-x: 50%;
  --pc-light-y: 50%;
  --pc-pointer-x: 50%;
  --pc-pointer-y: 50%;
  --pc-band-x: 50%;
  --pc-band-y: 50%;
  --pc-reach: 0;
  --pc-rotate-x: 0deg;
  --pc-rotate-y: 0deg;
  --pc-shift-x: 0px;
  --pc-shift-y: 0px;
  --pc-tilt: 0;
  --pc-active: 0;
  position: relative;
  width: var(--pc-width, 340px);
  max-width: 100%;
  perspective: 1000px;
  touch-action: pan-y;
  -webkit-tap-highlight-color: transparent;
}

.profile-card__body {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 10px;
  border-radius: calc(var(--pc-radius) + 10px);
  background: var(--pc-frame);
  box-shadow: var(--pc-frame-shadow);
  -webkit-backdrop-filter: blur(20px) saturate(1.6);
  backdrop-filter: blur(20px) saturate(1.6);
  transform: rotateX(var(--pc-rotate-x)) rotateY(var(--pc-rotate-y));
  will-change: transform;
}

.profile-card__tile {
  position: relative;
  aspect-ratio: 4 / 5;
  border-radius: var(--pc-radius);
  background: var(--pc-backdrop);
  box-shadow: var(--pc-tile-shadow);
  overflow: hidden;
  isolation: isolate;
}

.profile-card__sheen,
.profile-card__holo,
.profile-card__scrim,
.profile-card__tile-rim,
.profile-card__glare,
.profile-card__shade,
.profile-card__rim {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
}

.profile-card__sheen {
  background: radial-gradient(
    farthest-corner circle at calc(var(--pc-light-x) - 10px) calc(var(--pc-light-y) - 10px),
    var(--pc-sheen) 0%,
    transparent 55%
  );
  opacity: calc(var(--pc-holo) * var(--pc-active));
}

.profile-card__holo {
  --pc-spectrum: repeating-linear-gradient(
    0deg,
    hsl(2, 100%, 73%) 5%,
    hsl(53, 100%, 69%) 10%,
    hsl(93, 100%, 69%) 15%,
    hsl(176, 100%, 76%) 20%,
    hsl(228, 100%, 74%) 25%,
    hsl(260, 100%, 76%) 30%,
    hsl(2, 100%, 73%) 35%
  );
  --pc-bars: repeating-linear-gradient(
    -45deg,
    #0e152e 0%,
    hsl(180, 10%, 60%) 3.8%,
    hsl(180, 29%, 66%) 4.5%,
    hsl(180, 10%, 60%) 5.2%,
    #0e152e 10%,
    #0e152e 12%
  );
  --pc-falloff: radial-gradient(
    farthest-corner circle at var(--pc-pointer-x) var(--pc-pointer-y),
    hsla(0, 0%, 0%, 0.1) 12%,
    hsla(0, 0%, 0%, 0.15) 20%,
    hsla(0, 0%, 0%, 0.25) 120%
  );
  background-image: var(--pc-spectrum), var(--pc-bars), var(--pc-falloff);
  background-position:
    0 var(--pc-band-y),
    var(--pc-band-x) var(--pc-band-y),
    center;
  background-size:
    500% 500%,
    300% 300%,
    200% 200%;
  background-blend-mode: color, hard-light;
  mix-blend-mode: var(--pc-blend);
  filter: brightness(calc(0.66 + 0.19 * var(--pc-active))) contrast(calc(1.33 + 0.17 * var(--pc-active)))
    saturate(calc(0.33 + 0.17 * var(--pc-active))) var(--pc-holo-filter);
  opacity: calc(var(--pc-holo) * var(--pc-holo-gain) * (0.5 + 0.5 * var(--pc-active)));
  -webkit-mask-image: var(--pc-pattern);
  -webkit-mask-size: var(--pc-pattern-size);
  -webkit-mask-position: calc(50% - var(--pc-shift-x) * 1.5) calc(65% - var(--pc-shift-y) * 1.5);
  -webkit-mask-repeat: repeat;
  mask-image: var(--pc-pattern);
  mask-size: var(--pc-pattern-size);
  mask-position: calc(50% - var(--pc-shift-x) * 1.5) calc(65% - var(--pc-shift-y) * 1.5);
  mask-repeat: repeat;
}

.profile-card__holo-glow,
.profile-card__holo-shift {
  position: absolute;
  inset: 0;
  opacity: calc(var(--pc-active) * var(--pc-holo-detail));
}

.profile-card__holo-glow {
  background-image:
    linear-gradient(
      45deg,
      hsl(176, 100%, 76%),
      hsl(228, 100%, 74%),
      hsl(260, 100%, 76%),
      hsl(2, 100%, 73%),
      hsl(53, 100%, 69%),
      hsl(93, 100%, 69%)
    ),
    radial-gradient(circle at var(--pc-pointer-x) var(--pc-pointer-y), hsl(0, 0%, 70%) 0%, hsla(0, 0%, 30%, 0.2) 90%),
    var(--pc-grain);
  background-size:
    250% 250%,
    100% 100%,
    220px 220px;
  background-position:
    var(--pc-pointer-x) var(--pc-pointer-y),
    center,
    0 0;
  background-blend-mode: color-dodge;
  filter: brightness(calc(2 - var(--pc-reach))) contrast(calc(var(--pc-reach) + 2))
    saturate(calc(0.5 + var(--pc-reach)));
  mix-blend-mode: luminosity;
}

.profile-card__holo-shift {
  background-image: var(--pc-spectrum), var(--pc-bars), var(--pc-falloff);
  background-position:
    0 var(--pc-band-y),
    calc(var(--pc-band-x) * 0.4) calc(var(--pc-band-y) * 0.5),
    center;
  background-size:
    200% 300%,
    700% 700%,
    100% 100%;
  background-blend-mode: color, hard-light;
  mix-blend-mode: difference;
  filter: brightness(0.8) contrast(1.5);
}

.profile-card__photo {
  position: absolute;
  inset: calc(var(--pc-parallax) * -1);
  width: calc(100% + var(--pc-parallax) * 2);
  height: calc(100% + var(--pc-parallax) * 2);
  object-fit: cover;
  object-position: center bottom;
  transform: translate3d(var(--pc-shift-x), var(--pc-shift-y), 0);
  pointer-events: none;
  user-select: none;
  -webkit-user-select: none;
}

.profile-card__scrim {
  background: linear-gradient(
    to top,
    rgba(0, 0, 0, 0.6) 0%,
    rgba(0, 0, 0, 0.57) 6%,
    rgba(0, 0, 0, 0.5) 12%,
    rgba(0, 0, 0, 0.4) 19%,
    rgba(0, 0, 0, 0.28) 26%,
    rgba(0, 0, 0, 0.16) 33%,
    rgba(0, 0, 0, 0.07) 40%,
    rgba(0, 0, 0, 0.02) 46%,
    rgba(0, 0, 0, 0) 52%
  );
}

.profile-card__info {
  position: absolute;
  right: 20px;
  bottom: 18px;
  left: 20px;
  color: #ffffff;
}

.profile-card__name {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.01em;
  color: inherit;
}

.profile-card__title {
  margin: 4px 0 0;
  font-size: 14px;
  line-height: 1.45;
  color: rgba(255, 255, 255, 0.78);
}

.profile-card__tile-rim {
  box-shadow:
    inset 0 0 0 1px var(--pc-tile-edge),
    inset 0 1px 0 var(--pc-tile-highlight);
}

.profile-card__footer {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  padding: 6px 14px 8px;
}

.profile-card__avatar {
  position: relative;
  display: block;
  flex: none;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--pc-tile);
  overflow: hidden;
}

.profile-card__avatar::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  box-shadow: inset 0 0 0 1px var(--pc-tile-edge);
}

.profile-card__avatar img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center top;
}

.profile-card__meta {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.profile-card__handle {
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.25;
  color: var(--pc-ink);
  white-space: nowrap;
  text-overflow: ellipsis;
}

.profile-card__status {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  overflow: hidden;
  font-size: 12px;
  text-overflow: ellipsis;
  line-height: 1.25;
  color: var(--pc-muted);
  white-space: nowrap;
}

.profile-card__status::before {
  content: '';
  flex: none;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--pc-status);
}

.profile-card__contact {
  display: flex;
  flex: none;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 12px;
  border: none;
  border-radius: calc(var(--pc-radius) * 0.75);
  background: var(--pc-tile);
  box-shadow:
    inset 0 0 0 1px var(--pc-tile-edge),
    inset 0 1px 0 var(--pc-tile-highlight),
    var(--pc-tile-shadow);
  color: var(--pc-ink);
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition:
    filter 0.2s ease,
    transform 0.2s ease;
}

.profile-card__contact svg {
  width: 16px;
  height: 16px;
}

.profile-card__contact:active {
  filter: var(--pc-press);
  transform: scale(0.96);
  transition-duration: 0s;
}

.profile-card__contact:focus-visible {
  outline: 2px solid var(--pc-ink);
  outline-offset: 2px;
}

.profile-card__glare {
  background: radial-gradient(
    farthest-corner circle at var(--pc-light-x) var(--pc-light-y),
    rgba(255, 255, 255, 0.8) 0%,
    rgba(255, 255, 255, 0.36) 20%,
    rgba(255, 255, 255, 0) 60%
  );
  mix-blend-mode: overlay;
  opacity: calc(var(--pc-glare) * var(--pc-active));
}

.profile-card__shade {
  background: radial-gradient(
    farthest-corner circle at var(--pc-light-x) var(--pc-light-y),
    transparent 30%,
    var(--pc-shade) 100%
  );
  opacity: calc(var(--pc-glare) * var(--pc-tilt));
}

.profile-card__rim {
  box-shadow:
    inset 0 0 0 1px var(--pc-frame-edge),
    inset 0 1px 0 var(--pc-frame-highlight);
}

@media (hover: hover) {
  .profile-card__contact:hover {
    filter: var(--pc-hover);
  }

  .profile-card__contact:hover:active {
    filter: var(--pc-press);
  }
}

@media (prefers-reduced-motion: reduce) {
  .profile-card__body {
    transform: none;
  }
}
</style>

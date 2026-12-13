<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import LightTunnel from '@/components/fx/LightTunnel.vue'
import ScrollExpand from '@/components/fx/ScrollExpand.vue'
import { useAuthStore } from '@/stores/auth'

/**
 * 进站开场：光隧道 + 中心 logo，向下滚动时隧道放大、logo 张开，
 * 滚到底自动进入登录页（已登录直接回落点）。
 * 动画用 React Bits 的 LightTunnel / ScrollExpand 移植版，颜色按本站的墨+橙重新配。
 */
const router = useRouter()
const auth = useAuthStore()

const progress = ref(0)
const leaving = ref(false)

/** 窄屏（手机）窗口要开得更大，否则 logo 只有 80px 宽 */
const narrow = ref(false)
function syncNarrow(): void {
  narrow.value = window.innerWidth < 640
}

const winStartW = computed(() => (narrow.value ? 42 : 22))
const winStartH = computed(() => (narrow.value ? 34 : 28))
const winEndW = computed(() => (narrow.value ? 84 : 44))
const winEndH = computed(() => (narrow.value ? 64 : 52))
const winRadius = computed(() => (narrow.value ? 24 : 34))

const tunnelSize = computed(() => 1 + progress.value * 2.4)
const tunnelOpacity = computed(() => 1 - Math.max(0, (progress.value - 0.7) / 0.3) * 0.45)

/** CTA 在 62% 之后淡入，落在隧道底部，不压 logo */
const ctaOpacity = computed(() => {
  const t = Math.min(1, Math.max(0, (progress.value - 0.62) / 0.28))
  return t * t * (3 - 2 * t)
})

/** CTA 淡出时不能拦截滑动手势，只有真正浮现后按钮才可点 */
const ctaInteractive = computed(() => ctaOpacity.value > 0.35)

// 看完动画回到「网站入口」：未登录去登录页，已登录回首页
const target = computed(() => (auth.isAuthenticated ? '/' : '/login'))

let navigated = false

function go(): void {
  if (navigated) return
  navigated = true
  leaving.value = true
  window.setTimeout(() => {
    void router.push(target.value)
  }, 260)
}

function onProgress(value: number): void {
  progress.value = value
  if (value >= 0.985) {
    go()
  }
}

onMounted(() => {
  syncNarrow()
  window.addEventListener('resize', syncNarrow)
  document.documentElement.classList.add('intro-locked')
})

onBeforeUnmount(() => {
  navigated = true
  window.removeEventListener('resize', syncNarrow)
  document.documentElement.classList.remove('intro-locked')
})
</script>

<template>
  <div class="intro" :class="{ 'is-leaving': leaving }">
    <div class="intro__tunnel" :style="{ opacity: tunnelOpacity }">
      <LightTunnel
        :size="tunnelSize"
        cable-color="#ffffff"
        pulse-color="#ffffff"
        tunnel-color="#000000"
        :tunnel-opacity="0.32"
        :cable-count="64"
        :thickness="0.3"
        :rim-width="0.22"
        :pulse-density="0.6"
        :pulse-length="0.34"
        :speed="0.12"
        :brightness="1.45"
        :fade-near="0.34"
        :fade-far="2.6"
        :variation="3"
        :grain="true"
        :grain-intensity="0.03"
      />
    </div>

    <ScrollExpand
      class="intro__expand"
      src="/brand/cohabit-mark.png"
      alt="Cohabit"
      scroll-hint="向下滚动，穿过光隧道"
      :start-width="winStartW"
      :start-height="winStartH"
      :end-width="winEndW"
      :end-height="winEndH"
      :start-radius="winRadius"
      :end-radius="30"
      :media-zoom="0.22"
      media-sizing="frame"
      :scroll-distance="0.62"
      :hold-distance="0.04"
      :smoothing="0.06"
      :overlay-scrim="0.55"
      @progress="onProgress"
    />

    <div
      class="intro__cta"
      :style="{
        opacity: ctaOpacity,
        transform: `translate3d(0, ${(1 - ctaOpacity) * 16}px, 0)`,
        pointerEvents: ctaInteractive ? 'auto' : 'none',
      }"
    >
      <p class="intro__kicker">Cohabit · 寝投意合</p>
      <h1 class="intro__title">先聊清楚，再住一起。</h1>
      <p class="intro__lede">六维画像、红线与作息，先对齐再搬进来。</p>
      <button type="button" class="btn btn-primary" @click="go">
        {{ auth.isAuthenticated ? '进入匹配' : '去登录 / 注册' }}
      </button>
    </div>

    <div class="intro__bar">
      <span class="intro__step">滚动 {{ Math.round(progress * 100) }}%</span>
      <button type="button" class="intro__skip" @click="go">跳过动画</button>
    </div>
  </div>
</template>

<style scoped>
.intro {
  /* 固定铺满：即使外层 body 被滚出一点，也不会在下方露出页面底色 */
  position: fixed;
  inset: 0;
  width: 100%;
  min-height: 100dvh;
  overflow: hidden;
  background:
    radial-gradient(120% 90% at 50% 0%, #141414 0%, #0a0a0a 46%, #000000 100%);
  color: var(--paper-raised);
  transition: opacity 260ms ease;
}

.intro.is-leaving {
  opacity: 0;
}

.intro__tunnel {
  position: absolute;
  inset: 0;
  transition: opacity 120ms linear;
}

.intro__expand {
  position: absolute;
  inset: 0;
  z-index: 1;
}

/* 手机上让内部滚动更听话：只接管纵向手势，iOS 用原生惯性 */
.intro :deep(.scroll-expand--scroller) {
  touch-action: pan-y;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-y: contain;
}

.intro__cta {
  position: absolute;
  left: 50%;
  bottom: calc(78px + env(safe-area-inset-bottom, 0px));
  z-index: 2;
  display: grid;
  gap: 10px;
  justify-items: center;
  width: min(560px, calc(100% - 32px));
  margin-left: calc(min(560px, 100% - 32px) / -2);
  color: #fff8ec;
  transition: opacity 120ms linear;
}

.intro__kicker {
  white-space: nowrap;
  margin: 0;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  opacity: 0.8;
}

.intro__title {
  margin: 0;
  font-family: var(--font-display);
  max-width: 15em;
  font-size: clamp(24px, 3.4vw, 38px);
  letter-spacing: -0.03em;
  line-height: 1.18;
  text-wrap: balance;
  text-shadow: 0 8px 40px rgba(0, 0, 0, 0.55);
}

.intro__lede {
  margin: 0;
  /* 一行说完：窄屏按屏宽微缩，绝不折行 */
  font-size: clamp(11.5px, 3.2vw, 14px);
  line-height: 1.6;
  white-space: nowrap;
  opacity: 0.86;
}

.intro__bar {
  pointer-events: none;
  position: absolute;
  left: 0;
  right: 0;
  bottom: calc(16px + env(safe-area-inset-bottom, 0px));
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 22px calc(10px + env(safe-area-inset-bottom, 0px));
  font-size: 12px;
  color: rgba(255, 246, 232, 0.7);
  /* 光隧道有很亮的白线，底部压一层暗角保证字能看清 */
  background: linear-gradient(to top, rgba(0, 0, 0, 0.55), rgba(0, 0, 0, 0));
}

.intro__skip {
  pointer-events: auto;
  padding: 6px 10px;
  border: 1px solid rgba(255, 246, 232, 0.32);
  border-radius: 4px;
  background: transparent;
  color: rgba(255, 246, 232, 0.78);
  font-size: 12px;
  cursor: pointer;
}

.intro__skip:hover {
  border-color: rgba(255, 246, 232, 0.6);
  color: #fff8ec;
}

/* Logo 只保留墨色图形：先 contain（方形不被裁），再反白成暖白，深色隧道里才看得见 */
.intro :deep(.scroll-expand__media) {
  object-fit: contain !important;
  filter: brightness(0) invert(1) opacity(0.94);
}

/* ScrollExpand 的提示字在深色底上用浅色 */
.intro :deep(.scroll-expand__title) {
  color: #fff8ec;
  text-shadow: 0 6px 40px rgba(0, 0, 0, 0.65);
  font-family: var(--font-display);
  letter-spacing: 0.02em;
}

.intro :deep(.scroll-expand__hint) {
  color: rgba(255, 246, 232, 0.62);
}
</style>

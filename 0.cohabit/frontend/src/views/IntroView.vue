<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ScrollExpand from '@/components/fx/ScrollExpand.vue'
import { useAuthStore } from '@/stores/auth'

/**
 * 进站开场：奶油纸网格 + 暖橙光晕 + 同心圆环，中心 logo 向下滚动时张开，
 * 滚到底自动进入登录页（已登录直接回落点）。
 * 背景用本站的包豪斯「奶油纸 + 墨线 + 爱马仕橙」配色；logo 放大动画沿用 ScrollExpand。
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

/** CTA 在 62% 之后淡入，落在底部，不压 logo */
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
  <div class="intro" :class="{ 'is-leaving': leaving }" :style="{ '--p': progress }">
    <!-- 新背景：奶油纸网格 + 暖橙光晕 + 同心圆环（随滚动轻微放大/淡出） -->
    <div class="intro__bg" aria-hidden="true">
      <div class="intro__glow" />
      <svg
        class="intro__rings"
        viewBox="0 0 1600 1600"
        preserveAspectRatio="xMidYMid meet"
        focusable="false"
      >
        <g class="intro__rings-static">
          <circle cx="800" cy="800" r="250" />
          <circle cx="800" cy="800" r="430" />
          <circle cx="800" cy="800" r="520" class="intro__ring-dashed" />
          <circle cx="800" cy="800" r="620" />
          <circle cx="800" cy="800" r="800" />
        </g>
        <g class="intro__arcs">
          <circle cx="800" cy="800" r="430" class="intro__arc intro__arc--coral" />
          <circle cx="800" cy="800" r="620" class="intro__arc intro__arc--coral" transform="rotate(180 800 800)" />
          <circle cx="800" cy="800" r="620" class="intro__arc intro__arc--ink" transform="rotate(96 800 800)" />
        </g>
        <g class="intro__dots">
          <circle cx="234.3" cy="234.3" r="7" />
          <circle cx="1365.7" cy="1365.7" r="7" />
        </g>
      </svg>
    </div>

    <ScrollExpand
      class="intro__expand"
      src="/brand/cohabit-mark.png"
      alt="Cohabit"
      scroll-hint="向下滚动，先把话说在前面"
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
      :overlay-scrim="0"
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
    radial-gradient(120% 90% at 50% 0%, #fffdf8 0%, #fffaf1 46%, #f7e6cd 100%);
  color: var(--ink);
  transition: opacity 260ms ease;
}

/* 包豪斯网格纸：56px 细线 + 280px 主格 */
.intro::before {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image:
    linear-gradient(90deg, rgba(54, 54, 54, 0.055) 1px, transparent 1px),
    linear-gradient(180deg, rgba(54, 54, 54, 0.055) 1px, transparent 1px),
    linear-gradient(90deg, rgba(54, 54, 54, 0.07) 1px, transparent 1px),
    linear-gradient(180deg, rgba(54, 54, 54, 0.07) 1px, transparent 1px);
  background-size: 56px 56px, 56px 56px, 280px 280px, 280px 280px;
  -webkit-mask-image: radial-gradient(120% 90% at 50% 46%, #000 0%, rgba(0, 0, 0, 0.7) 60%, rgba(0, 0, 0, 0.35) 100%);
  mask-image: radial-gradient(120% 90% at 50% 46%, #000 0%, rgba(0, 0, 0, 0.7) 60%, rgba(0, 0, 0, 0.35) 100%);
}

.intro.is-leaving {
  opacity: 0;
}

.intro__bg {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
}

.intro__glow {
  position: absolute;
  left: 50%;
  top: 46%;
  width: 110vmax;
  height: 110vmax;
  transform: translate(-50%, -50%) scale(calc(0.85 + var(--p) * 0.55));
  background: radial-gradient(
    circle,
    rgba(255, 138, 0, 0.26) 0%,
    rgba(255, 138, 0, 0.12) 32%,
    rgba(255, 138, 0, 0) 66%
  );
}

.intro__rings {
  position: absolute;
  left: 50%;
  top: 46%;
  width: 140vmax;
  height: 140vmax;
  transform: translate(-50%, -50%) scale(calc(0.9 + var(--p) * 0.45));
  opacity: calc(1 - var(--p) * 0.3);
}

.intro__rings-static circle {
  fill: none;
  stroke: rgba(54, 54, 54, 0.1);
  stroke-width: 1.4;
  vector-effect: non-scaling-stroke;
}

.intro__ring-dashed {
  stroke: rgba(54, 54, 54, 0.18) !important;
  stroke-dasharray: 4 14;
}

.intro__arcs {
  transform-box: fill-box;
  transform-origin: 50% 50%;
  animation: intro-spin 80s linear infinite;
}

.intro__arc {
  fill: none;
  stroke-width: 3;
  stroke-linecap: round;
  vector-effect: non-scaling-stroke;
}

.intro__arc--coral {
  stroke: var(--coral);
  stroke-dasharray: 180 2522;
}

.intro__arc--ink {
  stroke: rgba(54, 54, 54, 0.4);
  stroke-dasharray: 90 3805;
}

.intro__dots circle {
  fill: var(--coral);
}

@keyframes intro-spin {
  to {
    transform: rotate(360deg);
  }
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
  color: var(--ink);
  transition: opacity 120ms linear;
}

.intro__kicker {
  white-space: nowrap;
  margin: 0;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--coral-dark);
}

.intro__title {
  margin: 0;
  font-family: var(--font-display);
  max-width: 15em;
  font-size: clamp(24px, 3.4vw, 38px);
  letter-spacing: -0.03em;
  line-height: 1.18;
  text-wrap: balance;
  color: var(--ink);
  text-shadow: none;
}

.intro__lede {
  margin: 0;
  /* 一行说完：窄屏按屏宽微缩，绝不折行 */
  font-size: clamp(11.5px, 3.2vw, 14px);
  line-height: 1.6;
  white-space: nowrap;
  color: var(--ink-soft);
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
  color: var(--muted);
  /* 底部压一层奶油纸渐变，保证字能看清 */
  background: linear-gradient(to top, rgba(255, 250, 241, 0.96), rgba(255, 250, 241, 0));
}

.intro__skip {
  pointer-events: auto;
  padding: 6px 10px;
  border: 1.5px solid rgba(54, 54, 54, 0.4);
  border-radius: 4px;
  background: var(--paper-raised);
  color: var(--ink);
  font-size: 12px;
  cursor: pointer;
}

.intro__skip:hover {
  border-color: var(--ink);
  background: var(--coral-soft);
}

/* Logo 用原始墨色图形：奶油底上直接可见，加一点柔和落影 */
.intro :deep(.scroll-expand__media) {
  object-fit: contain !important;
  filter: drop-shadow(0 18px 36px rgba(54, 54, 54, 0.18));
}

/* ScrollExpand 的提示字在奶油底上用墨灰 */
.intro :deep(.scroll-expand__hint) {
  color: rgba(54, 54, 54, 0.55);
}

/* 装饰性圆环旋转尊重减弱动画设置 */
@media (prefers-reduced-motion: reduce) {
  .intro__arcs {
    animation: none;
  }
}
</style>

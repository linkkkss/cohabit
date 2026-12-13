<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { MatchScore } from '@/api/matching'
import FlipCard from '@/components/fx/FlipCard.vue'
import DimCompare from '@/components/match/DimCompare.vue'

/**
 * 匹配候选旋转木马（docs/05 §7.2 /match）。
 *
 * 数据顺序由后端给定（分数 → 完整度 → 更新时间 → uid），所以「契合度优先」就是
 * 打开时停在第一位；这里不重排，只负责把它转到正面。
 *
 * 3D 全用 CSS：卡片排在 `rotateY(i * step) translateZ(radius)` 的圆环上，
 * 圆环再 `translateZ(-radius) rotateY(angle)` 并由舞台给透视 —— 正面那张永远落在
 * z = 0、比例恒为 1，越靠边的卡片被推远、缩小、变暗。
 */
const props = defineProps<{
  items: MatchScore[]
  /** 我的标签，用于把共同标签标成橙色。 */
  sharedTags?: string[]
}>()

const emit = defineEmits<{
  (event: 'open', match: MatchScore): void
}>()

const MIN_CARD_W = 216
const MAX_CARD_W = 320

const stage = ref<HTMLElement | null>(null)
const stageWidth = ref(0)
const angle = ref(0)
const activeIndex = ref(0)
const dragging = ref(false)
/** 翻盖：记住是哪一张被翻到了背面（同一时刻只翻一张） */
const flippedUid = ref<string | null>(null)
/** 松手后用一次 CSS 过渡吸附到整格，省掉一套弹簧积分。 */
const animate = ref(false)

const count = computed(() => props.items.length)
const step = computed(() => 360 / Math.max(count.value, 1))

const cardWidth = computed(() => {
  const raw = stageWidth.value ? stageWidth.value * 0.26 : MAX_CARD_W
  return Math.round(Math.min(MAX_CARD_W, Math.max(MIN_CARD_W, raw)))
})
const cardHeight = computed(() => Math.round(cardWidth.value * 1.4))

/**
 * 可见卡片之间固定隔 46°，而不是 360 / 候选数 —— 否则候选一多，整圈挤成一排
 * 平板，参考图那种「中间一张正面、左右两张侧过去」的层叠感就没了。
 */
const DISPLAY_STEP = 58

/** 窄屏收一点角度，否则两侧卡片会被舞台裁掉一半。 */
const displayStep = computed(() => (stageWidth.value && stageWidth.value < 700 ? 40 : DISPLAY_STEP))

/**
 * 半径要略大于卡宽：太小时侧卡的近侧边会穿到正面卡片的平面上（z > 0），
 * Chrome 会按真实深度逐像素混合，结果就是橙色卡压住了一半文字。
 */
const radius = computed(() => cardWidth.value * 1.05)

/** 虚拟相机距离，用来把"环上的深度"折算成缩放比例。 */
const camera = computed(() => radius.value * 4.2)

const visual = computed(() => {
  const total = Math.max(count.value, 1)
  const half = total / 2
  /** 当前停在第几张（拖动时是小数）。 */
  const phase = -angle.value / step.value
  return props.items.map((match, index) => {
    let rel = (index - phase) % total
    if (rel < 0) rel += total
    if (rel > half) rel -= total
    const away = Math.abs(rel)
    const fade = away <= 1.2 ? 1 : away >= 2.6 ? 0 : 1 - (away - 1.2) / 1.4
    // 自己算投影：preserve-3d 的逐像素深度排序在两个平面相交时会把侧卡翻到正面卡之上，
    // 所以这里只输出 2D 结果（横向位移 + 缩放 + 水平压缩），叠放顺序完全由 z-index 决定。
    const theta = (rel * displayStep.value * Math.PI) / 180
    const depth = radius.value * (1 - Math.cos(theta))
    const fit = camera.value / (camera.value + depth)
    return {
      match,
      index,
      rel,
      opacity: fade,
      shift: radius.value * Math.sin(theta) * fit,
      scale: fit,
      tilt: (rel * displayStep.value) * 0.55,
      front: index === activeIndex.value,
      /** 正面的压在最上层，越靠边越低。 */
      layer: 1000 - Math.round(away * 10),
      /* 左侧一律深灰、右侧一律橙色（参考图的读法），不再按数组下标取模 ——
         那样在首尾相接时会左右同色 */
      tone: rel > 0 ? 'orange' : 'charcoal',
    }
  })
})

const current = computed(() => props.items[activeIndex.value] ?? null)
const padded = computed(() => String(activeIndex.value + 1).padStart(2, '0'))
const paddedTotal = computed(() => String(count.value).padStart(2, '0'))

function mod(value: number, base: number): number {
  return ((value % base) + base) % base
}

function syncActive(): void {
  if (!count.value) return
  activeIndex.value = mod(Math.round(-angle.value / step.value), count.value)
}

/** 转到第 index 张，走最短路径（避免从 0 一路甩到 340°）。 */
function goTo(index: number, immediate = false): void {
  if (!count.value) return
  const target = -index * step.value
  angle.value = target + 360 * Math.round((angle.value - target) / 360)
  animate.value = !immediate
  activeIndex.value = mod(index, count.value)
  flippedUid.value = null
}

function stepBy(delta: number): void {
  if (!count.value) return
  goTo(mod(activeIndex.value + delta, count.value))
}

/* ---------------- 指针拖动 ---------------- */

let pointerId: number | null = null
/** 这次按下有没有真的拖动过（用来区分点按与拖动）。 */
let moved = false
let startX = 0
let startAngle = 0
let lastX = 0
let lastTime = 0
/** 甩动速度，deg/ms。 */
let velocity = 0

/** 拖动灵敏度：横向滑过舞台三分之一，刚好推进一格。 */
function degreesPerPixel(): number {
  return (step.value * 2.9) / Math.max(stageWidth.value, 320)
}

function onPointerDown(event: PointerEvent): void {
  if (event.button !== 0 || count.value < 2) return
  /** 正面卡片自己会接管手势（点击翻面、横向拖动转卡）；这里让开，否则
   *  下面那句 setPointerCapture 会把指针从 FlipCard 手里抢走，翻盖就断了。 */
  if ((event.target as HTMLElement | null)?.closest?.('.flip-card')) return
  pointerId = event.pointerId
  /** 先不进入拖拽态、也不抢指针捕获：否则浏览器会把随后的 click 派给捕获元素，
   *  卡片本身的点击（转正 / 打开详情）就收不到了。 */
  moved = false
  dragging.value = false
  startX = event.clientX
  startAngle = angle.value
  lastX = event.clientX
  lastTime = performance.now()
  velocity = 0
}

function onPointerMove(event: PointerEvent): void {
  if (event.pointerId !== pointerId) return
  if (!moved) {
    if (Math.abs(event.clientX - startX) < 6) return
    moved = true
    dragging.value = true
    animate.value = false
    ;(event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId)
  }
  const perPixel = degreesPerPixel()
  angle.value = startAngle + (event.clientX - startX) * perPixel
  const now = performance.now()
  const dt = now - lastTime
  if (dt > 12) {
    velocity = ((event.clientX - lastX) / dt) * perPixel
    lastX = event.clientX
    lastTime = now
  }
  syncActive()
}

function onPointerUp(event: PointerEvent): void {
  if (event.pointerId !== pointerId) return
  pointerId = null
  if (!moved) {
    /** 只是点了一下，交给 click 处理。 */
    return
  }
  moved = false
  dragging.value = false
  /** 甩得越快，松手后多走一点再吸附。 */
  const cap = step.value * 1.2
  const projected = angle.value + Math.max(-cap, Math.min(cap, velocity * 120))
  goTo(mod(Math.round(-projected / step.value), Math.max(count.value, 1)))
  velocity = 0
}

function onWheel(event: WheelEvent): void {
  if (count.value < 2) return
  /**
   * 卡片翻到背面时，滚轮交还给页面：不拦默认行为，浏览器会把滚动交给
   * 最近的滚动容器（就是背面那段可滚的详情），到底后自然链动整页。
   * 否则用户想往下读详情，滚轮却在左右换人。
   */
  if (flippedUid.value) return
  const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY
  if (Math.abs(delta) < 16) return
  event.preventDefault()
  stepBy(delta > 0 ? 1 : -1)
}

function onKeydown(event: KeyboardEvent): void {
  /** 翻到背面时方向键也不再换人，避免正读详情被换掉 */
  if (flippedUid.value) return
  if (event.key === 'ArrowLeft') {
    stepBy(-1)
    event.preventDefault()
  } else if (event.key === 'ArrowRight') {
    stepBy(1)
    event.preventDefault()
  }
}

function onCardClick(index: number): void {
  if (dragging.value) return
  if (index !== activeIndex.value) {
    goTo(index)
    return
  }
  // 正面卡片交给 FlipCard：点一下翻盖，详情从背面「完整详情」进
}

function onFlipChange(uid: string, flipped: boolean): void {
  flippedUid.value = flipped ? uid : null
}

function flipBack(): void {
  flippedUid.value = null
}

/* ---------------- 尺寸与复位 ---------------- */

let observer: ResizeObserver | null = null

onMounted(() => {
  if (!stage.value) return
  stageWidth.value = stage.value.clientWidth
  observer = new ResizeObserver(([entry]) => {
    stageWidth.value = entry.contentRect.width
  })
  observer.observe(stage.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
})

/** 换了候选（筛选 / 加载更多）就回到最契合的那一张。 */
watch(
  () => props.items.map((item) => item.target.uid).join('|'),
  () => {
    angle.value = 0
    activeIndex.value = 0
    animate.value = false
  },
)

function onTransitionEnd(): void {
  animate.value = false
}

function initialOf(nickname: string): string {
  return nickname?.trim().slice(0, 1) || '?'
}
</script>

<template>
  <section v-if="count" class="profile-carousel" aria-roledescription="carousel" aria-label="匹配候选">
    <div ref="stage" class="pc-stage" @keydown="onKeydown">
      <div class="pc-glow" aria-hidden="true"></div>

      <div class="pc-view" role="group">
        <div
          class="pc-ring"
          :class="{ 'is-dragging': dragging, 'is-animated': animate }"
          :style="{
            '--pc-radius': `${radius}px`,
            perspective: `${Math.round(camera)}px`,
          }"
          @pointerdown="onPointerDown"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointercancel="onPointerUp"
          @wheel="onWheel"
          @transitionend="onTransitionEnd"
        >
          <article
            v-for="item in visual"
            :key="item.match.target.uid"
            class="pc-card"
            :class="[`pc-card--${item.tone}`, { 'is-front': item.front, 'is-flip': item.front }]"
            :style="{
              width: `${cardWidth}px`,
              height: `${cardHeight}px`,
              marginLeft: `${-cardWidth / 2}px`,
              marginTop: `${-cardHeight / 2}px`,
              transform: `translateX(${item.shift}px) scale(${item.scale}) rotateY(${item.tilt}deg)`,
              opacity: item.opacity,
              zIndex: item.layer,
              pointerEvents: item.opacity > 0.35 ? 'auto' : 'none',
            }"
            :aria-hidden="item.opacity < 0.35 ? 'true' : undefined"
            :aria-label="`${item.match.target.nickname}，契合度 ${item.match.score}`"
            @click="onCardClick(item.index)"
          >
            <FlipCard
              v-if="item.front"
              :width="cardWidth"
              :height="cardHeight"
              :radius="18"
              background="var(--pc-paper)"
              color="var(--pc-ink)"
              :shadow="false"
              :glare-opacity="0.12"
              :tilt-max="5"
              :hover-scale="1"
              :flipped="flippedUid === item.match.target.uid"
              :aria-label="`${item.match.target.nickname}，契合度 ${item.match.score}，点击翻看详情`"
              @flip-change="onFlipChange(item.match.target.uid, $event)"
            >
              <template #front>
                <div class="pc-face">
                  <header class="pc-top">
                    <span class="pc-label">匹配度</span>
                    <span class="pc-score">{{ item.match.score }}%</span>
                  </header>

                  <p class="pc-glyph" aria-hidden="true">{{ initialOf(item.match.target.nickname) }}</p>

                  <footer class="pc-foot">
                    <p class="pc-name">{{ item.match.target.nickname }}</p>
                    <p class="pc-meta">
                      {{ item.match.target.major }} · {{ item.match.target.grade }} 级
                    </p>
                    <p v-if="item.match.target.tags.length" class="pc-tags">
                      <span
                        v-for="tag in item.match.target.tags.slice(0, 3)"
                        :key="tag"
                        class="pc-tag"
                        :class="{ 'is-shared': sharedTags?.includes(tag) }"
                      >
                        {{ tag }}
                      </span>
                    </p>
                    <span v-if="item.match.conflicts.length" class="pc-flag">
                      有 {{ item.match.conflicts.length }} 项红线冲突
                    </span>
                    <span class="pc-open pc-open--hint">查看详情</span>
                  </footer>
                </div>
              </template>

              <template #back>
                <div class="pc-back">
                  <header class="pc-back-head">
                    <span class="pc-back-avatar" aria-hidden="true">
                      {{ initialOf(item.match.target.nickname) }}
                    </span>
                    <span class="pc-back-id">
                      <span class="pc-back-name">{{ item.match.target.nickname }}</span>
                      <span class="pc-back-meta">
                        {{ item.match.target.gender === 'MALE' ? '男' : '女' }} ·
                        {{ item.match.target.grade }} 级 ·
                        {{ item.match.target.major }}
                      </span>
                    </span>
                    <span class="pc-back-score">{{ item.match.score }}</span>
                  </header>

                  <p v-if="item.match.target.headline" class="pc-back-line">
                    {{ item.match.target.headline }}
                  </p>

                  <p v-if="item.match.target.tags.length" class="pc-back-tags">
                    <span
                      v-for="tag in item.match.target.tags.slice(0, 4)"
                      :key="tag"
                      class="pc-back-tag"
                      :class="{ 'is-shared': sharedTags?.includes(tag) }"
                    >
                      {{ tag }}
                    </span>
                  </p>

                  <section v-if="item.match.reasons.length" class="pc-back-block">
                    <p class="pc-back-title">为什么可能合拍</p>
                    <ul class="pc-back-reasons">
                      <li v-for="reason in item.match.reasons.slice(0, 3)" :key="reason">
                        {{ reason }}
                      </li>
                    </ul>
                  </section>

                  <section class="pc-back-block">
                    <p class="pc-back-title">六维对比</p>
                    <DimCompare :dims="item.match.dims" class="pc-back-dims" />
                  </section>

                  <p v-if="item.match.conflicts.length" class="pc-back-flag">
                    有 {{ item.match.conflicts.length }} 项红线冲突：{{
                      item.match.conflicts.map((c) => c.label || c.red_line).join('、')
                    }}
                  </p>

                  <footer class="pc-back-foot">
                    <button type="button" class="pc-back-more" @click.stop="emit('open', item.match)">
                      完整详情
                    </button>
                    <button type="button" class="pc-back-close" @click.stop="flipBack()">
                      收起
                    </button>
                  </footer>
                </div>
              </template>
            </FlipCard>

            <template v-else>
              <header class="pc-top">
                <span class="pc-score">{{ item.match.score }}%</span>
              </header>

              <p class="pc-glyph" aria-hidden="true">{{ initialOf(item.match.target.nickname) }}</p>
            </template>
          </article>
        </div>
      </div>

      <p class="pc-live" aria-live="polite">
        第 {{ activeIndex + 1 }} 位，共 {{ count }} 位：{{ current?.target.nickname }}，
        契合度 {{ current?.score }}，{{ current?.target.major }} {{ current?.target.grade }} 级
      </p>
    </div>

    <div class="pc-bar">
      <button
        class="pc-arrow"
        type="button"
        aria-label="上一个候选"
        :disabled="count < 2"
        @click="stepBy(-1)"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M14.5 5 8 12l6.5 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>

      <p class="pc-counter" aria-hidden="true">
        <span class="pc-counter-now">{{ padded }}</span>
        <span class="pc-counter-sep">/</span>
        <span>{{ paddedTotal }}</span>
      </p>

      <button
        class="pc-arrow"
        type="button"
        aria-label="下一个候选"
        :disabled="count < 2"
        @click="stepBy(1)"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M9.5 5 16 12l-6.5 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>
    </div>

    <ul class="pc-dots" aria-label="候选位置">
      <li v-for="item in visual" :key="`dot-${item.match.target.uid}`">
        <button
          type="button"
          :class="{ 'is-active': item.front }"
          :aria-label="`第 ${item.index + 1} 位：${item.match.target.nickname}`"
          :aria-current="item.front ? 'true' : undefined"
          @click="goTo(item.index)"
        />
      </li>
    </ul>

    <p class="pc-hint">
      左右拖动或按方向键翻页 · 当前第 {{ activeIndex + 1 }} 位，契合度 {{ current?.score ?? 0 }}
    </p>
  </section>
</template>

<style scoped>
.profile-carousel {
  margin-top: 8px;
}

.pc-stage {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  height: clamp(430px, 58vh, 566px);
  padding: 28px 0 12px;
  overflow: hidden;
  border-radius: 20px;
  background:
    radial-gradient(90% 75% at 50% 6%, rgba(255, 138, 0, 0.46), rgba(255, 138, 0, 0) 66%),
    radial-gradient(140% 120% at 50% 120%, rgba(0, 0, 0, 0.55), rgba(0, 0, 0, 0) 60%),
    linear-gradient(180deg, #1b1208 0%, #140d07 55%, #0b0704 100%);
  isolation: isolate;
}

/* 两侧卡片在窄屏会被舞台裁到，用一层暗角让"露出半张"看起来是故意的 */
.pc-stage::after {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: linear-gradient(
    90deg,
    rgba(11, 7, 4, 0.92) 0%,
    rgba(11, 7, 4, 0) 11%,
    rgba(11, 7, 4, 0) 89%,
    rgba(11, 7, 4, 0.92) 100%
  );
}

.pc-glow {
  position: absolute;
  inset: -6% 18% 24%;
  background: radial-gradient(closest-side, rgba(255, 150, 20, 0.5), rgba(255, 150, 20, 0));
  filter: blur(46px);
  pointer-events: none;
}

.pc-view {
  position: relative;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.pc-ring {
  position: relative;
  width: 0;
  height: 0;
  cursor: grab;
  touch-action: pan-y;
  /* 透视放在这一层：每张卡各自投影出梯形，叠放顺序仍由 z-index 决定 */
  perspective-origin: 50% 50%;
}

.pc-ring.is-dragging {
  cursor: grabbing;
}

/* 旋转动画落在卡片自己身上：每次换位都是一次 2D 插值，不会再出现 3D 穿插 */
.pc-ring.is-animated .pc-card {
  transition:
    transform 520ms cubic-bezier(0.22, 1, 0.36, 1),
    opacity 260ms ease,
    background-color 320ms ease,
    color 320ms ease;
}

.pc-card {
  --pc-ink: #1b1409;
  --pc-paper: #fdf2e0;
  position: absolute;
  left: 0;
  top: 0;
  display: flex;
  flex-direction: column;
  padding: 22px 22px 20px;
  border-radius: 18px;
  color: var(--pc-ink);
  background: var(--pc-paper);
  transform-origin: center center;
  backface-visibility: hidden;
  will-change: transform, opacity;
  box-shadow:
    0 18px 44px rgba(0, 0, 0, 0.42),
    0 0 0 1px rgba(255, 255, 255, 0.08) inset;
  transition:
    opacity 260ms ease,
    background-color 320ms ease,
    color 320ms ease;
  transform-style: flat;
}

.pc-card--charcoal {
  --pc-ink: #f6e3cd;
  --pc-paper: #38312a;
  color: var(--pc-ink);
}

.pc-card--orange {
  --pc-ink: #16100a;
  --pc-paper: #ff8a00;
  color: var(--pc-ink);
}

.pc-card.is-front {
  --pc-ink: #1b1409;
  --pc-paper: #fdf2e0;
  color: var(--pc-ink);
}

/* 正面卡片的字是墨色，橙色留给侧面那两张 */
.pc-card.is-front .pc-glyph,
.pc-card.is-front .pc-score {
  color: var(--pc-ink);
}

.pc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 26px;
}

.pc-label {
  font-size: 11.5px;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: color-mix(in srgb, var(--pc-ink) 52%, transparent);
}

.pc-score {
  margin-left: auto;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: var(--pc-ink);
  background: color-mix(in srgb, var(--pc-paper) 82%, #ffffff);
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--pc-ink) 14%, transparent) inset;
}

/* 侧面两张的分数药丸：深色卡上用浅底，橙色卡上用墨底，否则糊成一团 */
.pc-card--charcoal .pc-score {
  background: rgba(255, 255, 255, 0.16);
}

.pc-card--orange .pc-score {
  background: rgba(0, 0, 0, 0.18);
}

.pc-glyph {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0;
  font-family: var(--font-serif-glyph, 'Noto Serif SC', 'Songti SC', serif);
  font-size: clamp(76px, 9vw, 118px);
  line-height: 1;
  letter-spacing: 0.02em;
  color: var(--pc-ink);
  user-select: none;
}

.pc-card--charcoal .pc-glyph {
  color: #ff8a00;
}

.pc-foot {
  display: grid;
  gap: 6px;
}

.pc-name {
  margin: 0;
  font-size: 19px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.pc-meta {
  margin: 0;
  font-size: 12.5px;
  color: color-mix(in srgb, var(--pc-ink) 62%, transparent);
}

.pc-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 4px 0 0;
}

.pc-tag {
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11.5px;
  color: color-mix(in srgb, var(--pc-ink) 78%, transparent);
  background: color-mix(in srgb, var(--pc-ink) 8%, transparent);
}

.pc-tag.is-shared {
  color: #6f3a00;
  background: rgba(255, 138, 0, 0.16);
  box-shadow: 0 0 0 1px rgba(255, 138, 0, 0.34) inset;
}

.pc-flag {
  font-size: 11.5px;
  color: #7a3f04;
}

.pc-open {
  justify-self: start;
  margin-top: 10px;
  padding: 8px 14px;
  border: 0;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  color: #fff6e8;
  background: #1b1409;
  cursor: pointer;
  transition: transform 160ms ease, background-color 160ms ease;
}

.pc-open:hover {
  transform: translateY(-1px);
  background: #a85a00;
}

.pc-live {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

/* ---------------- 控制条 ---------------- */

.pc-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 22px;
  margin-top: 14px;
}

.pc-arrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border: 1px solid rgba(255, 190, 120, 0.28);
  border-radius: 999px;
  color: #ffd7a3;
  background: #241a10;
  cursor: pointer;
  transition: background-color 160ms ease, color 160ms ease, transform 160ms ease;
}

.pc-arrow svg {
  width: 20px;
  height: 20px;
}

.pc-arrow:hover:not(:disabled) {
  color: #16100a;
  background: #ff8a00;
  transform: translateY(-1px);
}

.pc-arrow:disabled {
  opacity: 0.4;
  cursor: default;
}

.pc-counter {
  margin: 0;
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  font-family: var(--font-display, 'Space Grotesk', sans-serif);
  font-size: 15px;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.08em;
  /* 亮橙在奶油底上只有 2.27:1，计数是正文尺寸，用深橙 4.6:1 */
  color: var(--coral-dark);
}

.pc-counter-sep {
  opacity: 0.5;
}

.pc-dots {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  justify-content: center;
  margin: 10px 0 0;
  padding: 0;
  list-style: none;
}

/* 圆点本身 7px，但可点区要 24×24（WCAG 2.2 目标尺寸） */
.pc-dots button {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
}

.pc-dots button::before {
  content: '';
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: var(--line-strong);
  transition:
    background-color 160ms ease,
    width 200ms ease;
}

.pc-dots button:hover::before {
  background: var(--coral-dark);
}

.pc-dots button.is-active::before {
  width: 20px;
  background: var(--coral-dark);
}

.pc-hint {
  margin: 10px 0 0;
  padding: 0 12px;
  text-align: center;
  font-size: 12px;
  color: var(--muted);
}

@media (max-width: 640px) {
  .profile-carousel {
    /* 底部停靠栏是 fixed 的，这里留出高度，滚到底不会被遮住 */
    padding-bottom: 96px;
  }

  .pc-stage {
    height: 380px;
    border-radius: 14px;
  }

  .pc-card {
    padding: 16px 16px 14px;
    border-radius: 14px;
  }

  .pc-name {
    font-size: 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .pc-ring.is-animated,
  .pc-card,
  .pc-dots button {
    transition: none;
  }
}


/* ---------------- 正面卡：可以翻盖 ---------------- */

/* 正面那张卡片本体让给 FlipCard，自己只占位 */
.pc-card.is-flip {
  padding: 0;
  border: none;
  background: transparent;
  box-shadow: none;
  overflow: visible;
}

/* 两面共用：卡片内部布局 */
.pc-face {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 22px;
  color: var(--pc-ink);
}

.pc-face .pc-top {
  padding: 0;
}

.pc-face .pc-glyph {
  margin: 0;
}

.pc-open--hint {
  display: inline-flex;
  align-items: center;
  height: 34px;
  padding: 0 14px;
  border-radius: 999px;
  background: var(--pc-ink);
  color: var(--pc-paper);
  font-size: 12.5px;
  font-weight: 600;
}

/* ---------------- 背面：详情 ---------------- */

.pc-back {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
  padding: 18px 18px 14px;
  overflow-y: auto;
  scrollbar-width: thin;
  color: var(--pc-ink);
}

.pc-back-head {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
}

.pc-back-avatar {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border: 1.5px solid var(--pc-ink);
  border-radius: 50%;
  font-family: var(--font-serif, inherit);
  font-size: 19px;
  line-height: 1;
}

.pc-back-id {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.pc-back-name {
  overflow: hidden;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.2;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pc-back-meta {
  white-space: normal;
  overflow: hidden;
  color: color-mix(in srgb, var(--pc-ink) 62%, transparent);
  font-size: 11.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pc-back-score {
  font-family: var(--font-serif, inherit);
  font-size: 26px;
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.pc-back-line {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
}

.pc-back-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin: 0;
}

.pc-back-tag {
  padding: 2px 7px;
  border: 1px solid color-mix(in srgb, var(--pc-ink) 32%, transparent);
  border-radius: 3px;
  font-size: 11px;
  line-height: 1.5;
}

.pc-back-tag.is-shared {
  border-color: var(--coral-dark, #a85a00);
  background: color-mix(in srgb, var(--coral, #ff8a00) 14%, transparent);
  /* 浅橙底上 #a85a00 只有 3.6:1，压深到 #6f3a00 */
  color: #6f3a00;
}

.pc-back-block {
  display: grid;
  gap: 6px;
  padding-top: 10px;
  border-top: 1.5px solid color-mix(in srgb, var(--pc-ink) 16%, transparent);
}

.pc-back-title {
  margin: 0;
  color: color-mix(in srgb, var(--pc-ink) 72%, transparent);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.pc-back-reasons {
  display: grid;
  gap: 5px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.pc-back-reasons li {
  position: relative;
  padding-left: 12px;
  font-size: 12px;
  line-height: 1.55;
}

.pc-back-reasons li::before {
  position: absolute;
  left: 0;
  top: 7px;
  width: 5px;
  height: 2px;
  background: var(--coral-dark, #a85a00);
  content: '';
}

.pc-back-dims {
  gap: 6px;
}

.pc-back-dims :deep(.dim-compare-row) {
  grid-template-columns: 30px minmax(0, 1fr) 26px;
  gap: 7px;
}

.pc-back-dims :deep(.dim-compare-label) {
  font-size: 11.5px;
}

.pc-back-dims :deep(.dim-compare-value) {
  font-size: 11.5px;
}

.pc-back-dims :deep(.dim-compare-track) {
  height: 5px;
  border-radius: 0;
}

.pc-back-dims :deep(.dim-compare-fill) {
  border-radius: 0;
}

.pc-back-dims :deep(.dim-compare-legend) {
  display: none;
}

.pc-back-flag {
  margin: 0;
  padding: 6px 8px;
  border-left: 3px solid var(--coral-dark, #a85a00);
  color: var(--ink, #2b1b08);
  background: color-mix(in srgb, var(--coral, #ff8a00) 10%, transparent);
  font-size: 11.5px;
  line-height: 1.5;
}

.pc-back-foot {
  position: sticky;
  bottom: -10px;
  display: flex;
  gap: 8px;
  margin-top: auto;
  padding: 12px 0 8px;
  background: linear-gradient(to top, var(--pc-paper) 72%, transparent);
}

.pc-back-more,
.pc-back-close {
  flex: 1;
  height: 34px;
  border: 1.5px solid var(--pc-ink);
  border-radius: 4px;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.pc-back-more {
  background: var(--pc-ink);
  color: var(--pc-paper);
}

.pc-back-close {
  background: transparent;
  color: var(--pc-ink);
}

.pc-back-more:hover,
.pc-back-close:hover {
  transform: translateY(-1px);
}

/* 窄屏背面：去掉头像圈，把宽度让给名字和资料行 */
@media (max-width: 640px) {
  .pc-back-avatar {
    display: none;
  }

  .pc-back-head {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .pc-back {
    padding: 14px 14px 10px;
  }
}
</style>

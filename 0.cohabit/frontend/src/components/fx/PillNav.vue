<script setup lang="ts">
/**
 * PillNav（React Bits 移植）：胶囊导航。
 *
 * 三层动效叠在一起：
 * - 一块高亮药丸在条内滑动（位置与宽度都缓动，带一点过冲）
 * - 指针停到某项时，一枚圆点从底部涨开、文字滚上去换色
 * - 当前页用实心墨块标出来，滚动/跳转后高亮自动归位
 *
 * 宽度不够时交给外层换成 Dock，不在组件里塞汉堡菜单。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import NavGlyph from './NavGlyph.vue'
import { RouterLink, useRoute } from 'vue-router'

const props = withDefaults(
  defineProps<{
    items: { label: string; to: string; icon?: string; badge?: number }[]
    ariaLabel?: string
  }>(),
  { ariaLabel: '主导航' },
)

const route = useRoute()
const trackRef = ref<HTMLElement | null>(null)
const itemRefs = ref<HTMLElement[]>([])

const hovered = ref(-1)
const glide = ref({ x: 0, w: 0, ready: false })

const activeIndex = computed(() => {
  const path = route.path
  const exact = props.items.findIndex((item) => path === item.to)
  if (exact >= 0) return exact
  return props.items.findIndex((item) => path.startsWith(`${item.to}/`))
})

const targetIndex = computed(() => (hovered.value >= 0 ? hovered.value : activeIndex.value))

function measure() {
  const track = trackRef.value
  if (!track) return
  const index = targetIndex.value
  const el = itemRefs.value[index]
  if (!el) {
    glide.value = { ...glide.value, ready: false }
    return
  }
  glide.value = { x: el.offsetLeft, w: el.offsetWidth, ready: true }
}

let observer: ResizeObserver | null = null

function scheduleMeasure() {
  void nextTick(measure)
}

watch(targetIndex, scheduleMeasure)
watch(
  () => props.items.length,
  scheduleMeasure,
)

onMounted(() => {
  scheduleMeasure()
  if (typeof ResizeObserver !== 'undefined' && trackRef.value) {
    observer = new ResizeObserver(() => measure())
    observer.observe(trackRef.value)
  }
  window.addEventListener('resize', measure)
  document.fonts?.ready.then(() => measure()).catch(() => {})
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
  window.removeEventListener('resize', measure)
})
</script>

<template>
  <nav class="pill-nav" :aria-label="props.ariaLabel" @pointerleave="hovered = -1">
    <div ref="trackRef" class="pill-nav-track">
      <span
        class="pill-nav-glide"
        :class="{ 'is-ready': glide.ready, 'is-idle': targetIndex < 0 }"
        :style="{ transform: `translateX(${glide.x}px)`, width: `${glide.w}px` }"
        aria-hidden="true"
      />
      <ul class="pill-nav-list">
        <li
          v-for="(item, index) in props.items"
          :key="item.to"
          :ref="(el) => el && (itemRefs[index] = el as HTMLElement)"
          class="pill-nav-item"
          :class="{ 'is-active': index === activeIndex, 'is-hovered': index === hovered }"
          @pointerenter="hovered = index"
        >
          <RouterLink class="pill-nav-link" :to="item.to" :aria-current="index === activeIndex ? 'page' : undefined">
            <span class="pill-nav-fill" aria-hidden="true" />
            <span class="pill-nav-face">
              <NavGlyph v-if="item.icon" class="pill-nav-glyph" :name="item.icon" :stroke-width="1.6" />
              <span>{{ item.label }}</span>
              <span
                v-if="item.badge && item.badge > 0"
                class="pill-nav-badge"
                :aria-label="`${item.badge} 条未读`"
              >
                {{ item.badge > 9 ? '9+' : item.badge }}
              </span>
            </span>
            <span v-if="index !== activeIndex" class="pill-nav-face-alt" aria-hidden="true">
              <NavGlyph v-if="item.icon" class="pill-nav-glyph" :name="item.icon" :stroke-width="1.6" />
              <span>{{ item.label }}</span>
              <span v-if="item.badge && item.badge > 0" class="pill-nav-badge">{{
                item.badge > 9 ? '9+' : item.badge
              }}</span>
            </span>
          </RouterLink>
        </li>
      </ul>
    </div>
  </nav>
</template>

<style scoped>
.pill-nav {
  display: flex;
  min-width: 0;
}

.pill-nav-track {
  position: relative;
  display: flex;
  align-items: center;
  height: 44px;
  padding: 4px;
  border: 2px solid var(--ink, #363636);
  border-radius: 999px;
  background: var(--paper-raised, #fffaf1);
  box-shadow: 4px 4px 0 var(--ink, #363636);
}

.pill-nav-glide {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 0;
  z-index: 0;
  border-radius: 999px;
  background: var(--coral, #ff8a00);
  opacity: 0;
  transition:
    transform 520ms cubic-bezier(0.34, 1.36, 0.64, 1),
    width 520ms cubic-bezier(0.34, 1.36, 0.64, 1),
    opacity 180ms ease;
  pointer-events: none;
}

.pill-nav-glide.is-ready {
  opacity: 0.18;
}

.pill-nav-glide.is-idle {
  opacity: 0;
}

.pill-nav-list {
  position: relative;
  z-index: 1;
  display: flex;
  margin: 0;
  padding: 0;
  list-style: none;
}

.pill-nav-item {
  display: flex;
}

.pill-nav-link {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  padding: 0 18px;
  overflow: hidden;
  border-radius: 999px;
  color: var(--ink, #363636);
  font-size: 14px;
  /* 600 在 14px 的汉字上会糊成一团（笔画挨在一起），500 才分得开 */
  font-weight: 500;
  letter-spacing: 0.04em;
  line-height: 1;
  text-decoration: none;
  isolation: isolate;
  outline: none;
}

.pill-nav-fill {
  position: absolute;
  bottom: 0;
  left: 50%;
  z-index: -1;
  width: 150%;
  aspect-ratio: 1;
  border-radius: 50%;
  background: var(--ink, #363636);
  transform: translate(-50%, 60%) scale(0);
  transition: transform 380ms cubic-bezier(0.4, 0, 0.2, 1);
}

.pill-nav-item.is-hovered .pill-nav-fill {
  transform: translate(-50%, 22%) scale(1);
}

.pill-nav-glyph {
  width: 14px;
  height: 14px;
  flex: none;
}

.pill-nav-face {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: transform 360ms cubic-bezier(0.22, 1, 0.36, 1);
}

.pill-nav-face-alt {
  position: absolute;
  inset: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: var(--paper, #fffaf1);
  /* 第二层文字平时完全隐藏：它靠 translateY 排在按钮下方，
     只靠 overflow 裁切在部分浏览器里会漏出来 */
  opacity: 0;
  transform: translateY(120%);
  transition:
    transform 360ms cubic-bezier(0.22, 1, 0.36, 1),
    opacity 150ms ease;
}

.pill-nav-item.is-hovered .pill-nav-face {
  transform: translateY(-140%);
}

.pill-nav-item.is-hovered .pill-nav-face-alt {
  opacity: 1;
  transform: translateY(0);
}

.pill-nav-item.is-active .pill-nav-link {
  background: var(--ink, #363636);
  color: var(--paper, #fffaf1);
}

.pill-nav-item.is-active .pill-nav-face-alt {
  color: var(--ink, #363636);
}

/* 当前页不参与"文字上滚"：它已经有实心块了，再滚一次会两层文字叠在一起 */
.pill-nav-item.is-active .pill-nav-face {
  transform: none;
}

.pill-nav-item.is-active .pill-nav-face-alt {
  opacity: 0;
}

.pill-nav-item.is-active.is-hovered .pill-nav-fill {
  transform: translate(-50%, 60%) scale(0);
}

.pill-nav-item.is-active .pill-nav-fill {
  background: var(--paper, #fffaf1);
}

.pill-nav-badge {
  display: inline-grid;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  place-items: center;
  border-radius: 3px;
  background: var(--coral, #ff8a00);
  color: #2a1a05;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.pill-nav-link:focus-visible {
  outline: 2px solid var(--coral, #ff8a00);
  outline-offset: 2px;
}

@media (prefers-reduced-motion: reduce) {
  .pill-nav-glide,
  .pill-nav-fill,
  .pill-nav-face,
  .pill-nav-face-alt {
    transition-duration: 1ms;
  }
}
</style>

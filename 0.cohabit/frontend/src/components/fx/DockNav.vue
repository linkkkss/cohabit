<script setup lang="ts">
/**
 * DockNav（React Bits Dock 移植）：底部停靠栏，指针靠近时图标依次放大。
 *
 * 放大按到指针的距离做余弦衰减，越近越大；离开后所有图标回弹到基准尺寸。
 * 触屏没有 hover，就退化成普通的大号点击区。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import NavGlyph from './NavGlyph.vue'
import { useRoute, useRouter } from 'vue-router'

const props = withDefaults(
  defineProps<{
    items: { label: string; to: string; icon: string; badge?: number }[]
  }>(),
  {},
)

const route = useRoute()
const router = useRouter()
const dockRef = ref<HTMLElement | null>(null)
const itemRefs = ref<HTMLElement[]>([])

const BASE = 46
const PEAK = 62
const REACH = 130

let pointerX: number | null = null
let frame = 0

const activeIndex = computed(() => {
  const path = route.path
  const exact = props.items.findIndex((item) => path === item.to)
  if (exact >= 0) return exact
  return props.items.findIndex((item) => path.startsWith(`${item.to}/`))
})

function apply() {
  frame = 0
  itemRefs.value.forEach((el) => {
    if (!el) return
    let size = BASE
    if (pointerX !== null) {
      const rect = el.getBoundingClientRect()
      const center = rect.left + rect.width / 2
      const distance = Math.abs(pointerX - center)
      if (distance < REACH) size = BASE + (PEAK - BASE) * Math.cos((distance / REACH) * (Math.PI / 2)) ** 2
    }
    // 只给宽度：高度交给 CSS（图标 46 + 标签行），写死高度会把标签挤出去
    el.style.width = `${size.toFixed(1)}px`
    el.style.setProperty('--dock-scale', (size / BASE).toFixed(3))
  })
}

function wake() {
  if (!frame) frame = requestAnimationFrame(apply)
}

function onPointerMove(event: PointerEvent) {
  if (event.pointerType === 'touch') return
  pointerX = event.clientX
  wake()
}

function onPointerLeave() {
  pointerX = null
  wake()
}

function go(to: string) {
  if (route.path !== to) void router.push(to)
}

onMounted(() => {
  window.addEventListener('pointermove', onPointerMove, { passive: true })
  apply()
})

onBeforeUnmount(() => {
  window.removeEventListener('pointermove', onPointerMove)
  if (frame) cancelAnimationFrame(frame)
  frame = 0
})
</script>

<template>
  <nav class="dock" aria-label="快捷导航" @pointerleave="onPointerLeave">
    <div ref="dockRef" class="dock-panel">
      <button
        v-for="(item, index) in props.items"
        :key="item.to"
        :ref="(el) => el && (itemRefs[index] = el as HTMLElement)"
        type="button"
        class="dock-item"
        :class="{ 'is-active': index === activeIndex }"
        :aria-current="index === activeIndex ? 'page' : undefined"
        :aria-label="item.badge && item.badge > 0 ? `${item.label}，${item.badge} 条未读` : item.label"
        @click="go(item.to)"
      >
        <span class="dock-tile">
          <NavGlyph :name="item.icon" :stroke-width="1.8" />
          <span v-if="item.badge && item.badge > 0" class="dock-badge">{{ item.badge > 9 ? '9+' : item.badge }}</span>
        </span>
        <span class="dock-label">{{ item.label }}</span>
      </button>
    </div>
  </nav>
</template>

<style scoped>
.dock {
  position: fixed;
  right: 0;
  bottom: calc(10px + env(safe-area-inset-bottom, 0px));
  left: 0;
  z-index: 30;
  display: none;
  justify-content: center;
  padding: 0 12px;
  pointer-events: none;
}

.dock-panel {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 7px 10px;
  border: 2px solid var(--ink, #363636);
  border-radius: 20px;
  background: color-mix(in srgb, var(--paper-raised, #fffaf1) 92%, transparent);
  box-shadow: 4px 4px 0 var(--ink, #363636);
  backdrop-filter: blur(14px) saturate(1.4);
  pointer-events: auto;
}

.dock-item {
  display: grid;
  grid-template-rows: auto auto;
  width: calc(52px * var(--dock-scale, 1));
  padding: 0 0 3px;
  place-items: center;
  border: 0;
  border-radius: 14px;
  background: none;
  color: var(--ink, #363636);
  cursor: pointer;
  transition: width 160ms cubic-bezier(0.22, 1, 0.36, 1);
  -webkit-tap-highlight-color: transparent;
}

.dock-tile {
  position: relative;
  display: grid;
  width: calc(46px * var(--dock-scale, 1));
  height: calc(46px * var(--dock-scale, 1));
  transition:
    width 160ms cubic-bezier(0.22, 1, 0.36, 1),
    height 160ms cubic-bezier(0.22, 1, 0.36, 1);
  place-items: center;
  border: 1.5px solid transparent;
  border-radius: 12px;
  background: var(--paper, #fffaf1);
  transition: background 0.2s ease;
}

.dock-tile svg {
  width: 46%;
  height: 46%;
}

.dock-item.is-active .dock-tile {
  border-color: var(--ink, #363636);
  background: var(--ink, #363636);
  color: var(--paper, #fffaf1);
  box-shadow: 2px 2px 0 var(--coral, #ff8a00);
}

.dock-item:active .dock-tile {
  transform: translateY(1px);
}

.dock-badge {
  position: absolute;
  top: -4px;
  right: -4px;
  display: grid;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  place-items: center;
  border: 1.5px solid var(--ink, #363636);
  border-radius: 4px;
  background: var(--coral, #ff8a00);
  color: #2a1a05;
  font-size: 9.5px;
  font-weight: 700;
  line-height: 1;
}

/* 标签常驻在图标下面：图标单独认不出「寝室」还是「广场」 */
.dock-label {
  padding-top: 4px;
  color: color-mix(in srgb, var(--ink, #363636) 62%, transparent);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
}

.dock-item.is-active .dock-label {
  color: var(--ink, #363636);
}

@media (max-width: 899px) {
  .dock {
    display: flex;
  }
}

@media (prefers-reduced-motion: reduce) {
  .dock-item {
    transition: none;
  }
}
</style>

<script setup lang="ts">
/**
 * FlowingMenu（React Bits 移植）：菜单行被悬停时，一条深色带子从下往上流进来。
 *
 * 带子里是一串重复的菜单名横向滚动，行尾的小注记同时向右让开，
 * 行本身不换字号、不跳位置，保证 4 行菜单在任何宽度下都不抖。
 */
defineProps<{
  items: { to: string; label: string; hint?: string; badge?: number }[]
  ariaLabel?: string
}>()

import { RouterLink, useRoute } from 'vue-router'

const route = useRoute()
</script>

<template>
  <nav class="flowing-menu" :aria-label="ariaLabel ?? '更多页面'">
    <RouterLink
      v-for="item in items"
      :key="item.to"
      class="fm-row"
      :class="{ 'is-active': route.path === item.to }"
      :to="item.to"
    >
      <span class="fm-flow" aria-hidden="true">
        <span class="fm-flow-track">
          <span v-for="repeat in 6" :key="repeat" class="fm-marquee-unit">{{ item.label }}</span>
        </span>
      </span>
      <span class="fm-text">
        <span class="fm-label">{{ item.label }}</span>
        <span v-if="item.hint" class="fm-hint">{{ item.hint }}</span>
        <span v-if="item.badge && item.badge > 0" class="fm-badge">{{ item.badge }}</span>
      </span>
    </RouterLink>
  </nav>
</template>

<style scoped>
.flowing-menu {
  display: grid;
}

.fm-row {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  overflow: hidden;
  padding: 9px 10px;
  border-top: 1px solid var(--line-soft, #f2e3cb);
  color: var(--ink, #363636);
  font-size: 13px;
  text-decoration: none;
  isolation: isolate;
}

.fm-row:first-child {
  border-top: 0;
}

.fm-flow {
  position: absolute;
  inset: 0;
  z-index: -1;
  display: flex;
  align-items: center;
  overflow: hidden;
  background: var(--ink, #363636);
  transform: translateY(101%);
  transition: transform 460ms cubic-bezier(0.22, 1, 0.36, 1);
}

.fm-flow-track {
  display: flex;
  flex: none;
  min-width: 200%;
  animation: fm-slide 7s linear infinite;
  animation-play-state: paused;
}

.fm-marquee-unit {
  flex: none;
  padding: 0 14px;
  color: var(--paper, #fffaf1);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
  white-space: nowrap;
  /* 只当纹理用，压在下面的文字仍然要是主角 */
  opacity: 0.16;
}

.fm-marquee-unit::after {
  content: '';
  display: inline-block;
  width: 22px;
  height: 1px;
  margin-left: 14px;
  vertical-align: middle;
  background: var(--coral, #ff8a00);
}

.fm-row:hover .fm-flow,
.fm-row:focus-visible .fm-flow {
  transform: translateY(0);
}

.fm-row:hover .fm-flow-track,
.fm-row:focus-visible .fm-flow-track {
  animation-play-state: running;
}

.fm-row:hover .fm-text,
.fm-row:focus-visible .fm-text {
  color: var(--paper, #fffaf1);
}

.fm-text {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  justify-content: space-between;
  transition: color 220ms ease;
}

.fm-label {
  font-weight: 600;
}

.fm-hint {
  color: var(--muted, #6f6252);
  font-size: 11.5px;
  transition: color 220ms ease;
}

.fm-row:hover .fm-hint,
.fm-row:focus-visible .fm-hint {
  color: color-mix(in srgb, var(--paper, #fffaf1) 78%, transparent);
}

.fm-badge {
  display: inline-grid;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  place-items: center;
  border-radius: 3px;
  background: var(--coral, #ff8a00);
  color: #2a1a05;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
}

.fm-row.is-active {
  box-shadow: inset 3px 0 0 var(--coral, #ff8a00);
}

.fm-row.is-active .fm-label {
  font-weight: 700;
}

@keyframes fm-slide {
  from {
    transform: translateX(0);
  }
  to {
    transform: translateX(-33.333%);
  }
}

@media (prefers-reduced-motion: reduce) {
  .fm-flow {
    transition: none;
  }

  .fm-flow-track {
    animation: none;
  }
}
</style>

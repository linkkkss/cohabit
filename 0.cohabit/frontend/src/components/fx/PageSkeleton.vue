<script setup lang="ts">
/**
 * 页面级骨架屏：首屏路由还没加载完时顶上来。
 *
 * 形状照着真实页面搭——头图区两条大标题、一段引言、下面三张卡，
 * 每块灰底上都有一道斜光从左下扫到右上，比单纯的呼吸动画更像"在加载"。
 */
withDefaults(
  defineProps<{
    label?: string
    cards?: number
  }>(),
  { label: '正在加载页面', cards: 3 },
)
</script>

<template>
  <div class="page-skeleton" role="status" aria-live="polite">
    <span class="visually-hidden">{{ label }}</span>
    <div class="sk-header">
      <span class="sk sk-mark" />
      <span class="sk sk-nav" />
      <span class="sk sk-nav sk-nav-sm" />
    </div>
    <div class="sk-body">
      <span class="sk sk-eyebrow" />
      <span class="sk sk-title" />
      <span class="sk sk-title sk-title-short" />
      <span class="sk sk-lede" />
      <span class="sk sk-lede sk-lede-short" />
      <div class="sk-cards">
        <article v-for="index in cards" :key="index" class="sk-card">
          <span class="sk sk-avatar" />
          <span class="sk sk-line sk-line-strong" />
          <span class="sk sk-line" />
          <span class="sk sk-line sk-line-short" />
          <span class="sk sk-chip" />
        </article>
      </div>
    </div>
  </div>
</template>

<style scoped>
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.page-skeleton {
  min-height: 100vh;
  padding-bottom: 80px;
  background: var(--paper, #fffaf1);
}

.sk-header {
  display: flex;
  gap: 18px;
  align-items: center;
  height: 62px;
  padding: 0 max(24px, calc((100vw - 1180px) / 2));
  border-bottom: 2px solid var(--ink, #363636);
  background: var(--paper-raised, #fffaf1);
}

.sk-body {
  display: grid;
  gap: 12px;
  max-width: 1180px;
  margin: 0 auto;
  padding: 56px 24px 0;
}

.sk {
  position: relative;
  display: block;
  overflow: hidden;
  border-radius: 3px;
  background: var(--paper-deep, #f8e7cf);
}

.sk::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(112deg, transparent 34%, rgb(255 255 255 / 62%) 50%, transparent 66%);
  background-size: 260% 100%;
  animation: sk-sheen 1.9s cubic-bezier(0.45, 0, 0.3, 1) infinite;
}

.sk-mark {
  width: 30px;
  height: 30px;
  border: 1.5px solid var(--line-strong, #cdb28c);
}
.sk-nav {
  width: 64px;
  height: 12px;
}
.sk-nav-sm {
  width: 44px;
}
.sk-eyebrow {
  width: 132px;
  height: 21px;
  margin-bottom: 10px;
  border: 1.5px solid var(--line-strong, #cdb28c);
}
.sk-title {
  width: min(520px, 72%);
  height: 46px;
}
.sk-title-short {
  width: min(360px, 52%);
  margin-bottom: 8px;
}
.sk-lede {
  width: min(620px, 84%);
  height: 13px;
}
.sk-lede-short {
  width: min(430px, 58%);
}

.sk-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 16px;
  margin-top: 34px;
}

.sk-card {
  display: grid;
  gap: 10px;
  padding: 18px;
  border: 2px solid var(--line, #e3cdae);
  border-radius: 4px;
  background: var(--paper-raised, #fffaf1);
}

.sk-avatar {
  width: 38px;
  height: 38px;
  border-radius: 50%;
}
.sk-line {
  height: 11px;
}
.sk-line-strong {
  width: 62%;
  height: 15px;
}
.sk-line-short {
  width: 42%;
}
.sk-chip {
  width: 66px;
  height: 22px;
}

@keyframes sk-sheen {
  0% {
    background-position: 130% 0;
  }
  100% {
    background-position: -130% 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .sk::after {
    animation: none;
    opacity: 0;
  }
}
</style>

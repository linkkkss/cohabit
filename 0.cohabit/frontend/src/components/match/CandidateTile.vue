<script setup lang="ts">
import { computed } from 'vue'
import type { MatchScore } from '@/api/matching'

/** 砌体里的候选人小卡：比详情弹层轻，只保留一眼能判断的信息。 */
const props = defineProps<{
  candidate: MatchScore
  sharedTags?: string[]
}>()

const target = computed(() => props.candidate.target)
const tags = computed(() => target.value.tags.slice(0, 2))
const shared = computed(() => new Set(props.sharedTags ?? []))
const meta = computed(() => {
  const c = target.value
  return [c.gender === 'FEMALE' ? '女' : '男', `${c.grade} 级`, c.major || c.college]
    .filter(Boolean)
    .join(' · ')
})
const headline = computed(() => target.value.headline?.trim() || '还没有自述')
const hasRedLine = computed(() => (props.candidate.risks ?? []).length > 0)
</script>

<template>
  <article class="cand-tile">
    <header class="cand-tile__top">
      <span class="cand-tile__avatar">{{ target.nickname.slice(0, 1) }}</span>
      <div class="cand-tile__who">
        <strong>{{ target.nickname }}</strong>
        <span class="cand-tile__meta">{{ meta }}</span>
      </div>
      <span class="cand-tile__score">{{ candidate.score }}</span>
    </header>

    <p class="cand-tile__headline">{{ headline }}</p>

    <div v-if="tags.length" class="cand-tile__tags">
      <span
        v-for="tag in tags"
        :key="tag"
        class="cand-tile__tag"
        :class="{ 'is-shared': shared.has(tag) }"
      >
        {{ tag }}
      </span>
    </div>

    <footer class="cand-tile__foot">
      <span v-if="hasRedLine" class="cand-tile__risk">有红线冲突</span>
      <span class="cand-tile__hint">点开看详情</span>
    </footer>
  </article>
</template>

<style scoped>
.cand-tile {
  display: flex;
  flex-direction: column;
  gap: 7px;
  height: 100%;
  /* 卡片要小：一屏能多塞几个人 */
  padding: 11px 11px 9px;
  overflow: hidden;
  border: 2px solid var(--ink);
  border-radius: 10px;
  background: var(--paper-raised);
  box-shadow: 3px 3px 0 rgba(54, 54, 54, 0.14);
}

.cand-tile__top {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 7px;
}

.cand-tile__avatar {
  display: grid;
  width: 26px;
  height: 26px;
  place-items: center;
  border: 1.5px solid var(--ink);
  border-radius: 999px;
  background: var(--coral-soft);
  font-size: 12px;
  font-weight: 700;
}

.cand-tile__who {
  display: grid;
  gap: 1px;
  min-width: 0;
}

.cand-tile__who strong {
  overflow: hidden;
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cand-tile__meta {
  display: -webkit-box;
  overflow: hidden;
  color: var(--muted);
  font-size: 10.5px;
  line-height: 1.3;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  word-break: break-word;
}

.cand-tile__score {
  font-family: var(--font-display);
  font-size: 19px;
  line-height: 1;
  color: var(--coral-dark);
}

.cand-tile__headline {
  display: -webkit-box;
  margin: 0;
  overflow: hidden;
  color: var(--ink-soft);
  font-size: 11.5px;
  line-height: 1.45;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.cand-tile__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  overflow: hidden;
  max-height: 22px;
}

.cand-tile__tag {
  padding: 0 6px;
  border: 1.5px solid var(--line-strong);
  border-radius: 3px;
  font-size: 10.5px;
  white-space: nowrap;
}

.cand-tile__tag.is-shared {
  border-color: var(--coral);
  background: var(--coral-soft);
}

.cand-tile__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: auto;
  font-size: 10.5px;
}

.cand-tile__risk {
  color: var(--coral-dark);
  font-weight: 600;
}

.cand-tile__hint {
  margin-left: auto;
  color: var(--muted);
}
</style>

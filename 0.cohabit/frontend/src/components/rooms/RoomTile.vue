<script setup lang="ts">
import { computed } from 'vue'
import { roomSeatsText, roomStatusLabel, type RoomSummary } from '@/api/rooms'

/** 砌体里的寝室小卡：编号、标题、人数、标签，点开看详情。 */
const props = defineProps<{ room: RoomSummary }>()

const tags = computed(() => props.room.tags.slice(0, 3))
const meta = computed(() => {
  const r = props.room
  return [r.college, r.major, `${r.capacity} 人寝`].filter(Boolean).join(' · ')
})
const ownerName = computed(() => props.room.owner?.nickname ?? '房主待定')
</script>

<template>
  <article class="room-tile">
    <header class="room-tile__top">
      <span class="room-tile__code">#{{ room.code }}</span>
      <span class="room-tile__status">{{ roomStatusLabel(room.status) }}</span>
    </header>

    <h3 class="room-tile__title">{{ room.title || '未命名寝室' }}</h3>
    <p class="room-tile__meta">{{ meta }}</p>

    <p class="room-tile__who">
      {{ roomSeatsText(room) }}
      <span class="room-tile__owner">房主 {{ ownerName }}</span>
    </p>

    <div v-if="tags.length" class="room-tile__tags">
      <span v-for="tag in tags" :key="tag" class="room-tile__tag">{{ tag }}</span>
    </div>

    <footer class="room-tile__foot">
      <span class="fine">还差 {{ Math.max(0, room.capacity - room.member_count) }} 位</span>
      <span class="room-tile__hint">点开看详情</span>
    </footer>
  </article>
</template>

<style scoped>
.room-tile {
  display: flex;
  flex-direction: column;
  gap: 6px;
  height: 100%;
  /* 卡片要小：一屏能多塞几间寝室 */
  padding: 11px 11px 9px;
  overflow: hidden;
  border: 2px solid var(--ink);
  border-radius: 10px;
  background: var(--paper-raised);
  box-shadow: 3px 3px 0 rgba(54, 54, 54, 0.14);
}

.room-tile__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.room-tile__code {
  color: var(--muted);
  font-family: var(--font-mono);
  font-size: 10px;
}

.room-tile__status {
  padding: 0 5px;
  border: 1.5px solid var(--line-strong);
  border-radius: 3px;
  font-size: 10px;
  white-space: nowrap;
}

.room-tile__title {
  display: -webkit-box;
  margin: 0;
  overflow: hidden;
  font-size: 14px;
  line-height: 1.35;
  letter-spacing: -0.01em;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.room-tile__meta {
  display: block;
  margin: 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 10.5px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.room-tile__who {
  display: flex;
  gap: 6px;
  margin: 0;
  overflow: hidden;
  color: var(--ink-soft);
  font-size: 10.5px;
  white-space: nowrap;
}

.room-tile__owner {
  overflow: hidden;
  color: var(--muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.room-tile__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  overflow: hidden;
  max-height: 22px;
}

.room-tile__tag {
  padding: 1px 7px;
  border: 1.5px solid var(--line-strong);
  border-radius: 3px;
  font-size: 11px;
  white-space: nowrap;
}

.room-tile__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
}

.room-tile__hint {
  color: var(--coral-dark);
  font-size: 10.5px;
}
</style>

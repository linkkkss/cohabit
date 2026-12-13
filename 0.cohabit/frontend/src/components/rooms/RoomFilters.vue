<script setup lang="ts">
import { computed, ref } from 'vue'
import type { TagOption } from '@/api/profiles'
import type { MajorOption } from '@/api/catalog'
import CatalogCombobox from '@/components/catalog/CatalogCombobox.vue'
import { groupTagOptions } from '@/components/rooms/tagOptions'

/**
 * 广场筛选（docs/04 §4.3、docs/05 §4.4）。
 *
 * 后端接受 `major_code` / `capacity` / `tags` 三个筛选；广场本身已经限定在
 * 「本学院 + 同性别」，所以这里不再提供学院下拉，只把范围写清楚。
 * 专业只列本院系目录选项，默认空字符串 = 全部专业；卡片只显示名称。
 */
export interface RoomFilterValue {
  majorCode: string
  capacity: 2 | 4 | 6 | null
  tags: string[]
}

const props = defineProps<{
  modelValue: RoomFilterValue
  /** 本学院可选的专业目录项；为空时专业筛选暂不可用。 */
  majorOptions: MajorOption[]
  college: string
  tagOptions: TagOption[]
  busy?: boolean
}>()

const emit = defineEmits<{
  (event: 'update:modelValue', value: RoomFilterValue): void
  (event: 'submit'): void
  (event: 'reset'): void
}>()

const CAPACITIES: (2 | 4 | 6)[] = [2, 4, 6]

function patch(partial: Partial<RoomFilterValue>): void {
  emit('update:modelValue', { ...props.modelValue, ...partial })
}

function setCapacity(value: 2 | 4 | 6 | null): void {
  patch({ capacity: value })
}

function setMajorCode(value: string): void {
  patch({ majorCode: value })
}

function toggleTag(name: string): void {
  const tags = props.modelValue.tags.includes(name)
    ? props.modelValue.tags.filter((item) => item !== name)
    : [...props.modelValue.tags, name]
  patch({ tags })
}

const groupedTags = computed(() => groupTagOptions(props.tagOptions))

/** 筛选默认收起，首屏要留位置给漂流墙。 */
const open = ref(false)

const capacityLabel = computed(() =>
  props.modelValue.capacity ? `${props.modelValue.capacity} 人寝` : '不限容量',
)

const majorLabel = computed(
  () =>
    props.majorOptions.find((item) => item.code === props.modelValue.majorCode)?.name ??
    '全部专业',
)

function submit(): void {
  open.value = false
  emit('submit')
}

function doReset(): void {
  open.value = false
  emit('reset')
}

const activeCount = computed(
  () =>
    (props.modelValue.majorCode ? 1 : 0) +
    (props.modelValue.capacity ? 1 : 0) +
    props.modelValue.tags.length,
)
</script>

<template>
  <form class="room-filters" :class="{ 'is-open': open }" @submit.prevent="submit">
    <div class="rf-bar">
      <span class="rf-scope">{{ college || '本学院' }} · 同性别 · 招募中</span>
      <span class="rf-divider" aria-hidden="true"></span>
      <button
        v-if="modelValue.capacity"
        type="button"
        class="rf-chip"
        :aria-label="`移除容量筛选 ${capacityLabel}`"
        @click="patch({ capacity: null }), emit('submit')"
      >
        容量：{{ capacityLabel }}<span aria-hidden="true">×</span>
      </button>
      <button
        v-if="modelValue.majorCode"
        type="button"
        class="rf-chip"
        :aria-label="`移除专业筛选 ${majorLabel}`"
        @click="patch({ majorCode: '' }), emit('submit')"
      >
        专业：{{ majorLabel }}<span aria-hidden="true">×</span>
      </button>
      <button
        v-if="modelValue.tags.length"
        type="button"
        class="rf-chip"
        :aria-label="`移除 ${modelValue.tags.length} 个标签筛选`"
        @click="patch({ tags: [] }), emit('submit')"
      >
        标签 {{ modelValue.tags.length }} 个<span aria-hidden="true">×</span>
      </button>
      <button
        v-if="activeCount"
        type="button"
        class="rf-chip rf-chip--clear"
        @click="doReset"
      >
        清除全部
      </button>
      <p v-if="!activeCount" class="rf-current">
        {{ capacityLabel }} · {{ majorLabel }}
      </p>
      <button
        type="button"
        class="btn btn-small btn-ghost rf-toggle"
        aria-controls="room-filter-body"
        :aria-expanded="open"
        @click="open = !open"
      >
        筛选<span v-if="activeCount" class="rf-badge">{{ activeCount }}</span>
      </button>
    </div>

    <div v-show="open" id="room-filter-body" class="rf-body">
    <div class="filter-group">
      <span class="eyebrow">容量</span>
      <div class="chip-row">
        <button
          type="button"
          class="chip"
          :class="{ 'chip-coral': modelValue.capacity === null }"
          :aria-pressed="modelValue.capacity === null"
          @click="setCapacity(null)"
        >
          不限
        </button>
        <button
          v-for="capacity in CAPACITIES"
          :key="capacity"
          type="button"
          class="chip"
          :class="{ 'chip-coral': modelValue.capacity === capacity }"
          :aria-pressed="modelValue.capacity === capacity"
          @click="setCapacity(capacity)"
        >
          {{ capacity }} 人寝
        </button>
      </div>
    </div>

    <div class="filter-group">
      <label class="eyebrow" for="room-major-filter">专业</label>
      <CatalogCombobox
        input-id="room-major-filter"
        aria-label="按专业筛选寝室"
        :model-value="modelValue.majorCode"
        :options="majorOptions"
        :disabled="!majorOptions.length"
        placeholder="全部专业（代码 / 名称）"
        empty-text="没有匹配的专业"
        @update:model-value="setMajorCode"
      />
      <p v-if="!majorOptions.length" class="fine">
        目录暂不可用，显示全部专业。
      </p>
    </div>

    <div v-if="tagOptions.length" class="filter-group">
      <span class="eyebrow">标签（可多选，需同时命中）</span>
      <details class="tag-panel">
        <summary class="chip">
          选择标签<span v-if="modelValue.tags.length"> · 已选 {{ modelValue.tags.length }}</span>
        </summary>
        <div class="tag-groups">
          <div v-for="group in groupedTags" :key="group.group" class="tag-group">
            <p class="eyebrow">{{ group.group }}</p>
            <div class="chip-row">
              <button
                v-for="name in group.names"
                :key="name"
                type="button"
                class="chip"
                :class="{ 'chip-coral': modelValue.tags.includes(name) }"
                :aria-pressed="modelValue.tags.includes(name)"
                @click="toggleTag(name)"
              >
                {{ name }}
              </button>
            </div>
          </div>
        </div>
      </details>
    </div>

    <div class="filter-actions">
      <button type="submit" class="btn btn-dark btn-small" :disabled="busy">
        {{ busy ? '筛选中…' : '应用筛选' }}
      </button>
      <button
        type="button"
        class="btn btn-ghost btn-small"
        :disabled="busy || activeCount === 0"
        @click="doReset"
      >
        清除筛选
      </button>
    </div>
    </div>
  </form>
</template>

<style scoped>
.room-filters {
  display: grid;
  gap: 12px;
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 14px 18px;
  background: var(--paper);
}

/* 收起时只有这一条：范围 + 当前条件 + 展开按钮 */
.rf-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.rf-scope {
  font-size: 12px;
  color: var(--muted);
}

.rf-divider {
  width: 1.5px;
  height: 14px;
  background: var(--line-strong);
}

.rf-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 40px;
  padding: 0 12px;
  border: 1.5px solid var(--ink);
  border-radius: 4px;
  background: var(--paper-raised);
  color: var(--ink);
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}

.rf-chip:hover {
  background: var(--coral-soft);
}

.rf-chip--clear {
  border-style: dashed;
  color: var(--ink-soft);
}

.rf-current {
  margin: 0 auto 0 0;
  font-size: 12.5px;
  color: var(--muted);
}

.rf-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.rf-badge {
  display: inline-grid;
  place-items: center;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  border-radius: 999px;
  background: var(--coral-dark);
  color: var(--paper-raised);
  font-size: 11px;
  line-height: 1;
}

.rf-body {
  display: grid;
  gap: 14px;
  padding-top: 12px;
  border-top: 1.5px dashed var(--line);
}

.filter-group {
  display: grid;
  gap: 8px;
}

.filter-group .eyebrow {
  margin: 0;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip-row .chip {
  cursor: pointer;
}

.tag-panel {
  display: grid;
  gap: 10px;
}

.tag-panel summary {
  list-style: none;
  width: fit-content;
  cursor: pointer;
}

.tag-panel summary::-webkit-details-marker {
  display: none;
}

.tag-groups {
  display: grid;
  gap: 12px;
  margin-top: 10px;
  border-top: 1px solid var(--line);
  padding-top: 12px;
}

.tag-group {
  display: grid;
  gap: 6px;
}

.tag-group .eyebrow {
  margin: 0;
  color: var(--muted);
}

.filter-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

@media (max-width: 640px) {
  .room-filters {
    padding: 18px;
  }

  .filter-actions .btn {
    flex: 1 1 140px;
    min-height: 44px;
  }
}
</style>

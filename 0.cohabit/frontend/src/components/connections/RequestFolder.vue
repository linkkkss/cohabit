<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import type { ConnectionSummary } from '@/api/connections'
import Folder from '@/components/fx/Folder.vue'
import ConnectionActions from './ConnectionActions.vue'
import SecurityActions from '@/components/security/SecurityActions.vue'
import {
  connectionCounterpart,
  connectionPath,
  connectionStatusLabel,
  connectionTypeLabel,
  isTerminalStatus,
} from './connectionFormat'

/**
 * 把「收到的请求」装进一个文件夹：合着的时候只有一只文件夹，
 * 点开以后，每一条请求变成一张纸散在桌上 —— 一个人一张，
 * 可以拖走、可以点开放大，放大后下面是这条请求的动作。
 */
const props = withDefaults(
  defineProps<{
    connections: ConnectionSummary[]
    busy?: boolean
    lockedReason?: string
    acceptDisabledReason?: string
    direction?: 'received' | 'sent'
  }>(),
  { busy: false, lockedReason: '', acceptDisabledReason: '', direction: 'received' },
)

const emit = defineEmits<{
  (event: 'accept', connection: ConnectionSummary): void
  (event: 'decline', connection: ConnectionSummary): void
  (event: 'confirm', connection: ConnectionSummary): void
  (event: 'cancel', connection: ConnectionSummary): void
  (event: 'pre-approve', connection: ConnectionSummary): void
}>()

type FolderItem = { title: string; description?: string }

const open = ref(false)
const focus = ref(-1)

const count = computed(() => props.connections.length)
const label = computed(() => (props.direction === 'sent' ? `发出的请求 ${count.value}` : `收到的请求 ${count.value}`))

const papers = computed<FolderItem[]>(() =>
  props.connections.map((connection) => {
    const who = connectionCounterpart(connection)?.nickname || '对方'
    const room = connection.room?.title || '寝室'
    const status = connectionStatusLabel(connection.status)
    return {
      title: `${who} · ${room}`,
      description: `${connectionTypeLabel(connection.type)} · ${status}`,
    }
  }),
)

const active = computed(() => (focus.value >= 0 ? props.connections[focus.value] : null))
const activeName = computed(() => (active.value ? connectionCounterpart(active.value)?.nickname ?? '对方' : ''))
const activeMeta = computed(() => {
  const item = active.value
  if (!item) return ''
  const counterpart = connectionCounterpart(item)
  return [counterpart?.college, counterpart?.major].filter(Boolean).join(' · ')
})

// 只有一条请求时没必要让用户点两下：直接摊开并选中那一张
watch(
  () => props.connections.length,
  (next) => {
    if (next === 1) {
      open.value = true
      focus.value = 0
    }
  },
  { immediate: true },
)

watch(
  () => props.connections.length,
  (next) => {
    if (!next) {
      open.value = false
      focus.value = -1
    } else if (focus.value >= next) {
      focus.value = -1
    }
  },
)

function onPaperClick(index: number): void {
  focus.value = focus.value === index ? -1 : index
}

function closeFolder(): void {
  open.value = false
  focus.value = -1
}
</script>

<template>
  <article class="request-board">
    <header class="request-board__head">
      <span class="request-board__title">{{ label }}</span>
      <span class="request-board__hint">{{ open ? '拖开纸张看每个人，点一张放大' : '点一下翻开' }}</span>
    </header>

    <Folder
      :items="papers"
      :label="label"
      color="#ff8a00"
      paper-color="#fffaf1"
      mode="flap"
      layout="spread"
      variant="glass"
      :size="1.16"
      :open="open"
      :focus="focus"
      :draggable="true"
      :peek="false"
      tab-position="right"
      class="request-board__folder"
      @update:open="open = $event"
      @item-click="(_item, index) => onPaperClick(index)"
    />

    <div v-if="active" class="request-board__panel">
      <p class="request-board__who">
        <span class="request-board__name">{{ activeName }}</span>
        <span class="request-board__badge">
          {{ connectionTypeLabel(active.type) }} · {{ connectionStatusLabel(active.status) }}
        </span>
      </p>
      <p v-if="activeMeta" class="request-board__meta">{{ activeMeta }}</p>
      <p v-if="active.message" class="request-board__message">{{ active.message }}</p>

      <div class="request-board__foot">
        <ConnectionActions
          :actions="active.actions"
          :status="active.status"
          :busy="busy"
          :locked-reason="lockedReason"
          :accept-disabled-reason="acceptDisabledReason"
          size="sm"
          @accept="emit('accept', active)"
          @decline="emit('decline', active)"
          @confirm="emit('confirm', active)"
          @cancel="emit('cancel', active)"
          @pre-approve="emit('pre-approve', active)"
        />
        <RouterLink class="btn btn-small btn-ghost" :to="connectionPath(active.id)">查看详情</RouterLink>
        <SecurityActions
          v-if="!isTerminalStatus(active.status)"
          target-type="CONNECTION"
          :target-id="active.id"
          :target-name="activeName"
          :block-uid="connectionCounterpart(active)?.uid ?? ''"
        />
      </div>
    </div>

    <p v-else-if="open" class="request-board__empty">点一张纸，看看这个人想说什么。</p>

    <button v-if="open" type="button" class="request-board__close" @click="closeFolder">把文件夹合上</button>
  </article>
</template>

<style scoped>
.request-board {
  position: relative;
  width: min(100%, 760px);
  margin-inline: auto;
  transition: min-height 320ms ease;
  display: grid;
  gap: 12px;
  justify-items: center;
  padding: 22px 18px 18px;
  border: 2px solid var(--ink);
  border-radius: 16px;
  background: var(--paper-raised);
  box-shadow: 5px 5px 0 rgba(54, 54, 54, 0.16);
}

.request-board__head {
  position: relative;
  z-index: 3;
  display: flex;
  width: 100%;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.request-board__title {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.request-board__hint {
  color: var(--muted);
  font-size: 12px;
}

.request-board__folder {
  justify-self: center;
  display: grid;
  justify-items: center;
  margin-top: 46px;
  margin: 6px 0 4px;
}

.request-board__panel {
  display: grid;
  width: 100%;
  gap: 8px;
  padding-top: 12px;
  border-top: 2px dashed var(--line);
}

.request-board__who {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin: 0;
}

.request-board__name {
  font-size: 15px;
  font-weight: 700;
}

.request-board__badge {
  padding: 2px 8px;
  border: 1.5px solid currentColor;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  opacity: 0.86;
}

.request-board__meta {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
}

.request-board__message {
  margin: 0;
  color: var(--ink-soft);
  font-size: 13px;
  line-height: 1.55;
}

.request-board__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
}

.request-board__empty {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
}

.request-board__close {
  padding: 0;
  border: 0;
  background: none;
  color: var(--coral-dark);
  font-size: 12px;
  text-decoration: underline;
  cursor: pointer;
}
</style>

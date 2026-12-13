<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { createConnection, connectionErrorMessage } from '@/api/connections'
import { roomSeatsText, type RoomSummary } from '@/api/rooms'

/**
 * 申请加入某间寝室（`POST /api/connections/`，type=APPLY）。
 * 后端要求带 room_id，并且 target 必须是该寝室的房主——所以这里取 room.owner.uid。
 */
const props = withDefaults(
  defineProps<{
    open: boolean
    room: RoomSummary | null
  }>(),
  { room: null },
)

const emit = defineEmits<{
  (event: 'close'): void
  (event: 'sent'): void
}>()

const MESSAGE_LIMIT = 200
const panel = ref<HTMLElement | null>(null)
const message = ref('')
const submitting = ref(false)
const error = ref('')
let lastFocused: HTMLElement | null = null

const seats = computed(() => (props.room ? roomSeatsText(props.room) : ''))
const canSubmit = computed(() => Boolean(props.room?.id && props.room.owner?.uid) && !submitting.value)

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && !submitting.value) {
    event.stopPropagation()
    emit('close')
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      lastFocused = document.activeElement as HTMLElement | null
      message.value = ''
      error.value = ''
      submitting.value = false
      document.addEventListener('keydown', onKeydown, true)
      requestAnimationFrame(() => panel.value?.focus())
    } else {
      document.removeEventListener('keydown', onKeydown, true)
      lastFocused?.focus()
      lastFocused = null
    }
  },
)

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKeydown, true)
})

async function submit(): Promise<void> {
  const room = props.room
  if (!room || submitting.value) {
    return
  }
  if (!room.id || !room.owner?.uid) {
    error.value = '这间寝室的编号还没同步，暂时无法申请，请刷新页面。'
    return
  }
  submitting.value = true
  error.value = ''
  try {
    await createConnection({
      type: 'APPLY',
      target_uid: room.owner.uid,
      room_id: room.id,
      message: message.value.trim() || undefined,
    })
    emit('sent')
    emit('close')
  } catch (err) {
    error.value = connectionErrorMessage(err, '申请没有发出去，请稍后重试。')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open && room" class="apply-room" @click.self="!submitting && emit('close')">
      <div
        ref="panel"
        class="dialog-panel apply-room__panel"
        role="dialog"
        aria-modal="true"
        :aria-label="`申请加入 ${room.title || '这间寝室'}`"
        tabindex="-1"
      >
        <h2 class="apply-room__title">申请加入</h2>
        <p class="fine apply-room__meta">
          {{ room.title || '未命名寝室' }} · {{ room.college }} · {{ seats }}
        </p>

        <label class="apply-room__field">
          <span class="fine">留言（可选，200 字以内）</span>
          <textarea
            v-model="message"
            rows="3"
            :maxlength="MESSAGE_LIMIT"
            placeholder="说一句为什么想住进来，比如作息、整洁习惯。别写联系方式。"
          />
        </label>

        <p v-if="error" class="field-error">{{ error }}</p>
        <p class="fine apply-room__hint">
          申请会发给房主；对方同意后进入联系方式阶段，双方各确认一次才建寝。
        </p>

        <div class="apply-room__actions">
          <button type="button" class="btn btn-ghost" :disabled="submitting" @click="emit('close')">
            取消
          </button>
          <button type="button" class="btn btn-primary" :disabled="!canSubmit" @click="submit">
            {{ submitting ? '发送中…' : '发送申请' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.apply-room {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: grid;
  place-items: center;
  padding: 20px;
  background: color-mix(in srgb, var(--ink) 32%, transparent);
}

.apply-room__panel {
  display: grid;
  gap: 12px;
  width: min(520px, 100%);
  padding: 22px;
}

.apply-room__title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 26px;
  letter-spacing: -0.02em;
}

.apply-room__meta {
  margin: 0;
}

.apply-room__field {
  display: grid;
  gap: 6px;
}

.apply-room__field textarea {
  width: 100%;
  padding: 10px 12px;
  resize: vertical;
}

.apply-room__hint {
  margin: 0;
}

.apply-room__actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 4px;
}
</style>

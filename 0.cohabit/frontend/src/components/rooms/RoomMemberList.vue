<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import SecurityActions from '@/components/security/SecurityActions.vue'
import MemberLanyard from '@/components/rooms/MemberLanyard.vue'
import MemberProfileDialog from '@/components/rooms/MemberProfileDialog.vue'
import { formatDate } from '@/components/rooms/roomFormat'
import type { RoomMember } from '@/api/rooms'

/**
 * 成员列表（docs/05 §4.4 `.member-row`）：头像 / 昵称 / 角色 / 加入时间。
 * 房主可以移除成员；房主本人不可被移除，也不能移除自己。
 * 除自己外的成员都带举报/拉黑入口：拉黑只关闭进行中的请求，不会解散已成立的寝室。
 */
const props = withDefaults(
  defineProps<{
    members: RoomMember[]
    currentUid: string
    canRemove?: boolean
    busyUid?: string
  }>(),
  { canRemove: false, busyUid: '' },
)

const emit = defineEmits<{
  (event: 'remove', payload: { uid: string; nickname: string }): void
  (event: 'reported'): void
  (event: 'blocked', uid: string): void
}>()

const activeUid = ref(props.members[0]?.uid ?? '')
const profileUid = ref('')
const activeMember = computed<RoomMember | null>(
  () => props.members.find((m) => m.uid === activeUid.value) ?? props.members[0] ?? null,
)

watch(
  () => props.members.map((m) => m.uid).join(','),
  () => {
    if (!props.members.some((m) => m.uid === activeUid.value)) {
      activeUid.value = props.members[0]?.uid ?? ''
    }
  },
)

function removable(member: RoomMember): boolean {
  return (
    props.canRemove &&
    member.role !== 'OWNER' &&
    member.uid !== props.currentUid &&
    member.status === 'ACTIVE'
  )
}

function uidNumber(uid: string): number {
  const value = Number(uid)
  return Number.isInteger(value) && value > 0 ? value : 0
}
</script>

<template>
  <div v-if="members.length" class="member-board">
    <MemberLanyard
      v-model:active-uid="activeUid"
      :members="members"
      :current-uid="currentUid"
    />

    <div v-if="activeMember" class="member-board__meta">
      <p class="member-board__who fine">
        当前：{{ activeMember.nickname }}（{{
          activeMember.role === 'OWNER' ? '房主' : '成员'
        }}，加入于 {{ formatDate(activeMember.created_at) }}）
      </p>
      <div class="member-board__actions">
        <button
          type="button"
          class="btn btn-ghost btn-small"
          :aria-label="`查看 ${activeMember.nickname} 的资料`"
          @click="profileUid = activeMember.uid"
        >
          查看资料
        </button>
        <button
          v-if="removable(activeMember)"
          type="button"
          class="btn btn-ghost btn-small member-remove"
          :disabled="busyUid === activeMember.uid"
          :aria-label="`移除成员 ${activeMember.nickname}`"
          @click="emit('remove', { uid: activeMember.uid, nickname: activeMember.nickname })"
        >
          {{ busyUid === activeMember.uid ? '移除中…' : '移除成员' }}
        </button>
        <SecurityActions
          v-if="activeMember.uid !== currentUid"
          target-type="USER"
          :target-id="uidNumber(activeMember.uid)"
          :target-name="activeMember.nickname"
          :block-uid="activeMember.uid"
          @reported="emit('reported')"
          @blocked="emit('blocked', $event)"
        />
      </div>
    </div>

    <MemberProfileDialog
      :open="Boolean(profileUid)"
      :uid="profileUid"
      :fallback-name="members.find((m) => m.uid === profileUid)?.nickname ?? ''"
      @close="profileUid = ''"
    />
  </div>
  <p v-else class="fine">这间寝室还没有成员。</p>
</template>

<style scoped>
.member-board {
  display: grid;
  gap: 14px;
}

.member-board__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
}

.member-board__who {
  display: grid;
  gap: 2px;
}

.member-board__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.member-list {
  display: grid;
  gap: 0;
  margin: 0;
  padding: 0;
  list-style: none;
}

.member-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  border-top: 1px solid var(--line);
  padding: 14px 0;
}

.member-row:first-child {
  border-top: 0;
  padding-top: 0;
}

.member-main {
  display: grid;
  gap: 2px;
  min-width: 0;
  flex: 1 1 auto;
}

.member-name {
  margin: 0;
  overflow: hidden;
  font-size: 15px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.member-meta {
  margin: 0;
  color: var(--muted);
}

.member-remove {
  flex: 0 0 auto;
}

.member-security {
  flex: 1 0 100%;
  padding-left: 44px;
}

@media (max-width: 640px) {
  .member-remove {
    min-height: 44px;
  }

  .member-security {
    padding-left: 0;
  }
}
</style>

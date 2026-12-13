<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { apiErrorBody, apiErrorCode, apiErrorStatus } from '@/api/client'
import {
  acceptConnection,
  cancelConnection,
  connectionErrorMessage,
  declineConnection,
  fetchConnections,
  preApproveConnection,
  type ConnectionStatus,
  type ConnectionSummary,
} from '@/api/connections'
import NoticeBar from '@/components/common/NoticeBar.vue'
import StateBlock from '@/components/common/StateBlock.vue'
import ConfirmDialog from '@/components/rooms/ConfirmDialog.vue'
import RequestFolder from '@/components/connections/RequestFolder.vue'
import ConnectionDetailPanel from '@/components/connections/ConnectionDetailPanel.vue'
import { connectionPath } from '@/components/connections/connectionFormat'
import { roomDetailPath } from '@/components/rooms/roomFormat'
import { useAuthStore } from '@/stores/auth'

/**
 * 请求列表（docs/04 §4.4；docs/05 §7.2）：收到的 / 发出的两个 tab，
 * 状态筛选只作为查询条件，动作完全按每张卡的 `actions` 渲染。
 * `/connections/:id` 复用本组件，直接渲染详情。
 */
type Role = 'inbox' | 'sent'
type StatusFilter = 'all' | 'PENDING' | 'awaiting' | 'CONFIRMED' | 'closed'
type ViewState = 'loading' | 'ready' | 'error'
type DialogKind = 'decline' | 'cancel' | 'pre-approve'

const role = ref<Role>('inbox')
const status = ref<StatusFilter>('all')
const state = ref<ViewState>('loading')
const items = ref<ConnectionSummary[]>([])
const total = ref(0)
const page = ref(1)
const error = ref('')
const notice = ref('')
const actionError = ref('')
const loadingMore = ref(false)
const busyId = ref<number | null>(null)
const dialogTarget = ref<ConnectionSummary | null>(null)
const dialogKind = ref<DialogKind | ''>('')

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

/** 409 冲突后的顶部提示：带上当前寝室号，并提供「查看寝室」入口。 */
const roomNotice = ref('')
const roomNoticeCode = ref('')

/**
 * F6：25 秒静默轮询，与详情面板保持一致。
 * 他端确认成寝后，本端列表里的其余请求会自动变成「已加入其他寝室」。
 */
const POLL_INTERVAL = 25_000
let pollTimer: number | null = null

/** F4：已在寝室的用户不能再接受新的邀请（服务端仍会返回 can_accept）。 */
const acceptDisabledReason = computed(() =>
  auth.hasRoom ? '你已在寝室中，不能再接受新的邀请。' : '',
)

// 深链 /connections?role=sent 直接打开发出的请求（列表 tab 与路由同步）。
if (route.query.role === 'sent') {
  role.value = 'sent'
}

const STATUS_FILTERS: Array<{ value: StatusFilter; label: string }> = [
  { value: 'all', label: '全部' },
  { value: 'PENDING', label: '待处理' },
  { value: 'awaiting', label: '待确认' },
  { value: 'CONFIRMED', label: '已成立' },
  { value: 'closed', label: '已结束' },
]

const detailId = computed<number | null>(() => {
  const raw = route.params.id
  if (typeof raw !== 'string' || !raw) {
    return null
  }
  const parsed = Number(raw)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null
})

const invalidDetail = computed(() => route.params.id !== undefined && detailId.value === null)
const statusQuery = computed<ConnectionStatus[]>(() => {
  if (status.value === 'all') {
    return []
  }
  if (status.value === 'awaiting') {
    return ['CONTACT_SHARED', 'CONFIRMING']
  }
  if (status.value === 'closed') {
    return ['DECLINED', 'CANCELLED', 'EXPIRED']
  }
  return [status.value]
})
const hasMore = computed(() => items.value.length < total.value)
const emptyTitle = computed(() => {
  if (status.value !== 'all') {
    return '这个筛选下没有请求。'
  }
  return role.value === 'inbox'
    ? '还没有请求。去匹配页看看，或者等别人来邀请你。'
    : '还没有发出的请求。去匹配页看看，主动邀请一个合适的室友。'
})

async function load(reset: boolean, silent = false): Promise<void> {
  if (reset && !silent) {
    state.value = 'loading'
    error.value = ''
    notice.value = ''
  }
  const nextPage = reset ? 1 : page.value + 1
  loadingMore.value = !reset && !silent
  try {
    const data = await fetchConnections({
      role: role.value,
      statuses: statusQuery.value,
      page: nextPage,
      pageSize: 20,
    })
    items.value = reset ? data.results : [...items.value, ...data.results]
    page.value = nextPage
    total.value = data.count
    state.value = 'ready'
  } catch (caught) {
    if (reset) {
      // 静默轮询失败时保留当前列表，避免打断正在浏览的内容。
      if (silent) {
        return
      }
      error.value = connectionErrorMessage(caught)
      state.value = 'error'
    } else {
      notice.value = connectionErrorMessage(caught, '加载更多失败，请稍后重试。')
    }
  } finally {
    loadingMore.value = false
    syncPolling()
  }
}

function stopPolling(): void {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

/** 只有在列表可见、没有弹窗/操作进行时才静默刷新。 */
function syncPolling(): void {
  stopPolling()
  if (detailId.value !== null) {
    return
  }
  pollTimer = window.setInterval(() => {
    if (document.hidden || busyId.value !== null || dialogTarget.value !== null) {
      return
    }
    void load(true, true)
  }, POLL_INTERVAL)
}

/**
 * F7：ALREADY_IN_ROOM / TARGET_IN_ROOM 说明本端（或对方）已经成寝。
 * 先同步 `auth.fetchMe()` 让 hasRoom 生效，再刷新列表让按钮自动失效。
 */
async function handleRoomConflict(caught: unknown): Promise<void> {
  const body = apiErrorBody(caught)
  const rawCode =
    body && typeof body === 'object' && 'current_room_code' in body
      ? (body as Record<string, unknown>).current_room_code
      : ''
  const responseCode = typeof rawCode === 'string' ? rawCode : ''
  actionError.value = ''
  try {
    await auth.fetchMe()
  } catch {
    // 已入寝但 /me 暂时失败时，仍继续刷新列表。
  }
  await load(true)
  const roomCode = responseCode || auth.room?.code || ''
  roomNoticeCode.value = roomCode
  roomNotice.value = roomCode
    ? `你已在 #${roomCode} 寝室中，其余在途请求已自动关闭。`
    : '你已经在寝室中了，其余在途请求已自动关闭。'
}

function setRole(next: Role): void {
  if (role.value === next) {
    return
  }
  role.value = next
  void load(true)
}

function setStatus(next: StatusFilter): void {
  if (status.value === next) {
    return
  }
  status.value = next
  void load(true)
}

async function accept(connection: ConnectionSummary): Promise<void> {
  if (busyId.value !== null) {
    return
  }
  busyId.value = connection.id
  actionError.value = ''
  notice.value = ''
  try {
    await acceptConnection(connection.id)
    notice.value = '已同意，联系方式只对你们两个人可见。'
    await router.push(connectionPath(connection.id))
  } catch (caught) {
    const code = apiErrorCode(caught)
    if (code === 'ALREADY_IN_ROOM' || code === 'TARGET_IN_ROOM') {
      await handleRoomConflict(caught)
      return
    }
    actionError.value = connectionErrorMessage(caught)
    const statusCode = apiErrorStatus(caught)
    if (statusCode === 404 || statusCode === 409) {
      void load(true)
    }
  } finally {
    busyId.value = null
  }
}

function openDialog(connection: ConnectionSummary, kind: DialogKind): void {
  if (busyId.value !== null) {
    return
  }
  actionError.value = ''
  dialogTarget.value = connection
  dialogKind.value = kind
}

function closeDialog(): void {
  if (busyId.value === null) {
    dialogTarget.value = null
    dialogKind.value = ''
  }
}

async function runDialog(): Promise<void> {
  const target = dialogTarget.value
  const kind = dialogKind.value
  if (!target || !kind || busyId.value !== null) {
    return
  }
  dialogTarget.value = null
  dialogKind.value = ''
  busyId.value = target.id
  actionError.value = ''
  notice.value = ''
  try {
    if (kind === 'decline') {
      await declineConnection(target.id)
      notice.value = '已拒绝这个请求。'
    } else if (kind === 'pre-approve') {
      await preApproveConnection(target.id)
      notice.value = '已先同意。对方上线后点一次“同意”，组寝就会直接成立。'
    } else {
      await cancelConnection(target.id)
      notice.value = '请求已关闭，联系方式已立即隐藏。'
    }
    await load(true)
  } catch (caught) {
    actionError.value = connectionErrorMessage(caught)
    const statusCode = apiErrorStatus(caught)
    if (statusCode === 404 || statusCode === 409) {
      void load(true)
    }
  } finally {
    busyId.value = null
  }
}

const dialogTitle = computed(() => {
  if (!dialogTarget.value) {
    return ''
  }
  if (dialogKind.value === 'decline') {
    return '拒绝这个请求？'
  }
  if (dialogKind.value === 'pre-approve') {
    return '先记下你的同意？'
  }
  return dialogTarget.value.status === 'PENDING' ? '撤回这个请求？' : '结束这段了解？'
})
const dialogDescription = computed(() => {
  if (dialogKind.value === 'decline') {
    return '拒绝后请求会关闭，对方会收到通知。你们之后仍可以重新发起。'
  }
  if (dialogKind.value === 'pre-approve') {
    return '先把“同意”记下来：对方上线后点一次“同意”，组寝就直接成立，不必同时在线。在此之前你仍可以撤回。'
  }
  if (dialogTarget.value?.status === 'PENDING') {
    return '撤回后对方会收到一条系统通知，你们之后仍然可以重新发起。'
  }
  return '关闭后联系方式会立即隐藏，对方会收到一条系统通知。'
})
const dialogConfirmLabel = computed(() => {
  if (dialogKind.value === 'decline') {
    return '拒绝请求'
  }
  if (dialogKind.value === 'pre-approve') {
    return '好，我先同意'
  }
  return dialogTarget.value?.status === 'PENDING' ? '撤回请求' : '结束了解'
})

function onVisibilityChange(): void {
  if (document.hidden) {
    stopPolling()
    return
  }
  if (!detailId.value) {
    void load(true, true)
  }
  syncPolling()
}

watch(
  () => route.params.id,
  (value) => {
    if (value === undefined) {
      void load(true)
    } else {
      stopPolling()
    }
  },
)

onMounted(() => {
  document.addEventListener('visibilitychange', onVisibilityChange)
  if (!detailId.value && !invalidDetail.value) {
    void load(true)
  }
  syncPolling()
})

onBeforeUnmount(() => {
  stopPolling()
  document.removeEventListener('visibilitychange', onVisibilityChange)
})
</script>

<template>
  <ConnectionDetailPanel v-if="detailId !== null" :connection-id="detailId" />

  <div v-else-if="invalidDetail" class="container connection-invalid">
    <div class="empty">
      <strong>这个页面不存在，或者你没有权限查看。</strong>
      <p class="fine">请求链接可能不完整，也可能已经被撤回。</p>
      <RouterLink class="btn btn-small btn-ghost" to="/connections">返回请求列表</RouterLink>
    </div>
  </div>

  <div v-else class="container connections-page">
    <header class="page-head connections-head">
      <div>
        <p class="eyebrow">Connections</p>
        <h1>请求</h1>
        <p class="lede">收到和发出的组寝请求都在这里。双方的回应都会留在这里。</p>
      </div>
      <RouterLink class="btn btn-small btn-ghost" to="/match">去匹配页看看</RouterLink>
    </header>

    <section class="start-request" aria-label="发起组寝请求">
      <RouterLink class="start-request__card" to="/match">
        <span class="start-request__kicker">邀请同学</span>
        <strong class="start-request__title">挑一个合适的人，邀请他组寝</strong>
        <span class="fine">在匹配页看六维、红线与画像，再发邀请。</span>
      </RouterLink>
      <RouterLink class="start-request__card" to="/plaza">
        <span class="start-request__kicker">申请加入</span>
        <strong class="start-request__title">找一间有空位的寝室，申请住进去</strong>
        <span class="fine">在广场点开寝室，直接申请加入，由房主处理。</span>
      </RouterLink>
    </section>

    <NoticeBar v-if="actionError" tone="error" title="这次操作没有完成">
      <p>{{ actionError }}</p>
    </NoticeBar>
    <NoticeBar v-if="notice" tone="info">
      <p>{{ notice }}</p>
    </NoticeBar>
    <NoticeBar v-if="roomNotice" tone="warn" title="你已加入寝室">
      <p>{{ roomNotice }}</p>
      <RouterLink
        v-if="roomNoticeCode"
        class="btn btn-small btn-ghost notice-room-link"
        :to="roomDetailPath(roomNoticeCode)"
      >
        查看寝室 #{{ roomNoticeCode }}
      </RouterLink>
    </NoticeBar>
    <NoticeBar v-else-if="auth.hasRoom" tone="info" title="只读">
      <p>你已在寝室中，不能再接受新的邀请。进行中的请求可以继续查看。</p>
      <RouterLink
        v-if="auth.room?.code"
        class="btn btn-small btn-ghost notice-room-link"
        :to="roomDetailPath(auth.room.code)"
      >
        查看我的寝室 #{{ auth.room.code }}
      </RouterLink>
    </NoticeBar>

    <div class="toolbar connections-toolbar">
      <div class="tabs" role="tablist" aria-label="请求方向">
        <button
          type="button"
          class="tab"
          :class="{ active: role === 'inbox' }"
          role="tab"
          :aria-selected="role === 'inbox'"
          @click="setRole('inbox')"
        >
          收到的
        </button>
        <button
          type="button"
          class="tab"
          :class="{ active: role === 'sent' }"
          role="tab"
          :aria-selected="role === 'sent'"
          @click="setRole('sent')"
        >
          发出的
        </button>
      </div>
      <p class="connection-count fine">{{ total }} 个请求</p>
    </div>

    <div class="status-filters" role="group" aria-label="按状态筛选">
      <button
        v-for="item in STATUS_FILTERS"
        :key="item.value"
        type="button"
        class="chip status-filter"
        :class="{ active: status === item.value }"
        :aria-pressed="status === item.value"
        @click="setStatus(item.value)"
      >
        {{ item.label }}
      </button>
    </div>

    <StateBlock
      v-if="state === 'loading'"
      status="loading"
      :rows="3"
      title="正在加载请求"
    />

    <StateBlock
      v-else-if="state === 'error'"
      status="error"
      :message="error"
      @retry="load(true)"
    />

    <div v-else-if="!items.length" class="empty connections-empty">
      <strong>{{ emptyTitle }}</strong>
      <p v-if="status === 'all'" class="fine">
        联系方式只在双方同意后可见。
      </p>
      <button
        v-if="status !== 'all'"
        type="button"
        class="btn btn-small btn-ghost"
        @click="setStatus('all')"
      >
        查看全部请求
      </button>
      <RouterLink v-else class="btn btn-small btn-ghost" to="/match">去匹配页看看</RouterLink>
    </div>

    <div v-else class="connection-list">
      <RequestFolder
        :connections="items"
        :busy="Boolean(busyId)"
        :accept-disabled-reason="acceptDisabledReason"
        :direction="role === 'sent' ? 'sent' : 'received'"
        @accept="accept"
        @decline="(connection) => openDialog(connection, 'decline')"
        @confirm="(connection) => router.push(connectionPath(connection.id))"
        @cancel="(connection) => openDialog(connection, 'cancel')"
        @pre-approve="(connection) => openDialog(connection, 'pre-approve')"
      />
      <button
        v-if="hasMore"
        type="button"
        class="btn btn-small btn-ghost load-more"
        :disabled="loadingMore"
        @click="load(false)"
      >
        {{ loadingMore ? '正在加载…' : `加载更多（${items.length} / ${total}）` }}
      </button>
    </div>
  </div>

  <ConfirmDialog
    :open="dialogTarget !== null"
    :title="dialogTitle"
    :description="dialogDescription"
    :confirm-label="dialogConfirmLabel"
    tone="danger"
    :busy="busyId !== null"
    @confirm="runDialog"
    @cancel="closeDialog"
  />
</template>

<style scoped>
.connections-page {
  display: grid;
  gap: 16px;
  padding-top: 36px;
  padding-bottom: 56px;
}

.start-request {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr));
  gap: 12px;
  margin-bottom: 18px;
}

.start-request__card {
  display: grid;
  gap: 4px;
  padding: 14px 16px;
  border: var(--bd);
  border-radius: 4px;
  background: var(--paper-raised);
  color: var(--ink);
  text-decoration: none;
  box-shadow: 4px 4px 0 color-mix(in srgb, var(--ink) 8%, transparent);
  transition:
    transform 140ms ease,
    box-shadow 140ms ease;
}

.start-request__card:hover {
  transform: translate(-1px, -1px);
  box-shadow: 6px 6px 0 color-mix(in srgb, var(--ink) 12%, transparent);
}

.start-request__kicker {
  color: var(--muted);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.start-request__title {
  font-size: 15px;
}

.connections-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
}

.notice-room-link {
  justify-self: start;
  margin-top: 4px;
}

.connections-head h1 {
  margin: 4px 0 6px;
  font-family: var(--font-serif);
  font-size: clamp(30px, 3.6vw, 42px);
  font-weight: 500;
  letter-spacing: -0.015em;
}

.connections-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  border-bottom: 1px solid var(--line);
}

.connection-count {
  margin: 0;
}

.status-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.status-filter {
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}

.status-filter:hover {
  border-color: var(--ink);
  color: var(--ink);
}

.status-filter.active {
  border-color: var(--ink);
  background: var(--ink);
  color: var(--paper);
}

.status-filter:focus-visible {
  outline: 2px solid var(--ink);
  outline-offset: 2px;
}

.connection-list {
  /* 整页一只文件夹：单列居中，不再左对齐成一列 */
  display: grid;
  justify-items: center;
  gap: 14px;
}

.connection-item {
  display: grid;
  gap: 6px;
}

.connection-security {
  justify-self: end;
  padding-right: 4px;
}

.connections-empty {
  display: grid;
  justify-items: center;
  gap: 10px;
  border: 1px dashed var(--line);
  border-radius: 18px;
  padding: 48px 20px;
  text-align: center;
}

.connections-empty strong {
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 500;
}

.connections-empty .fine {
  margin: 0;
}

.connection-invalid {
  padding-top: 48px;
  padding-bottom: 64px;
}

.connection-invalid .empty {
  display: grid;
  justify-items: center;
  gap: 10px;
  text-align: center;
}

.load-more {
  justify-self: center;
  margin-top: 4px;
}

@media (max-width: 640px) {
  .connections-page {
    padding-top: 24px;
  }

  .connections-head {
    align-items: flex-start;
  }

  .connections-head .btn {
    width: 100%;
  }

  .connections-toolbar {
    align-items: flex-end;
  }

  .status-filter {
    min-height: 44px;
  }
}
</style>

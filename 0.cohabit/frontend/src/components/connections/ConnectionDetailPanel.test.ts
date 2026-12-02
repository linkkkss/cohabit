import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import type { ConnectionDetail, ConnectionStatus } from '@/api/connections'
import { normalizeRoomSummary } from '@/api/rooms'

const {
  fetchConnectionMock,
  confirmConnectionMock,
  connectionErrorMessageMock,
  authMock,
  routerPushMock,
} = vi.hoisted(() => ({
  fetchConnectionMock: vi.fn(),
  confirmConnectionMock: vi.fn(),
  connectionErrorMessageMock: vi.fn(
    (_error: unknown, fallback = '操作没有完成，请稍后重试。') => fallback,
  ),
  authMock: {
    isAuthenticated: true,
    hasRoom: false,
    room: null as { code: string } | null,
    fetchMe: vi.fn(),
  },
  routerPushMock: vi.fn(),
}))

vi.mock('@/api/connections', () => ({
  fetchConnection: fetchConnectionMock,
  confirmConnection: confirmConnectionMock,
  acceptConnection: vi.fn(),
  declineConnection: vi.fn(),
  cancelConnection: vi.fn(),
  preApproveConnection: vi.fn(),
  connectionErrorMessage: connectionErrorMessageMock,
  isConnectionOpen: (status: ConnectionStatus) =>
    status === 'PENDING' || status === 'CONTACT_SHARED' || status === 'CONFIRMING',
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => authMock }))
vi.mock('vue-router', () => ({
  RouterLink: { name: 'RouterLink', props: ['to'], template: '<a><slot /></a>' },
  useRouter: () => ({ push: routerPushMock }),
}))

import ConnectionDetailPanel from '@/components/connections/ConnectionDetailPanel.vue'

enableAutoUnmount(afterEach)

const COUNTERPART = {
  uid: '0000000002',
  nickname: '林同学',
  avatar_key: 'avatar-01',
  gender: 'MALE' as const,
  college: '计算机科学与工程学院',
  college_code: '09',
  major: '计算机科学与技术',
  major_code: '0901',
  grade: 2026,
}

function detail(overrides: Partial<ConnectionDetail> = {}): ConnectionDetail {
  return {
    id: 11,
    type: 'INVITE',
    status: 'CONFIRMING',
    direction: 'inbox',
    initiator: COUNTERPART,
    target: null,
    room: null,
    message: '',
    contact_shared_at: null,
    expires_at: null,
    initiator_last_active_at: null,
    target_last_active_at: null,
    initiator_pre_approved: false,
    close_reason: '',
    actions: {
      can_accept: false,
      can_decline: false,
      can_cancel: true,
      can_confirm: true,
      can_pre_approve: false,
      can_view_contact: false,
    },
    initiator_confirm_at: null,
    target_confirm_at: null,
    closed_by: null,
    contact: {},
    version: 1,
    ...overrides,
  }
}

/** 构造 axios 形状的错误，供 `apiErrorCode` / `apiErrorBody` 识别。 */
function apiError(code: string, currentRoomCode?: string): Error {
  return Object.assign(new Error(code), {
    isAxiosError: true,
    response: {
      status: 409,
      data: {
        code,
        message: code,
        detail: null,
        ...(currentRoomCode ? { current_room_code: currentRoomCode } : {}),
      },
    },
  })
}

const ConfirmDialogStub = {
  name: 'ConfirmDialog',
  props: ['open', 'title', 'description', 'confirmLabel', 'tone', 'busy'],
  emits: ['confirm', 'cancel'],
  template: `
    <div v-if="open" class="confirm-stub">
      <button type="button" class="confirm-ok" @click="$emit('confirm')">confirm</button>
      <button type="button" class="confirm-cancel" @click="$emit('cancel')">cancel</button>
    </div>
  `,
}

function mountPanel() {
  return mount(ConnectionDetailPanel, {
    props: { connectionId: 11 },
    global: {
      stubs: {
        AvatarBadge: true,
        SecurityActions: true,
        ContactPanel: true,
        DeadlineProgress: true,
        DeadlineText: true,
        ConfirmDialog: ConfirmDialogStub,
      },
    },
    attachTo: document.body,
  })
}

beforeEach(() => {
  fetchConnectionMock.mockReset()
  fetchConnectionMock.mockResolvedValue(detail())
  confirmConnectionMock.mockReset()
  connectionErrorMessageMock.mockClear()
  routerPushMock.mockReset()
  routerPushMock.mockResolvedValue(undefined)
  authMock.fetchMe.mockReset()
  authMock.fetchMe.mockResolvedValue(undefined)
  authMock.hasRoom = false
  authMock.room = null
})

describe('ConnectionDetailPanel 确认成寝（F5）', () => {
  it('确认成功后先同步会话，再打开寝室页', async () => {
    confirmConnectionMock.mockResolvedValue(
      detail({
        status: 'CONFIRMED',
        room: normalizeRoomSummary({
          code: 'R-9001',
          title: 'A-9001',
          capacity: 4,
          member_count: 2,
          status: 'RECRUITING',
        }),
      }),
    )
    const wrapper = mountPanel()
    await flushPromises()

    await wrapper.get('button.btn-primary').trigger('click')
    await flushPromises()
    await wrapper.get('.confirm-ok').trigger('click')
    await flushPromises()

    expect(confirmConnectionMock).toHaveBeenCalledTimes(1)
    expect(authMock.fetchMe).toHaveBeenCalledTimes(1)
    expect(routerPushMock).toHaveBeenCalledWith('/rooms/R-9001')
    // 成寝后同页其余操作按钮全部禁用，避免重复确认。
    const confirmAgain = wrapper.findAll('button.btn-primary').filter((btn) => btn.text() === '确认并组寝')
    confirmAgain.forEach((btn) => expect(btn.attributes('disabled')).toBeDefined())
  })
})

describe('ConnectionDetailPanel 409 收敛（F7）', () => {
  it('ALREADY_IN_ROOM：同步会话、静默重拉，并提示当前寝室', async () => {
    confirmConnectionMock.mockRejectedValue(apiError('ALREADY_IN_ROOM', 'R-7777'))
    const wrapper = mountPanel()
    await flushPromises()

    await wrapper.get('button.btn-primary').trigger('click')
    await flushPromises()
    await wrapper.get('.confirm-ok').trigger('click')
    await flushPromises()

    expect(authMock.fetchMe).toHaveBeenCalledTimes(1)
    expect(fetchConnectionMock).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('#R-7777')
    expect(wrapper.text()).toContain('查看寝室 #R-7777')
  })
})

describe('ConnectionDetailPanel 在寝只读态（F4）', () => {
  it('已在寝室时确认按钮置灰并说明原因', async () => {
    authMock.hasRoom = true
    authMock.room = { code: 'R-2048' }
    const wrapper = mountPanel()
    await flushPromises()

    const confirm = wrapper.get('button.btn-primary')
    expect(confirm.attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('你已在寝室中，不能再接受新的邀请')
  })
})

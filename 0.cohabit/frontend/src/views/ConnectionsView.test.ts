import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import type { ConnectionSummary } from '@/api/connections'

const {
  fetchConnectionsMock,
  acceptConnectionMock,
  connectionErrorMessageMock,
  authMock,
  routerPushMock,
} = vi.hoisted(() => ({
  fetchConnectionsMock: vi.fn(),
  acceptConnectionMock: vi.fn(),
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
  fetchConnections: fetchConnectionsMock,
  acceptConnection: acceptConnectionMock,
  declineConnection: vi.fn(),
  cancelConnection: vi.fn(),
  preApproveConnection: vi.fn(),
  connectionErrorMessage: connectionErrorMessageMock,
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => authMock }))
vi.mock('vue-router', () => ({
  RouterLink: { name: 'RouterLink', props: ['to'], template: '<a><slot /></a>' },
  useRoute: () => ({ params: {}, query: {} }),
  useRouter: () => ({ push: routerPushMock }),
}))

import ConnectionsView from '@/views/ConnectionsView.vue'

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

const CONNECTION: ConnectionSummary = {
  id: 7,
  type: 'INVITE',
  status: 'PENDING',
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
    can_accept: true,
    can_decline: true,
    can_cancel: false,
    can_confirm: false,
    can_pre_approve: false,
    can_view_contact: false,
  },
}

function page(results: ConnectionSummary[] = [CONNECTION]) {
  return { count: results.length, next: null, previous: null, results }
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

function mountView() {
  return mount(ConnectionsView, {
    global: { stubs: { SecurityActions: true } },
    attachTo: document.body,
  })
}

beforeEach(() => {
  fetchConnectionsMock.mockReset()
  fetchConnectionsMock.mockResolvedValue(page())
  acceptConnectionMock.mockReset()
  acceptConnectionMock.mockResolvedValue({})
  connectionErrorMessageMock.mockClear()
  routerPushMock.mockReset()
  authMock.fetchMe.mockReset()
  authMock.fetchMe.mockResolvedValue(undefined)
  authMock.hasRoom = false
  authMock.room = null
})

describe('ConnectionsView 在寝只读态（F4）', () => {
  it('已在寝室时「同意」置灰，并给出不能接受新邀请的说明', async () => {
    authMock.hasRoom = true
    authMock.room = { code: 'R-2048' }
    const wrapper = mountView()
    await flushPromises()

    const accept = wrapper.get('button.btn-primary')
    expect(accept.text()).toBe('同意')
    expect(accept.attributes('disabled')).toBeDefined()
    expect(accept.attributes('title')).toContain('你已在寝室中，不能再接受新的邀请')

    expect(wrapper.text()).toContain('你已在寝室中，不能再接受新的邀请')
    expect(wrapper.text()).toContain('查看我的寝室 #R-2048')
  })

  it('未成寝时「同意」可正常点击', async () => {
    const wrapper = mountView()
    await flushPromises()

    const accept = wrapper.get('button.btn-primary')
    expect(accept.attributes('disabled')).toBeUndefined()
    expect(wrapper.text()).not.toContain('不能再接受新的邀请')
  })
})

describe('ConnectionsView 409 收敛（F7）', () => {
  it('接受时 ALREADY_IN_ROOM：同步会话、刷新列表并带寝室号提示', async () => {
    acceptConnectionMock.mockRejectedValue(apiError('ALREADY_IN_ROOM', 'R-7777'))
    const wrapper = mountView()
    await flushPromises()

    await wrapper.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(authMock.fetchMe).toHaveBeenCalledTimes(1)
    // 初次加载 + 409 后重新拉取。
    expect(fetchConnectionsMock).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('#R-7777')
    expect(wrapper.text()).toContain('查看寝室 #R-7777')
  })

  it('TARGET_IN_ROOM 同样走会话同步与提示', async () => {
    acceptConnectionMock.mockRejectedValue(apiError('TARGET_IN_ROOM'))
    const wrapper = mountView()
    await flushPromises()

    await wrapper.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(authMock.fetchMe).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('其余在途请求已自动关闭')
  })
})

describe('ConnectionsView 静默轮询（F6）', () => {
  it('25 秒后静默重新拉取列表，且不切回加载态', async () => {
    vi.useFakeTimers()
    try {
      const wrapper = mountView()
      await flushPromises()
      expect(fetchConnectionsMock).toHaveBeenCalledTimes(1)

      await vi.advanceTimersByTimeAsync(25_000)
      await flushPromises()

      expect(fetchConnectionsMock).toHaveBeenCalledTimes(2)
      expect(wrapper.find('.connection-list').exists()).toBe(true)
      expect(wrapper.text()).not.toContain('正在加载请求')
    } finally {
      vi.useRealTimers()
    }
  })
})

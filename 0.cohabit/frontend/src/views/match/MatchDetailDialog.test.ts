import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import type { PublicUser } from '@/api/profiles'

const { createConnectionMock, connectionErrorMessageMock, fetchPublicUserMock, authMock } = vi.hoisted(
  () => ({
    createConnectionMock: vi.fn(),
    connectionErrorMessageMock: vi.fn(
      (_error: unknown, fallback = '邀请没有发送成功，请稍后重试。') => fallback,
    ),
    fetchPublicUserMock: vi.fn(),
    authMock: {
      isAuthenticated: true,
      hasRoom: false,
      room: null as { code: string } | null,
    },
  }),
)

vi.mock('@/api/connections', () => ({
  createConnection: createConnectionMock,
  connectionErrorMessage: connectionErrorMessageMock,
}))
vi.mock('@/api/profiles', () => ({
  fetchPublicUser: fetchPublicUserMock,
  fetchQuestionnaire: vi.fn(() => Promise.reject(new Error('not needed'))),
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => authMock }))
vi.mock('vue-router', () => ({
  RouterLink: { name: 'RouterLink', template: '<a><slot /></a>' },
}))

import MatchDetailDialog from '@/views/match/MatchDetailDialog.vue'
import { MATCH_SCORE } from '@/test/fixtures/match'

enableAutoUnmount(afterEach)

const PUBLIC_USER: PublicUser = {
  uid: '0000000001',
  nickname: '林同学',
  avatar_key: 'avatar-01',
  gender: 'MALE',
  college: '计算机科学与工程学院',
  major: '计算机科学与技术',
  grade: 2026,
  tags: [],
  headline: null,
  prompts: {},
  completeness: 100,
}

/** 构造 axios 形状的错误，供 `apiErrorCode` 识别。 */
function apiError(code: string, detail: unknown = null): Error {
  return Object.assign(new Error(code), {
    isAxiosError: true,
    response: { status: 409, data: { code, message: code, detail } },
  })
}

function mountDialog() {
  return mount(MatchDetailDialog, {
    props: { match: MATCH_SCORE, open: true },
    global: {
      stubs: {
        AvatarBadge: true,
        TagChips: true,
        DimCompare: true,
        SecurityActions: true,
      },
    },
    attachTo: document.body,
  })
}

function inviteButton(wrapper: ReturnType<typeof mountDialog>) {
  return wrapper.get('button.btn-primary')
}

beforeEach(() => {
  // jsdom 未实现 <dialog> 的模态方法；测试只需要 open 状态。
  const prototype = HTMLDialogElement.prototype as unknown as Record<string, unknown>
  if (typeof prototype.showModal !== 'function') {
    prototype.showModal = function showModal(this: HTMLDialogElement) {
      this.setAttribute('open', '')
    }
    prototype.close = function close(this: HTMLDialogElement) {
      this.removeAttribute('open')
    }
  }

  authMock.hasRoom = false
  authMock.room = null
  createConnectionMock.mockReset()
  createConnectionMock.mockResolvedValue({})
  fetchPublicUserMock.mockReset()
  fetchPublicUserMock.mockResolvedValue(PUBLIC_USER)
})

describe('MatchDetailDialog 只读态（已在寝室）', () => {
  it('把邀请表单整块替换为置灰说明，且不发送请求', async () => {
    authMock.hasRoom = true
    authMock.room = { code: 'R-1024' }
    const wrapper = mountDialog()
    await flushPromises()

    const readonly = wrapper.get('.invite-readonly')
    expect(readonly.text()).toContain('你已在寝室中，暂不能发起新的邀请。')
    expect(wrapper.text()).toContain('只读浏览')

    // 表单（容量单选、留言框）不再出现，但详情内容仍完整可见。
    expect(wrapper.find('#match-invite-message').exists()).toBe(false)
    expect(wrapper.findAll('input[name="match-capacity"]')).toHaveLength(0)
    expect(wrapper.text()).toContain('为什么可能合拍')

    const button = inviteButton(wrapper)
    expect(button.attributes('disabled')).toBeDefined()
    await button.trigger('click')
    await flushPromises()
    expect(createConnectionMock).not.toHaveBeenCalled()
  })

  it('未成寝时保留完整邀请表单', async () => {
    const wrapper = mountDialog()
    await flushPromises()

    expect(wrapper.find('.invite-readonly').exists()).toBe(false)
    expect(wrapper.find('#match-invite-message').exists()).toBe(true)
    expect(inviteButton(wrapper).attributes('disabled')).toBeUndefined()

    await inviteButton(wrapper).trigger('click')
    await flushPromises()
    expect(createConnectionMock).toHaveBeenCalledTimes(1)
  })
})

describe('MatchDetailDialog 对方已在寝室', () => {
  it('409 TARGET_IN_ROOM 后置灰按钮并提示“对方已在寝室中”', async () => {
    createConnectionMock.mockRejectedValue(apiError('TARGET_IN_ROOM'))
    const wrapper = mountDialog()
    await flushPromises()

    await inviteButton(wrapper).trigger('click')
    await flushPromises()

    expect(createConnectionMock).toHaveBeenCalledTimes(1)
    expect(inviteButton(wrapper).attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('对方已在寝室中')

    // 再次点击不会重复发请求。
    await inviteButton(wrapper).trigger('click')
    await flushPromises()
    expect(createConnectionMock).toHaveBeenCalledTimes(1)
  })

  it('INVALID_STATE + detail.reason=TARGET_IN_ROOM 同样置灰', async () => {
    createConnectionMock.mockRejectedValue(apiError('INVALID_STATE', { reason: 'TARGET_IN_ROOM' }))
    const wrapper = mountDialog()
    await flushPromises()

    await inviteButton(wrapper).trigger('click')
    await flushPromises()

    expect(inviteButton(wrapper).attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('对方已在寝室中')
  })

  it('其他错误仍走错误提示，可重试', async () => {
    createConnectionMock.mockRejectedValue(apiError('RATE_LIMITED'))
    const wrapper = mountDialog()
    await flushPromises()

    await inviteButton(wrapper).trigger('click')
    await flushPromises()

    expect(inviteButton(wrapper).attributes('disabled')).toBeUndefined()
    expect(wrapper.text()).toContain('邀请没有发送成功')
  })
})

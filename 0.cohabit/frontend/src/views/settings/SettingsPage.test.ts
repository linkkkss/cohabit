import { afterEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, shallowMount } from '@vue/test-utils'
import SettingsPage from '@/views/settings/SettingsPage.vue'

const { updateMeMock, fetchMeMock, fetchBlocksMock, authMock } = vi.hoisted(() => {
  const updateMeMock = vi.fn((_patch: Record<string, unknown>) => Promise.resolve())
  const fetchMeMock = vi.fn(() => Promise.resolve())
  const fetchBlocksMock = vi.fn(() =>
    Promise.resolve({ count: 0, next: null, previous: null, results: [] }),
  )
  return {
    updateMeMock,
    fetchMeMock,
    fetchBlocksMock,
    authMock: {
      user: {
        uid: 'u1',
        nickname: '林同学',
        avatar_key: 'avatar-01',
        gender: 'MALE',
        college: '计算机科学与工程学院',
        college_code: '09',
        major: '计算机科学与技术',
        major_code: '090',
        grade: 2026,
      },
      hasRoom: false,
      isPreview: false,
      fetchMe: fetchMeMock,
      clearSession: vi.fn(),
      logout: vi.fn(),
    },
  }
})

vi.mock('@/api/me', () => ({
  updateMe: updateMeMock,
  deleteMe: vi.fn(() => Promise.resolve()),
  meFieldErrors: vi.fn(() => ({})),
}))
vi.mock('@/api/security', () => ({
  fetchBlocks: fetchBlocksMock,
  unblockUser: vi.fn(() => Promise.resolve()),
  blockErrorMessage: (_caught: unknown, fallback: string) => fallback,
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => authMock }))
vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() }),
  RouterLink: { name: 'RouterLink', props: ['to'], template: '<a><slot /></a>' },
}))

enableAutoUnmount(afterEach)

async function mountSettings() {
  const wrapper = shallowMount(SettingsPage)
  await flushPromises()
  return wrapper
}

describe('SettingsPage 只读资料', () => {
  it('学院/专业/年级只读，页面只有一个昵称输入框', async () => {
    const wrapper = await mountSettings()

    expect(wrapper.findAll('input')).toHaveLength(1)
    expect(wrapper.get('#settings-nickname').element).toBeInstanceOf(HTMLInputElement)
    expect(wrapper.find('select').exists()).toBe(false)
    expect(wrapper.text()).toContain('2026 级')
    expect(wrapper.text()).toContain('计算机科学与工程学院')
    expect(wrapper.text()).toContain('计算机科学与技术')
    expect(wrapper.text()).toContain('学院/专业在注册时确定，注册后不可修改；如需纠错请联系管理员。')
  })

  it('保存时只提交 nickname，不提交 grade/college/major', async () => {
    const wrapper = await mountSettings()

    await wrapper.get('#settings-nickname').setValue('新昵称')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(updateMeMock).toHaveBeenCalledTimes(1)
    const patch = updateMeMock.mock.calls[0]?.[0] as Record<string, unknown>
    expect(patch).toEqual({ nickname: '新昵称' })
    expect(patch).not.toHaveProperty('grade')
    expect(patch).not.toHaveProperty('college')
    expect(patch).not.toHaveProperty('major')
    expect(patch).not.toHaveProperty('college_code')
    expect(patch).not.toHaveProperty('major_code')
    expect(fetchMeMock).toHaveBeenCalledTimes(1)
  })
})

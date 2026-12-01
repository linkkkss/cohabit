import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import type { MajorOption } from '@/api/catalog'

const { fetchMatchesMock, fetchProfileMock, routeMock, catalogMock, authMock } = vi.hoisted(() => ({
  fetchMatchesMock: vi.fn(),
  fetchProfileMock: vi.fn(),
  routeMock: { query: {} as Record<string, unknown> },
  catalogMock: {
    status: 'ready',
    error: '',
    load: vi.fn(() => Promise.resolve(null)),
    majorsFor: vi.fn(() => [] as MajorOption[]),
  },
  authMock: {
    isAuthenticated: true,
    user: { college: '计算机科学与工程学院', college_code: '09', major: '计算机科学与技术' },
  },
}))

vi.mock('@/api/matching', () => ({ fetchMatches: fetchMatchesMock }))
vi.mock('@/api/profiles', () => ({ fetchProfile: fetchProfileMock }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => authMock }))
vi.mock('@/stores/catalog', () => ({ useCatalogStore: () => catalogMock }))
vi.mock('vue-router', () => ({
  useRoute: () => routeMock,
  RouterLink: { name: 'RouterLink', template: '<a><slot /></a>' },
}))

import MatchPage from '@/views/match/MatchPage.vue'
import CatalogCombobox from '@/components/catalog/CatalogCombobox.vue'
import { MAJOR_OPTIONS } from '@/test/fixtures/catalog'

enableAutoUnmount(afterEach)

const OWN_MAJORS = MAJOR_OPTIONS.filter((major) => major.college_code === '09')

function mountPage() {
  return mount(MatchPage, {
    global: { stubs: { MatchCard: true, MatchDetailDialog: true } },
    attachTo: document.body,
  })
}

describe('MatchPage 专业目录筛选', () => {
  beforeEach(() => {
    routeMock.query = {}
    catalogMock.status = 'ready'
    catalogMock.error = ''
    catalogMock.load.mockClear()
    catalogMock.majorsFor.mockReset()
    catalogMock.majorsFor.mockReturnValue(OWN_MAJORS)
    fetchMatchesMock.mockReset()
    fetchMatchesMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    fetchProfileMock.mockReset()
    fetchProfileMock.mockResolvedValue({ tags: [] })
  })

  it('首次加载读取 URL ?major_code= 并以 major_code 请求后端', async () => {
    routeMock.query = { major_code: '090' }
    const wrapper = mountPage()
    await flushPromises()

    expect(fetchMatchesMock).toHaveBeenCalledWith(
      expect.objectContaining({ major_code: '090', page: 1 }),
    )
    const input = wrapper.getComponent(CatalogCombobox).get('input')
    expect((input.element as HTMLInputElement).value).toBe('090-计算机科学与技术')
  })

  it('选择专业后应用筛选，只发送 major_code', async () => {
    const wrapper = mountPage()
    await flushPromises()

    const box = wrapper.getComponent(CatalogCombobox)
    await box.get('input').setValue('09J')
    const option = box.findAll('[role="option"]').find((item) => item.text().startsWith('09J-'))
    expect(option).toBeTruthy()
    await option!.trigger('click')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    const lastCall = fetchMatchesMock.mock.calls.at(-1)?.[0] as Record<string, unknown>
    expect(lastCall.major_code).toBe('09J')
    expect(lastCall).not.toHaveProperty('major')
  })

  it('重置筛选后不再发送 major_code', async () => {
    routeMock.query = { major_code: '090' }
    const wrapper = mountPage()
    await flushPromises()

    const reset = wrapper.findAll('button').find((button) => button.text() === '重置')
    expect(reset).toBeTruthy()
    await reset!.trigger('click')
    await flushPromises()

    const lastCall = fetchMatchesMock.mock.calls.at(-1)?.[0] as Record<string, unknown>
    expect(lastCall.major_code).toBeUndefined()
  })
})

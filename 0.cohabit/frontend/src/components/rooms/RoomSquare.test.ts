import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import * as roomsApi from '@/api/rooms'
import * as tagOptionsApi from '@/components/rooms/tagOptions'
import type { MajorOption } from '@/api/catalog'

const { catalogMock, authMock } = vi.hoisted(() => ({
  catalogMock: {
    status: 'ready',
    error: '',
    load: vi.fn(() => Promise.resolve(null)),
    majorsFor: vi.fn(() => [] as MajorOption[]),
  },
  authMock: {
    initialized: true,
    isAuthenticated: true,
    user: { college: '计算机科学与工程学院', college_code: '09' },
  },
}))

vi.mock('@/stores/auth', () => ({ useAuthStore: () => authMock }))
vi.mock('@/stores/catalog', () => ({ useCatalogStore: () => catalogMock }))

import RoomSquare from '@/components/rooms/RoomSquare.vue'
import RoomFilters, { type RoomFilterValue } from '@/components/rooms/RoomFilters.vue'
import { MAJOR_OPTIONS } from '@/test/fixtures/catalog'

enableAutoUnmount(afterEach)

const OWN_MAJORS = MAJOR_OPTIONS.filter((major) => major.college_code === '09')
const EMPTY_PAGE = { count: 0, next: null, previous: null, results: [] }

describe('RoomSquare 专业筛选', () => {
  let fetchRoomSquareSpy: ReturnType<typeof vi.spyOn>

  beforeEach(() => {
    catalogMock.status = 'ready'
    catalogMock.error = ''
    catalogMock.load.mockClear()
    catalogMock.majorsFor.mockReset()
    catalogMock.majorsFor.mockReturnValue(OWN_MAJORS)
    fetchRoomSquareSpy = vi.spyOn(roomsApi, 'fetchRoomSquare').mockResolvedValue(EMPTY_PAGE)
    vi.spyOn(tagOptionsApi, 'loadRoomTagOptions').mockResolvedValue([])
  })

  it('只把本院系专业传给筛选器，应用后按 major_code 请求', async () => {
    const wrapper = mount(RoomSquare, {
      global: {
        stubs: {
          RoomCard: true,
          RouterLink: { template: '<a><slot /></a>' },
        },
      },
      attachTo: document.body,
    })
    await flushPromises()

    expect(catalogMock.load).toHaveBeenCalled()
    expect(catalogMock.majorsFor).toHaveBeenCalledWith('09')
    expect(fetchRoomSquareSpy).toHaveBeenCalledWith(
      expect.objectContaining({ major_code: '', page: 1 }),
    )

    const filters = wrapper.getComponent(RoomFilters)
    expect(filters.props('majorOptions')).toEqual(OWN_MAJORS)

    const next: RoomFilterValue = { majorCode: '09J', capacity: 4, tags: ['早睡'] }
    filters.vm.$emit('update:modelValue', next)
    await flushPromises()
    filters.vm.$emit('submit')
    await flushPromises()

    expect(fetchRoomSquareSpy).toHaveBeenLastCalledWith({
      major_code: '09J',
      capacity: 4,
      tags: ['早睡'],
      page: 1,
      // 漂流墙一次铺满一屏，不再按 12 条分页
      pageSize: 120,
    })
  })
})

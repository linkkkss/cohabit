import { beforeEach, describe, expect, it, vi } from 'vitest'

const { getMock } = vi.hoisted(() => ({ getMock: vi.fn() }))

vi.mock('@/api/client', () => ({ api: { get: getMock } }))

import { fetchRoomSquare } from '@/api/rooms'

const ROOM = {
  code: '123456789',
  title: '安静小屋',
  capacity: 4,
  member_count: 2,
  status: 'RECRUITING',
  gender: 'MALE',
  college: '计算机科学与工程学院',
  college_code: '09',
  major: '计算机科学与技术',
  major_code: '090',
  tags: [],
}

describe('api/rooms 广场专业筛选', () => {
  beforeEach(() => {
    getMock.mockReset()
    getMock.mockResolvedValue({
      data: { count: 1, next: null, previous: null, results: [ROOM] },
    })
  })

  it('按目录 code 发送 major_code，并保留卡片需要的名称', async () => {
    const page = await fetchRoomSquare({ major_code: '090', capacity: 4 })

    expect(getMock).toHaveBeenCalledWith('rooms/', {
      params: { page: 1, page_size: 12, major_code: '090', capacity: 4 },
    })
    expect(page.results[0].major).toBe('计算机科学与技术')
    expect(page.results[0].major_code).toBe('090')
  })
})

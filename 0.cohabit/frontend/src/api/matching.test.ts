import { beforeEach, describe, expect, it, vi } from 'vitest'

const { getMock } = vi.hoisted(() => ({ getMock: vi.fn() }))

vi.mock('@/api/client', () => ({ api: { get: getMock } }))

import { fetchMatches } from '@/api/matching'

describe('api/matching 专业筛选', () => {
  beforeEach(() => {
    getMock.mockReset()
    getMock.mockResolvedValue({ data: { count: 0, next: null, previous: null, results: [] } })
  })

  it('只发送 major_code，不发送旧的 major 名称参数', async () => {
    await fetchMatches({ major_code: '711', minScore: 80 })

    expect(getMock).toHaveBeenCalledWith('/match', {
      params: { page: 1, page_size: 20, major_code: '711', min_score: 80 },
    })
  })

  it('专业为空时不带筛选参数，候选人保留 code 供内部使用', async () => {
    getMock.mockResolvedValueOnce({
      data: {
        count: 1,
        next: null,
        previous: null,
        results: [
          {
            target: {
              uid: '0000000001',
              nickname: '林同学',
              college: '计算机科学与工程学院',
              college_code: '09',
              major: '计算机科学与技术',
              major_code: '090',
              grade: 2026,
            },
            score: 80,
          },
        ],
      },
    })

    const page = await fetchMatches()

    expect(getMock.mock.calls[0][1].params).toEqual({ page: 1, page_size: 20 })
    expect(page.results[0].target.major_code).toBe('090')
  })
})

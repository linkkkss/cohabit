import { describe, expect, it, vi } from 'vitest'

const { getMock } = vi.hoisted(() => ({
  getMock: vi.fn(),
}))

vi.mock('@/api/client', () => ({ api: { get: getMock } }))

import {
  collegeOptions,
  fetchCatalog,
  findCollege,
  findMajor,
  majorBelongsToCollege,
  majorOptions,
  optionLabel,
  type CatalogOption,
} from '@/api/catalog'
import { TEST_CATALOG } from '@/test/fixtures/catalog'

describe('api/catalog', () => {
  it('fetchCatalog 请求 GET /catalog 并返回目录', async () => {
    getMock.mockResolvedValueOnce({ data: TEST_CATALOG })

    await expect(fetchCatalog()).resolves.toEqual(TEST_CATALOG)
    expect(getMock).toHaveBeenCalledWith('/catalog')
  })

  it('collegeOptions 使用 code-name，并提供检索所需字段', () => {
    expect(collegeOptions(TEST_CATALOG)).toEqual([
      { code: '09', name: '计算机科学与工程学院', label: '09-计算机科学与工程学院' },
      { code: '01', name: '建筑学院', label: '01-建筑学院' },
      { code: '71', name: '软件学院', label: '71-软件学院' },
    ])
    expect(collegeOptions(null)).toEqual([])
  })

  it('majorOptions 默认返回全部专业，可按学院过滤', () => {
    expect(majorOptions(TEST_CATALOG).map((item) => item.code)).toEqual([
      '090',
      '09J',
      '016',
      '011',
      '711',
    ])
    expect(majorOptions(TEST_CATALOG, '09').map((item) => item.code)).toEqual(['090', '09J'])
    expect(majorOptions(TEST_CATALOG, '09')[0]).toMatchObject({
      code: '090',
      name: '计算机科学与技术',
      label: '090-计算机科学与技术',
      college_code: '09',
      college_label: '09-计算机科学与工程学院',
    })
    expect(majorOptions(TEST_CATALOG, '不存在')).toEqual([])
  })

  it('findCollege / findMajor / majorBelongsToCollege 校验所属关系', () => {
    expect(findCollege(TEST_CATALOG, '09')?.name).toBe('计算机科学与工程学院')
    expect(findCollege(TEST_CATALOG, '')).toBeNull()
    expect(findMajor(TEST_CATALOG, '711')?.name).toBe('软件工程')
    expect(findMajor(TEST_CATALOG, '999')).toBeNull()
    expect(majorBelongsToCollege(TEST_CATALOG, '090', '09')).toBe(true)
    expect(majorBelongsToCollege(TEST_CATALOG, '090', '01')).toBe(false)
  })

  it('label 缺失时回退为 code-name', () => {
    const option = { code: '09', name: '计算机科学与工程学院' } as CatalogOption
    expect(optionLabel(option)).toBe('09-计算机科学与工程学院')
  })
})

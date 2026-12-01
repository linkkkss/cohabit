import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import * as catalogApi from '@/api/catalog'
import { TEST_CATALOG } from '@/test/fixtures/catalog'

describe('catalog store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.restoreAllMocks()
  })

  it('加载一次目录并缓存，专业按本院系 code 过滤', async () => {
    const fetchSpy = vi.spyOn(catalogApi, 'fetchCatalog').mockResolvedValue(TEST_CATALOG)
    const { useCatalogStore } = await import('@/stores/catalog')
    const store = useCatalogStore()

    expect(store.status).toBe('idle')
    await expect(store.load()).resolves.toEqual(TEST_CATALOG)
    expect(store.status).toBe('ready')
    expect(store.colleges.map((item) => item.code)).toEqual(['09', '01', '71'])
    expect(store.majorsFor('09').map((item) => item.code)).toEqual(['090', '09J'])
    expect(store.majorsFor('01').map((item) => item.code)).toEqual(['016', '011'])

    await store.load()
    expect(fetchSpy).toHaveBeenCalledTimes(1)
  })

  it('加载失败标记 error，重试成功后恢复 ready', async () => {
    const fetchSpy = vi
      .spyOn(catalogApi, 'fetchCatalog')
      .mockRejectedValueOnce(new Error('network'))
      .mockResolvedValueOnce(TEST_CATALOG)
    const { useCatalogStore } = await import('@/stores/catalog')
    const store = useCatalogStore()

    await expect(store.load()).resolves.toBeNull()
    expect(store.status).toBe('error')
    expect(store.error).not.toBe('')

    await expect(store.load()).resolves.toEqual(TEST_CATALOG)
    expect(store.status).toBe('ready')
    expect(fetchSpy).toHaveBeenCalledTimes(2)
  })
})

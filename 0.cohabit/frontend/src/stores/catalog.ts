/**
 * 院系 / 专业目录缓存（改造 v3 §6、§7.4）。
 *
 * `GET /api/catalog` 是公开只读接口，匹配页与寝室广场都要按「本院系专业」过滤：
 * 这里做一次进程内缓存，避免每次进页面都重复请求，也让两个页面共享同一份选项。
 */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { apiErrorMessage } from '@/api/client'
import {
  collegeOptions,
  fetchCatalog,
  majorOptions,
  type CatalogPayload,
  type CatalogOption,
  type MajorOption,
} from '@/api/catalog'

export type CatalogStatus = 'idle' | 'loading' | 'ready' | 'error'

export const useCatalogStore = defineStore('catalog', () => {
  const catalog = ref<CatalogPayload | null>(null)
  const status = ref<CatalogStatus>('idle')
  const error = ref('')
  let pending: Promise<CatalogPayload | null> | null = null

  /** 加载目录；已有缓存时直接复用，失败后再次调用即重试。 */
  function load(force = false): Promise<CatalogPayload | null> {
    if (!force && catalog.value) {
      return Promise.resolve(catalog.value)
    }
    if (pending) {
      return pending
    }
    status.value = 'loading'
    error.value = ''
    pending = fetchCatalog()
      .then((payload) => {
        catalog.value = payload
        status.value = 'ready'
        return payload
      })
      .catch((reason: unknown) => {
        status.value = 'error'
        error.value = apiErrorMessage(reason, '专业目录加载失败，请稍后重试。')
        return null
      })
      .finally(() => {
        pending = null
      })
    return pending
  }

  /** 31 个学院选项（code-name）。 */
  const colleges = computed<CatalogOption[]>(() => collegeOptions(catalog.value))

  /** 专业选项：传学院 code 时只列该学院专业；不传则全量。 */
  function majorsFor(collegeCode?: string): MajorOption[] {
    return majorOptions(catalog.value, collegeCode || undefined)
  }

  return {
    catalog,
    status,
    error,
    colleges,
    load,
    majorsFor,
  }
})

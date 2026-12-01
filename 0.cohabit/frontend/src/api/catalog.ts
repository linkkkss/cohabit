/**
 * 院系 / 专业目录（docs/04 §2.2、改造 v3 §6.1）。
 *
 * 目录由后端 `GET /api/catalog` 一次性返回（31 学院 / 138 专业），前端在本地做
 * 子串检索，不分页。选择器选项统一使用 `label`（`code-name`）；卡片只展示名称。
 */
import { api } from '@/api/client'

export interface CatalogMajor {
  code: string
  name: string
  /** `code-name`，后端已派生；缺失时前端按同格式兜底。 */
  label: string
  college_code: string
}

export interface CatalogCollege {
  code: string
  name: string
  /** `code-name`，例如 `09-计算机科学与工程学院`。 */
  label: string
  majors: CatalogMajor[]
}

export interface CatalogPayload {
  version: string
  colleges: CatalogCollege[]
}

/** 选择器统一选项：`label` 是展示文本（code-name），提交时只用 `code`。 */
export interface CatalogOption {
  code: string
  name: string
  label: string
}

/** 专业选项额外携带所属学院，供“选专业反填学院”使用。 */
export interface MajorOption extends CatalogOption {
  college_code: string
  college_label: string
}

/** 缺失 label 时按 `code-name` 兜底；卡片不应直接使用该函数展示 code。 */
export function optionLabel(option: Pick<CatalogOption, 'code' | 'name' | 'label'>): string {
  return option.label || `${option.code}-${option.name}`
}

/** 公开目录；注册前可调用，失败时由页面显示重试，不回退自由文本。 */
export async function fetchCatalog(): Promise<CatalogPayload> {
  const { data } = await api.get<CatalogPayload>('/catalog')
  return data
}

export function collegeOptions(catalog: CatalogPayload | null | undefined): CatalogOption[] {
  return (catalog?.colleges ?? []).map((college) => ({
    code: college.code,
    name: college.name,
    label: optionLabel(college),
  }))
}

/**
 * 专业选项：
 * - 传 `collegeCode` 时只列该学院专业；
 * - 不传时列全量专业（注册页未选学院时可全局搜）。
 */
export function majorOptions(
  catalog: CatalogPayload | null | undefined,
  collegeCode?: string,
): MajorOption[] {
  const colleges = catalog?.colleges ?? []
  const selected = collegeCode ? colleges.filter((college) => college.code === collegeCode) : colleges
  return selected.flatMap((college) =>
    college.majors.map((major) => ({
      code: major.code,
      name: major.name,
      label: optionLabel(major),
      college_code: major.college_code || college.code,
      college_label: optionLabel(college),
    })),
  )
}

export function findCollege(
  catalog: CatalogPayload | null | undefined,
  code: string,
): CatalogCollege | null {
  if (!code) {
    return null
  }
  return (catalog?.colleges ?? []).find((college) => college.code === code) ?? null
}

export function findMajor(
  catalog: CatalogPayload | null | undefined,
  code: string,
): MajorOption | null {
  if (!code) {
    return null
  }
  for (const college of catalog?.colleges ?? []) {
    const major = college.majors.find((item) => item.code === code)
    if (major) {
      return {
        code: major.code,
        name: major.name,
        label: optionLabel(major),
        college_code: major.college_code || college.code,
        college_label: optionLabel(college),
      }
    }
  }
  return null
}

/** 注册/保存前的归属校验：专业必须属于所选学院。 */
export function majorBelongsToCollege(
  catalog: CatalogPayload | null | undefined,
  majorCode: string,
  collegeCode: string,
): boolean {
  const major = findMajor(catalog, majorCode)
  return Boolean(major && major.college_code === collegeCode)
}

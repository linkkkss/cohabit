import type { CatalogPayload, CatalogOption, MajorOption } from '@/api/catalog'
import { collegeOptions, majorOptions } from '@/api/catalog'

/** 测试用最小目录：覆盖学院排序、专业跨学院与 3 位数字 / 字母 code。 */
export const TEST_CATALOG: CatalogPayload = {
  version: '2026-test',
  colleges: [
    {
      code: '09',
      name: '计算机科学与工程学院',
      label: '09-计算机科学与工程学院',
      majors: [
        {
          code: '090',
          name: '计算机科学与技术',
          label: '090-计算机科学与技术',
          college_code: '09',
        },
        {
          code: '09J',
          name: '计算机科学拔尖学生培养基地',
          label: '09J-计算机科学拔尖学生培养基地',
          college_code: '09',
        },
      ],
    },
    {
      code: '01',
      name: '建筑学院',
      label: '01-建筑学院',
      majors: [
        {
          code: '016',
          name: '城乡规划',
          label: '016-城乡规划',
          college_code: '01',
        },
        {
          code: '011',
          name: '建筑学',
          label: '011-建筑学',
          college_code: '01',
        },
      ],
    },
    {
      code: '71',
      name: '软件学院',
      label: '71-软件学院',
      majors: [
        {
          code: '711',
          name: '软件工程',
          label: '711-软件工程',
          college_code: '71',
        },
      ],
    },
  ],
}

export const COLLEGE_OPTIONS: CatalogOption[] = collegeOptions(TEST_CATALOG)
export const MAJOR_OPTIONS: MajorOption[] = majorOptions(TEST_CATALOG)

import { afterEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import RoomFilters, { type RoomFilterValue } from '@/components/rooms/RoomFilters.vue'
import CatalogCombobox from '@/components/catalog/CatalogCombobox.vue'
import { MAJOR_OPTIONS } from '@/test/fixtures/catalog'

enableAutoUnmount(afterEach)

const OWN_MAJORS = MAJOR_OPTIONS.filter((major) => major.college_code === '09')

function mountFilters(value: RoomFilterValue = { majorCode: '', capacity: null, tags: [] }) {
  return mount(RoomFilters, {
    props: {
      modelValue: value,
      majorOptions: OWN_MAJORS,
      college: '计算机科学与工程学院',
      tagOptions: [],
    },
    attachTo: document.body,
  })
}

describe('RoomFilters 专业目录筛选', () => {
  it('只展示本院系专业目录项，默认全部专业', async () => {
    const wrapper = mountFilters()
    const box = wrapper.getComponent(CatalogCombobox)
    const input = box.get('input')

    expect((input.element as HTMLInputElement).value).toBe('')
    expect(input.attributes('placeholder')).toContain('全部专业')

    await input.trigger('focus')
    const labels = box.findAll('[role="option"]').map((item) => item.text())
    expect(labels).toEqual(OWN_MAJORS.map((major) => major.label))
    expect(labels).not.toContain('016-城乡规划')
  })

  it('选中专业后 emit majorCode（不是名称）', async () => {
    const wrapper = mountFilters()
    const box = wrapper.getComponent(CatalogCombobox)

    await box.get('input').setValue('09J')
    const option = box.findAll('[role="option"]').find((item) => item.text() === '09J-计算机科学拔尖学生培养基地')
    expect(option).toBeTruthy()
    await option!.trigger('click')

    const emitted = wrapper.emitted('update:modelValue') as [RoomFilterValue][]
    expect(emitted.at(-1)?.[0]).toEqual({ majorCode: '09J', capacity: null, tags: [] })
  })

  it('清空后回到全部专业', async () => {
    const wrapper = mountFilters({ majorCode: '09J', capacity: null, tags: [] })
    await flushPromises()

    const clear = wrapper.get('[aria-label="清空选择"]')
    await clear.trigger('click')

    const emitted = wrapper.emitted('update:modelValue') as [RoomFilterValue][]
    expect(emitted.at(-1)?.[0].majorCode).toBe('')
  })
})

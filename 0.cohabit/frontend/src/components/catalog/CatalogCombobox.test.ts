import { afterEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import CatalogCombobox from '@/components/catalog/CatalogCombobox.vue'
import { COLLEGE_OPTIONS, MAJOR_OPTIONS } from '@/test/fixtures/catalog'

enableAutoUnmount(afterEach)

function mountCombobox(modelValue = '', options = COLLEGE_OPTIONS) {
  return mount(CatalogCombobox, {
    props: { modelValue, options },
    attachTo: document.body,
  })
}

describe('CatalogCombobox', () => {
  it('按名称/代码子串过滤，选项展示 code-name', async () => {
    const wrapper = mountCombobox()
    const input = wrapper.get('input[role="combobox"]')

    await input.trigger('focus')
    expect(input.attributes('aria-expanded')).toBe('true')
    expect(wrapper.findAll('[role="option"]').map((item) => item.text())).toEqual([
      '09-计算机科学与工程学院',
      '01-建筑学院',
      '71-软件学院',
    ])

    await input.setValue('计算机')
    expect(wrapper.findAll('[role="option"]').map((item) => item.text())).toEqual([
      '09-计算机科学与工程学院',
    ])

    await input.setValue('71')
    expect(wrapper.findAll('[role="option"]').map((item) => item.text())).toEqual(['71-软件学院'])

    await input.setValue('建筑')
    expect(wrapper.findAll('[role="option"]').map((item) => item.text())).toEqual(['01-建筑学院'])
  })

  it('支持键盘上下移动、Enter 选中并回显选项', async () => {
    const wrapper = mountCombobox('', MAJOR_OPTIONS)
    const input = wrapper.get('input[role="combobox"]')

    await input.trigger('focus')
    await input.setValue('软件')
    await input.trigger('keydown', { key: 'ArrowDown' })
    expect(input.attributes('aria-activedescendant')).toBeTruthy()

    await input.trigger('keydown', { key: 'Enter' })
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual(['711'])
    expect(wrapper.emitted('select')?.[0]?.[0]).toMatchObject({ code: '711', name: '软件工程' })

    await wrapper.setProps({ modelValue: '711' })
    expect((input.element as HTMLInputElement).value).toBe('711-软件工程')
  })

  it('Esc 关闭并恢复已选文本；点击外部也关闭', async () => {
    const wrapper = mountCombobox('090', MAJOR_OPTIONS)
    const input = wrapper.get('input[role="combobox"]')
    expect((input.element as HTMLInputElement).value).toBe('090-计算机科学与技术')

    await input.trigger('focus')
    await input.setValue('建筑')
    expect(wrapper.findAll('[role="option"]')).toHaveLength(1)

    await input.trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('[role="listbox"]').exists()).toBe(false)
    expect((input.element as HTMLInputElement).value).toBe('090-计算机科学与技术')

    await input.trigger('focus')
    expect(wrapper.find('[role="listbox"]').exists()).toBe(true)
    document.body.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
    await flushPromises()
    expect(wrapper.find('[role="listbox"]').exists()).toBe(false)
  })

  it('无结果时显示空态', async () => {
    const wrapper = mountCombobox()
    const input = wrapper.get('input[role="combobox"]')

    await input.trigger('focus')
    await input.setValue('不存在的学院')
    expect(wrapper.findAll('[role="option"]')).toHaveLength(0)
    expect(wrapper.text()).toContain('没有匹配的选项')
    expect(wrapper.find('[role="status"]').exists()).toBe(true)
  })

  it('支持清空选择并暴露完整 ARIA 属性', async () => {
    const wrapper = mountCombobox('090')
    const input = wrapper.get('input[role="combobox"]')
    expect(input.attributes('role')).toBe('combobox')
    expect(input.attributes('aria-autocomplete')).toBe('list')
    expect(input.attributes('aria-expanded')).toBe('false')

    await input.trigger('focus')
    expect(input.attributes('aria-controls')).toBe(wrapper.get('[role="listbox"]').attributes('id'))
    await input.trigger('keydown', { key: 'ArrowDown' })
    expect(input.attributes('aria-activedescendant')).toBe(
      wrapper.get('[role="option"]').attributes('id'),
    )

    await wrapper.get('button[aria-label="清空选择"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual([''])
  })
})

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import RegisterPanel from '@/views/auth/RegisterPanel.vue'
import CatalogCombobox from '@/components/catalog/CatalogCombobox.vue'
import * as catalogApi from '@/api/catalog'
import { TEST_CATALOG } from '@/test/fixtures/catalog'

const { registerMock, pushMock, authMock } = vi.hoisted(() => {
  const registerMock = vi.fn((_payload: Record<string, unknown>) => Promise.resolve())
  const pushMock = vi.fn(() => Promise.resolve())
  return {
    registerMock,
    pushMock,
    authMock: {
      isPreview: false,
      isProfileComplete: true,
      hasRoom: false,
      register: registerMock,
      sendCode: vi.fn(() => Promise.resolve('')),
    },
  }
})

vi.mock('@/stores/auth', () => ({ useAuthStore: () => authMock }))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {} }),
  useRouter: () => ({ push: pushMock }),
}))

enableAutoUnmount(afterEach)

let fetchCatalogSpy: ReturnType<typeof vi.spyOn>

beforeEach(() => {
  fetchCatalogSpy = vi.spyOn(catalogApi, 'fetchCatalog').mockResolvedValue(TEST_CATALOG)
})

async function mountRegister(): Promise<VueWrapper> {
  const wrapper = mount(RegisterPanel, { props: { active: false }, attachTo: document.body })
  await flushPromises()
  return wrapper
}

async function fillAccount(wrapper: VueWrapper): Promise<void> {
  await wrapper.get('#reg-email').setValue('lin@stu.edu.cn')
  await wrapper.get('#reg-code').setValue('123456')
  await wrapper.get('#reg-password').setValue('secret123')
  await wrapper.get('#reg-nickname').setValue('林同学')
}

async function choose(
  wrapper: VueWrapper,
  index: number,
  query: string,
  optionLabel: string,
): Promise<void> {
  const box = wrapper.findAllComponents(CatalogCombobox)[index]
  expect(box, `第 ${index} 个选择器不存在`).toBeTruthy()
  const input = box.get('input')
  await input.trigger('focus')
  await input.setValue(query)
  const option = box.findAll('[role="option"]').find((item) => item.text() === optionLabel)
  expect(option, `未找到选项：${optionLabel}`).toBeTruthy()
  await option!.trigger('click')
  await flushPromises()
}

function inputValue(wrapper: VueWrapper, selector: string): string {
  return (wrapper.get(selector).element as HTMLInputElement).value
}

describe('RegisterPanel 学院/专业选择器', () => {
  it('专业可全局搜索，选中后自动回填所属学院', async () => {
    const wrapper = await mountRegister()

    await choose(wrapper, 1, '711', '711-软件工程')

    expect(inputValue(wrapper, '#reg-major')).toBe('711-软件工程')
    expect(inputValue(wrapper, '#reg-college')).toBe('71-软件学院')
  })

  it('切换学院后清空不属于该学院的专业', async () => {
    const wrapper = await mountRegister()

    await choose(wrapper, 0, '09', '09-计算机科学与工程学院')
    await choose(wrapper, 1, '090', '090-计算机科学与技术')
    expect(inputValue(wrapper, '#reg-major')).toBe('090-计算机科学与技术')

    await choose(wrapper, 0, '01', '01-建筑学院')

    expect(inputValue(wrapper, '#reg-college')).toBe('01-建筑学院')
    expect(inputValue(wrapper, '#reg-major')).toBe('')

    await wrapper.get('#reg-major').trigger('focus')
    const labels = wrapper
      .findAllComponents(CatalogCombobox)[1]
      .findAll('[role="option"]')
      .map((item) => item.text())
    expect(labels).toEqual(['016-城乡规划', '011-建筑学'])
    expect(labels.join('')).not.toContain('090')
  })

  it('学院/专业必填，年级固定显示 2026 级且没有下拉', async () => {
    const wrapper = await mountRegister()
    await fillAccount(wrapper)

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(registerMock).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('请选择学院。')
    expect(wrapper.text()).toContain('请选择专业。')
    expect(wrapper.get('#reg-grade').text()).toBe('2026 级')
    expect(wrapper.find('select').exists()).toBe(false)
    expect(wrapper.text()).toContain('学院与专业注册后不可修改，请确认后再提交。')
  })

  it('提交只发送 college_code / major_code，不带 grade 或名称文本', async () => {
    const wrapper = await mountRegister()
    await fillAccount(wrapper)
    await choose(wrapper, 0, '09', '09-计算机科学与工程学院')
    await choose(wrapper, 1, '090', '090-计算机科学与技术')

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(registerMock).toHaveBeenCalledTimes(1)
    const payload = registerMock.mock.calls[0]?.[0] as Record<string, unknown>
    expect(payload).toEqual({
      email: 'lin@stu.edu.cn',
      code: '123456',
      password: 'secret123',
      nickname: '林同学',
      gender: 'MALE',
      college_code: '09',
      major_code: '090',
      invite_code: '',
    })
    expect(payload).not.toHaveProperty('grade')
    expect(payload).not.toHaveProperty('college')
    expect(payload).not.toHaveProperty('major')
    expect(pushMock).toHaveBeenCalledWith('/match')
  })

  it('目录加载失败显示重试，失败时不回退为自由文本', async () => {
    fetchCatalogSpy.mockRejectedValueOnce(new Error('offline'))
    const wrapper = await mountRegister()

    expect(wrapper.text()).toContain('学院与专业目录加载失败，请重试。')
    expect((wrapper.get('#reg-college').element as HTMLInputElement).disabled).toBe(true)
    expect((wrapper.get('#reg-major').element as HTMLInputElement).disabled).toBe(true)

    const retry = wrapper.findAll('button').find((button) => button.text() === '重试加载目录')
    expect(retry).toBeTruthy()
    await retry!.trigger('click')
    await flushPromises()
    expect(fetchCatalogSpy).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).not.toContain('目录加载失败')
    expect((wrapper.get('#reg-college').element as HTMLInputElement).disabled).toBe(false)
  })
})

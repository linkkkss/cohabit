import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

const { postMock, getMock } = vi.hoisted(() => ({
  postMock: vi.fn(),
  getMock: vi.fn(),
}))

vi.mock('@/api/client', () => ({
  api: { post: postMock, get: getMock },
  apiErrorMessage: (_error: unknown, fallback = '请求失败') => fallback,
  refreshAccessToken: vi.fn(() => Promise.resolve(null)),
  setAccessToken: vi.fn(),
}))

import { useAuthStore, type RegisterPayload } from '@/stores/auth'

const BASE_PAYLOAD: RegisterPayload = {
  email: 'lin@stu.edu.cn',
  code: '123456',
  password: 'secret123',
  nickname: '林同学',
  gender: 'MALE',
  college_code: '09',
  major_code: '090',
}

const SERVER_USER = {
  uid: 'u1',
  nickname: '林同学',
  avatar_key: 'avatar-01',
  gender: 'MALE',
  college: '计算机科学与工程学院',
  college_code: '09',
  major: '计算机科学与技术',
  major_code: '090',
  grade: 2026,
}

beforeEach(() => {
  setActivePinia(createPinia())
  postMock.mockResolvedValue({ data: { access: 'jwt-token', user: SERVER_USER } })
})

describe('auth store 注册契约', () => {
  it('只提交两个目录 code，不提交 grade/college/major 名称', async () => {
    const store = useAuthStore()

    await store.register({ ...BASE_PAYLOAD, invite_code: 'ABCD1234' })

    expect(postMock).toHaveBeenCalledTimes(1)
    const [url, body, config] = postMock.mock.calls[0]!
    expect(url).toBe('/auth/register')
    expect(config).toEqual({ skipAuthRefresh: true })
    expect(body).toEqual({
      email: 'lin@stu.edu.cn',
      code: '123456',
      password: 'secret123',
      nickname: '林同学',
      gender: 'MALE',
      college_code: '09',
      major_code: '090',
      invite_code: 'ABCD1234',
    })
    expect(body).not.toHaveProperty('grade')
    expect(body).not.toHaveProperty('college')
    expect(body).not.toHaveProperty('major')
    expect(store.user?.college).toBe('计算机科学与工程学院')
    expect(store.user?.college_code).toBe('09')
    expect(store.user?.major_code).toBe('090')
    expect(store.user?.grade).toBe(2026)
  })

  it('邀请码为空时不出现在请求体', async () => {
    const store = useAuthStore()

    await store.register({ ...BASE_PAYLOAD, invite_code: '   ' })

    const body = postMock.mock.calls[0]?.[1] as Record<string, unknown>
    expect(body).not.toHaveProperty('invite_code')
    expect(body.college_code).toBe('09')
    expect(body.major_code).toBe('090')
  })
})

import { describe, expect, it, vi } from 'vitest'

const { putMock, deleteMock, errorBodyMock } = vi.hoisted(() => ({
  putMock: vi.fn((_url: string, _body: Record<string, unknown>) =>
    Promise.resolve({ data: {} }),
  ),
  deleteMock: vi.fn((_url: string) => Promise.resolve({ data: {} })),
  errorBodyMock: vi.fn((): unknown => null),
}))

vi.mock('@/api/client', () => ({
  api: { put: putMock, delete: deleteMock },
  apiErrorBody: errorBodyMock,
}))

import { deleteMe, meFieldErrors, updateMe } from '@/api/me'

describe('api/me', () => {
  it('updateMe 只发送 nickname', async () => {
    await updateMe({ nickname: '新昵称' })

    expect(putMock).toHaveBeenCalledWith('/me', { nickname: '新昵称' })
    expect(putMock.mock.calls[0]?.[1]).toEqual({ nickname: '新昵称' })
  })

  it('deleteMe 调用 DELETE /me', async () => {
    await deleteMe()
    expect(deleteMock).toHaveBeenCalledWith('/me')
  })

  it('meFieldErrors 同时解析字符串和 {code,message} 字段', () => {
    errorBodyMock.mockReturnValueOnce({
      detail: {
        fields: {
          nickname: '昵称已被占用。',
          grade: { code: 'INVALID', message: '年级不可修改。' },
          ignored: 42,
        },
      },
    })

    expect(meFieldErrors(new Error('invalid'))).toEqual({
      nickname: '昵称已被占用。',
      grade: '年级不可修改。',
    })
  })
})

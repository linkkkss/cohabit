import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import RoomCard from '@/components/rooms/RoomCard.vue'
import { normalizeRoomSummary } from '@/api/rooms'

const ROOM = normalizeRoomSummary({
  code: '987654321',
  title: '安静小屋',
  capacity: 4,
  member_count: 2,
  status: 'RECRUITING',
  gender: 'MALE',
  college: '计算机科学与工程学院',
  college_code: '09',
  major: '计算机科学与技术',
  major_code: '090',
  tags: [],
  owner: { uid: 'u1', nickname: '房主', avatar_key: 'avatar-01' },
  can_apply: true,
})

describe('RoomCard 卡片去 code', () => {
  it('副标题只显示学院/专业名称，不显示目录 code', () => {
    const wrapper = mount(RoomCard, {
      props: { room: ROOM },
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    const text = wrapper.text()

    expect(text).toContain('计算机科学与工程学院')
    expect(text).toContain('计算机科学与技术')
    expect(text).not.toContain('090')
    expect(text).not.toContain('09-')
  })
})

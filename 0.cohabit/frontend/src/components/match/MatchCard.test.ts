import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import MatchCard from '@/components/match/MatchCard.vue'
import { MATCH_SCORE } from '@/test/fixtures/match'

describe('MatchCard 卡片去 code', () => {
  it('只显示学院/专业名称，不显示目录 code', () => {
    const wrapper = mount(MatchCard, { props: { match: MATCH_SCORE } })
    const text = wrapper.text()

    expect(text).toContain('计算机科学与工程学院')
    expect(text).toContain('计算机科学与技术')
    expect(text).not.toContain('090')
    expect(text).not.toContain('09-')
  })
})

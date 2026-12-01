import type { MatchScore } from '@/api/matching'

const DIMS = {
  sleep: 60,
  clean: 60,
  social: 60,
  noise: 60,
  boundary: 60,
  spend: 60,
}

/** 匹配卡片测试用：code 只供内部逻辑，卡片不应渲染。 */
export const MATCH_SCORE: MatchScore = {
  target: {
    uid: '0000000001',
    nickname: '林同学',
    avatar_key: 'avatar-01',
    gender: 'MALE',
    college: '计算机科学与工程学院',
    college_code: '09',
    major: '计算机科学与技术',
    major_code: '090',
    grade: 2026,
    completeness: 100,
    tags: ['早睡'],
    headline: '想找安静一点的室友。',
    last_active_at: null,
  },
  score: 86,
  base: 80,
  tag_bonus: 6,
  red_penalty: 0,
  dims: { a: DIMS, b: DIMS, dim_score: DIMS },
  reasons: [],
  conflicts: [],
  risks: [],
  version_warning: null,
}

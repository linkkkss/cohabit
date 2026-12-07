<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { apiErrorCode, apiErrorMessage } from '@/api/client'
import { fetchProfile } from '@/api/profiles'
import { fetchMatches, type MatchScore } from '@/api/matching'
import CatalogCombobox from '@/components/catalog/CatalogCombobox.vue'
import ProfileCarousel from '@/components/match/ProfileCarousel.vue'
import MatchDetailDialog from '@/views/match/MatchDetailDialog.vue'
import StateBlock from '@/components/common/StateBlock.vue'
import NoticeBar from '@/components/common/NoticeBar.vue'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'

/**
 * 匹配页（docs/05 §7.2 /match）：
 * - 固定筛选（本学院 / 同性别 / 画像 100%）只展示、不提供关闭；
 * - 可选筛选：专业（目录 code，默认全部）+ 最低契合度；
 * - 卡片顺序由后端给定（分数 → 完整度 → 更新时间 → uid），前端不重排；
 * - 有红线冲突的候选照样展示（docs/03 §5.4），只用琥珀角标提示。
 */

const PAGE_SIZE = 20

const route = useRoute()
const auth = useAuthStore()
const catalog = useCatalogStore()

const status = ref<'loading' | 'ready' | 'error'>('loading')
const errorMessage = ref('')
const incomplete = ref(false)
const matches = ref<MatchScore[]>([])
const total = ref(0)
const nextPage = ref<number | null>(null)
const loadingMore = ref(false)
const loadMoreError = ref('')
const securityNotice = ref('')
const myTags = ref<string[]>([])

const filters = reactive({ majorCode: '', minScore: 0 })
const applied = reactive({ majorCode: '', minScore: 0 })
/** 筛选收成一条，默认不展开——首屏必须露出候选。 */
const filtersOpen = ref(false)

const activeFilterCount = computed(
  () => (applied.majorCode ? 1 : 0) + (applied.minScore ? 1 : 0),
)

const majorLabel = computed(() => {
  const hit = majorOptions.value.find((item) => item.code === applied.majorCode)
  return hit?.name ?? '全部专业'
})

const scoreLabel = computed(() =>
  applied.minScore ? `契合度 ${applied.minScore} 以上` : '不限契合度',
)

const majorOptions = computed(() => {
  const collegeCode = auth.user?.college_code
  return collegeCode ? catalog.majorsFor(collegeCode) : []
})

const selected = ref<MatchScore | null>(null)
const dialogOpen = ref(false)

/**
 * 只读态（待确认-匹配页只读与多流确认 §4.1 F2）：
 * 已在寝室的用户仍可浏览候选、筛选与详情，但不能再发起邀请。
 * 统一由 `auth.hasRoom` 派生，不新增 store。
 */
const readOnly = computed(() => auth.hasRoom)
const roomCode = computed(() => auth.room?.code ?? '')

const emptyTitle = computed(() =>
  incomplete.value ? '先完成画像' : '还没有候选',
)

const emptyMessage = computed(() =>
  incomplete.value
    ? '先完成画像，才能看到可能合拍的人。'
    : '还没有候选。同学院、同性别的同学完成画像后会出现在这里。',
)

async function loadMyTags(): Promise<void> {
  try {
    const profile = await fetchProfile()
    myTags.value = profile.tags
  } catch {
    // 标签高亮只是锦上添花，取不到就不标。
  }
}

async function load(reset = true): Promise<void> {
  loadMoreError.value = ''
  if (reset) {
    status.value = 'loading'
    incomplete.value = false
    matches.value = []
    total.value = 0
    nextPage.value = null
  } else {
    loadingMore.value = true
  }

  const page = reset ? 1 : (nextPage.value ?? 1)
  try {
    const payload = await fetchMatches({
      page,
      pageSize: PAGE_SIZE,
      major_code: applied.majorCode || undefined,
      minScore: applied.minScore > 0 ? applied.minScore : undefined,
    })
    total.value = payload.count
    matches.value = reset ? payload.results : [...matches.value, ...payload.results]
    nextPage.value = payload.next ? page + 1 : null
    status.value = 'ready'
  } catch (error) {
    if (apiErrorCode(error) === 'PROFILE_INCOMPLETE') {
      incomplete.value = true
      matches.value = []
      status.value = 'ready'
    } else if (reset) {
      status.value = 'error'
      errorMessage.value = apiErrorMessage(error, '匹配加载失败，请稍后重试。')
    } else {
      loadMoreError.value = apiErrorMessage(error, '加载更多失败，请稍后重试。')
    }
  } finally {
    loadingMore.value = false
  }
}

function applyFilters(): void {
  applied.majorCode = filters.majorCode
  applied.minScore = filters.minScore
  filtersOpen.value = false
  void load(true)
}

function resetFilters(): void {
  filters.majorCode = ''
  filters.minScore = 0
  applyFilters()
}

function openDetail(match: MatchScore): void {
  selected.value = match
  dialogOpen.value = true
}

function reload(): void {
  void load(true)
}

/** 在匹配详情里拉黑后：刷新候选并给出列表页提示（详情弹层已关闭）。 */
function onBlocked(): void {
  securityNotice.value = '已拉黑。进行中的请求已关闭，对方不会再出现在你的候选里。'
  reload()
}

onMounted(() => {
  void catalog.load()
  void loadMyTags()
  void load(true)
})

// 从画像页返回时可能带 ?major_code=，方便直接筛专业。
const initialMajor = route.query.major_code
if (typeof initialMajor === 'string' && initialMajor.trim()) {
  filters.majorCode = initialMajor.trim()
  applied.majorCode = initialMajor.trim()
}
</script>

<template>
  <section class="container match-page">
    <header class="page-head">
      <div>
        <p class="eyebrow">匹配</p>
        <h1>可能合拍的人</h1>
        <p class="lede">按契合度排序；有红线冲突的候选，分数会按规则封顶。</p>
      </div>
      <p v-if="status === 'ready' && !incomplete" class="fine match-count">共 {{ total }} 位候选</p>
    </header>

    <NoticeBar v-if="readOnly" class="read-only-banner" tone="info" title="只读浏览">
      <p>你已在 {{ roomCode }} 寝室中，可以浏览候选与详情，但不能发起新的邀请。</p>
      <RouterLink class="btn btn-small btn-ghost read-only-action" :to="{ name: 'rooms' }">
        查看我的寝室
      </RouterLink>
    </NoticeBar>

    <div class="filter-bar">
      <div class="filter-summary">
        <span class="chip">本学院</span>
        <span class="chip">同性别</span>
        <span class="chip">画像 100%</span>
        <p class="filter-current">
          {{ majorLabel }} · {{ scoreLabel }}
        </p>
        <button
          type="button"
          class="btn btn-small btn-ghost filter-toggle"
          aria-controls="match-filter-form"
          :aria-expanded="filtersOpen"
          @click="filtersOpen = !filtersOpen"
        >
          筛选<span v-if="activeFilterCount" class="filter-badge">{{ activeFilterCount }}</span>
        </button>
      </div>
      <form
        v-show="filtersOpen"
        id="match-filter-form"
        class="filter-row"
        @submit.prevent="applyFilters"
      >
        <div class="field filter-field">
          <label for="match-major-filter">专业</label>
          <CatalogCombobox
            input-id="match-major-filter"
            aria-label="按专业筛选匹配候选"
            :model-value="filters.majorCode"
            :options="majorOptions"
            :disabled="!majorOptions.length"
            placeholder="全部专业（代码 / 名称）"
            empty-text="没有匹配的专业"
            @update:model-value="filters.majorCode = $event"
          />
          <span v-if="!majorOptions.length" class="fine">
            目录暂不可用，显示全部专业。
          </span>
        </div>
        <label class="field filter-field">
          <span>最低契合度</span>
          <select v-model.number="filters.minScore">
            <option :value="0">不限</option>
            <option :value="60">60 以上</option>
            <option :value="70">70 以上</option>
            <option :value="80">80 以上</option>
            <option :value="90">90 以上</option>
          </select>
        </label>
        <div class="filter-actions">
          <button class="btn btn-small btn-primary" type="submit">应用筛选</button>
          <button class="btn btn-small btn-ghost" type="button" @click="resetFilters">重置</button>
        </div>
      </form>
      <NoticeBar v-if="catalog.status === 'error'" tone="error">
        {{ catalog.error }}
        <button type="button" class="btn btn-small btn-ghost" @click="catalog.load(true)">
          重试加载目录
        </button>
      </NoticeBar>
    </div>

    <NoticeBar v-if="securityNotice" tone="info">{{ securityNotice }}</NoticeBar>
    <NoticeBar v-if="loadMoreError" tone="error">{{ loadMoreError }}</NoticeBar>

    <StateBlock v-if="status === 'loading'" status="loading" :rows="3" />
    <StateBlock
      v-else-if="status === 'error'"
      status="error"
      :message="errorMessage"
      @retry="reload"
    />
    <StateBlock
      v-else-if="!matches.length"
      status="empty"
      :title="emptyTitle"
      :message="emptyMessage"
    >
      <RouterLink v-if="incomplete" class="btn btn-primary" :to="{ name: 'onboarding' }">
        去完善画像
      </RouterLink>
      <p v-else class="fine">
        也可以先去
        <RouterLink :to="{ name: 'profile' }">完善画像</RouterLink>
        或
        <RouterLink :to="{ name: 'plaza' }">看看寝室广场</RouterLink>。
      </p>
    </StateBlock>

    <div v-else class="match-stage">
      <ProfileCarousel :items="matches" :shared-tags="myTags" @open="openDetail" />
    </div>

    <div v-if="status === 'ready' && !incomplete && nextPage" class="match-more">
      <button
        class="btn btn-ghost"
        type="button"
        :disabled="loadingMore"
        @click="load(false)"
      >
        {{ loadingMore ? '加载中…' : '加载更多' }}
      </button>
    </div>

    <MatchDetailDialog
      :match="selected"
      :open="dialogOpen"
      @update:open="dialogOpen = $event"
      @blocked="onBlocked"
    />
  </section>
</template>

<style scoped>
.match-page {
  padding-bottom: 48px;
}

.match-count {
  margin: 0;
}

.read-only-banner {
  margin-bottom: 20px;
}

.read-only-action {
  display: inline-flex;
  margin-top: 8px;
}

/* 筛选收成一条：三个固定条件 + 当前条件 + 展开按钮 */
.filter-bar {
  display: grid;
  gap: 12px;
  margin-bottom: 20px;
  padding: 13px 16px;
  border: var(--bd);
  border-radius: 4px;
  background: var(--paper-raised);
  box-shadow: var(--hard-sm);
}

.filter-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.filter-current {
  margin: 0 auto 0 4px;
  color: var(--muted);
  font-size: 12.5px;
}

.filter-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.filter-badge {
  display: inline-grid;
  place-items: center;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  border-radius: 999px;
  background: var(--coral-dark);
  color: var(--paper-raised);
  font-size: 11px;
  line-height: 1;
}

.filter-row {
  align-items: flex-end;
  gap: 12px;
  padding-top: 10px;
  border-top: 1.5px dashed var(--line);
}

.filter-row .field {
  flex: 1 1 200px;
  max-width: 260px;
}

/* 输入框和下拉伸到同一高度，底边就自然对齐 */
.filter-row input,
.filter-row select {
  height: 46px;
  min-height: 46px;
  padding-block: 0;
}

.filter-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: flex-end;
  margin-left: auto;
}

/* 旋转木马要占满整行，破掉 container 的宽度限制。
   减掉滚动条宽度，否则桌面端会多一条横向滚动条。 */
.match-stage {
  width: calc(100vw - var(--shell-scrollbar-w, 0px));
  margin-left: calc(50% - 50vw + var(--shell-scrollbar-w, 0px) / 2);
  padding: 0 clamp(12px, 3vw, 40px);
}

.match-more {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

@media (max-width: 640px) {
  .filter-field,
  .filter-row .field {
    max-width: none;
  }

  .filter-current {
    order: 3;
    flex-basis: 100%;
    margin-left: 0;
  }

  .filter-actions {
    margin-left: 0;
  }

  .filter-actions {
    width: 100%;
  }

  .filter-actions .btn {
    flex: 1;
  }
}
</style>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import NoticeBar from '@/components/common/NoticeBar.vue'
import StateBlock from '@/components/common/StateBlock.vue'
import { useRouter } from 'vue-router'
import DomeGallery from '@/components/plaza/DomeGallery.vue'
import RoomTile from '@/components/rooms/RoomTile.vue'
import RoomDomePreview from '@/components/rooms/RoomDomePreview.vue'
import ApplyRoomDialog from '@/components/connections/ApplyRoomDialog.vue'
import RoomFilters, { type RoomFilterValue } from '@/components/rooms/RoomFilters.vue'
import { loadRoomTagOptions } from '@/components/rooms/tagOptions'
import { roomDetailPath } from '@/components/rooms/roomFormat'
import type { TagOption } from '@/api/profiles'
import {
  fetchRoomSquare,
  roomErrorMessage,
  type RoomSummary,
} from '@/api/rooms'

/**
 * 寝室广场（docs/04 §4.3、docs/05 §7.2）。
 *
 * 只列 `RECRUITING` 且有空位的本学院同性寝室；卡片不出现联系方式，
 * 也没有「加入」按钮——组寝只能走连接确认，申请入口在组寝请求页。
 */
const auth = useAuthStore()
const catalog = useCatalogStore()

function emptyFilters(): RoomFilterValue {
  return { majorCode: '', capacity: null, tags: [] }
}

const filters = ref<RoomFilterValue>(emptyFilters())

/** 窄屏列数要少，瓦片才够宽放下「2/4 人」和标签 */
const narrow = ref(false)
function syncNarrow(): void {
  narrow.value = window.innerWidth < 700
}

const applied = ref<RoomFilterValue>(emptyFilters())

const state = ref<'gate' | 'loading' | 'ready' | 'error'>('loading')
const errorMessage = ref('')
const rooms = ref<RoomSummary[]>([])
/** 少于这个数量就退回卡片网格：一两条内容撑不起一整面墙 */

const router = useRouter()

function goRoom(item: { code: string }): void {
  previewRoom.value = null
  void router.push(roomDetailPath(item.code))
}

/** 点中瓦片先就地翻开看概况，想深入再进详情页 */
const previewRoom = ref<RoomSummary | null>(null)
const applyRoom = ref<RoomSummary | null>(null)
const applySentTo = ref('')

function askApply(room: RoomSummary): void {
  applySentTo.value = ''
  // 先把预览收起，申请弹层才不会被它盖住
  previewRoom.value = null
  applyRoom.value = room
}

function onApplied(): void {
  applySentTo.value = applyRoom.value?.title || '这间寝室'
  applyRoom.value = null
}
const previewOrigin = ref<DOMRect | null>(null)

function onTileClick(room: RoomSummary, event: MouseEvent): void {
  const host = event.currentTarget as HTMLElement | null
  openPreview(room, host ?? undefined)
}

function openPreview(room: RoomSummary, el?: HTMLElement): void {
  previewOrigin.value = el?.getBoundingClientRect() ?? null
  previewRoom.value = room
}
/** 漂流墙一次铺满一屏：整页取回来，翻页只在大数据量时才出现 */
const WALL_PAGE_SIZE = 120
const count = ref(0)
const page = ref(1)
const tagOptions = ref<TagOption[]>([])

const majorOptions = computed(() => {
  const collegeCode = auth.user?.college_code
  return collegeCode ? catalog.majorsFor(collegeCode) : []
})
const college = computed(() => auth.user?.college ?? '')
const pageCount = computed(() => Math.max(1, Math.ceil(count.value / WALL_PAGE_SIZE)))

async function load(pageToLoad = page.value, query = applied.value, append = false): Promise<void> {
  if (!auth.isAuthenticated) {
    // 公开页面进入时静默 refresh 还在跑：先保持加载态，别闪一下「去登录」。
    if (!auth.initialized) {
      state.value = 'loading'
      return
    }
    state.value = 'gate'
    rooms.value = []
    count.value = 0
    return
  }
  if (!append) {
    state.value = 'loading'
  }
  errorMessage.value = ''
  try {
    const data = await fetchRoomSquare({
      major_code: query.majorCode,
      capacity: query.capacity,
      tags: query.tags,
      page: pageToLoad,
      pageSize: WALL_PAGE_SIZE,
    })
    rooms.value = append ? [...rooms.value, ...data.results] : data.results
    count.value = data.count
    page.value = pageToLoad
    state.value = 'ready'
  } catch (error) {
    errorMessage.value = roomErrorMessage(error, '广场没有加载出来，请稍后重试。')
    state.value = 'error'
  }
}

function apply(): void {
  applied.value = { ...filters.value, tags: [...filters.value.tags] }
  void load(1, applied.value)
}

function reset(): void {
  filters.value = emptyFilters()
  applied.value = emptyFilters()
  void load(1, applied.value)
}

/** 触底自动载入下一页（数据量大时才触发，120 条一页） */
const sentinel = ref<HTMLElement | null>(null)
let observer: IntersectionObserver | null = null

function watchSentinel(): void {
  observer?.disconnect()
  const el = sentinel.value
  if (!el || typeof IntersectionObserver === 'undefined') return
  observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((e) => e.isIntersecting)) return
      if (state.value !== 'ready' || page.value >= pageCount.value) return
      void load(page.value + 1, applied.value, true)
    },
    { rootMargin: '400px 0px' },
  )
  observer.observe(el)
}

watch(sentinel, () => nextTick(watchSentinel))
onBeforeUnmount(() => observer?.disconnect())

// 公开路由后台恢复会话；恢复完成后再决定加载还是展示登录引导。
watch(
  () => auth.initialized,
  (initialized) => {
    if (initialized) {
      void load(1)
    }
  },
)

onMounted(() => {
  syncNarrow()
  window.addEventListener('resize', syncNarrow)
  void catalog.load()
  void load(1)
  loadRoomTagOptions()
    .then((options) => {
      tagOptions.value = options
    })
    .catch(() => {
      // 词库加载失败只影响标签筛选，不阻塞广场本身。
      tagOptions.value = []
    })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', syncNarrow)
})
</script>

<template>
  <section class="square">
    <header class="square-head">
      <div>
        <h2 class="square-title">还在招募的寝室</h2>
      </div>
      <p v-if="state === 'ready'" class="fine square-count">
        共 {{ count }} 间
        <template v-if="pageCount > 1"> · 第 {{ page }} / {{ pageCount }} 页</template>
      </p>
    </header>

    <NoticeBar v-if="state === 'gate'" tone="info" title="登录后查看寝室广场">
      广场只展示本学院、同性别、仍在招募的寝室；登录后才能看到编号、成员与标签。
      <div class="gate-actions">
        <RouterLink class="btn btn-primary btn-small" :to="{ name: 'login', query: { redirect: '/plaza' } }">
          去登录
        </RouterLink>
      </div>
    </NoticeBar>

    <template v-else>
      <RoomFilters
        v-model="filters"
        :major-options="majorOptions"
        :college="college"
        :tag-options="tagOptions"
        :busy="state === 'loading'"
        @submit="apply"
        @reset="reset"
      />

      <NoticeBar v-if="catalog.status === 'error'" tone="error">
        {{ catalog.error }}
        <button type="button" class="btn btn-small btn-ghost" @click="catalog.load(true)">
          重试加载目录
        </button>
      </NoticeBar>

      <StateBlock
        v-if="state === 'loading'"
        status="loading"
        title="正在加载寝室…"
        :rows="3"
      />
      <StateBlock
        v-else-if="state === 'error'"
        status="error"
        title="广场没有加载出来"
        :message="errorMessage"
        @retry="load()"
      />
      <div v-else-if="!rooms.length" class="empty">
        <strong>还没有符合条件的寝室</strong>
        <p>
          换一组筛选，或者等同学建寝后再来看看。寝室满员或锁定后会自动从这里消失。
        </p>
        <button type="button" class="btn btn-ghost btn-small" @click="reset">清除筛选</button>
      </div>
      <div v-else class="plaza-dome-wrap">
        <div class="plaza-dome">
          <DomeGallery
          :items="rooms"
          :segments="narrow ? 20 : 28"
          :tile-scale="narrow ? 1.82 : 1.6"
          :start-angle="-38"
          @open="openPreview"
        >
          <template #tile="{ item, index }">
            <article class="dome-tile" :class="`is-${index % 3}`">
              <div class="dome-top">
                <span class="dome-code">#{{ item.code }}</span>
                <span class="dome-seats">{{ item.member_count }} / {{ item.capacity }} 人</span>
              </div>
              <h3 class="dome-title">{{ item.title || '未命名寝室' }}</h3>
              <div class="dome-tags">
                <span v-for="tag in item.tags.slice(0, 2)" :key="tag" class="dome-tag">{{ tag }}</span>
                <span v-if="!item.tags.length" class="dome-tag is-quiet">还没有标签</span>
              </div>
            </article>
          </template>
          </DomeGallery>
        </div>
        <p class="dome-hint">按住拖动可以转动圆顶，滚轮横向滑动也行；点一张卡片在这间寝室停下，再点一次看详情。</p>

        <section class="plaza-list">
          <header class="plaza-list__head">
            <span class="eyebrow">全部寝室</span>
            <p class="fine">同样这些寝室，换个平铺的看：一屏能扫更多间。</p>
          </header>
          <div class="room-grid">
            <button
              v-for="room in rooms"
              :key="room.code"
              type="button"
              class="room-tile-btn"
              @click="onTileClick(room, $event)"
            >
              <RoomTile :room="room" />
            </button>
          </div>
        </section>
      </div>

      <NoticeBar v-if="applySentTo" tone="info" title="申请已发出">
        已把申请发给房主；对方同意后会进入联系方式阶段。
      </NoticeBar>

      <RoomDomePreview
        v-if="previewRoom"
        :room="previewRoom"
        :origin="previewOrigin"
        @close="previewRoom = null"
        @open="goRoom"
        @apply="askApply"
      />

      <ApplyRoomDialog
        :open="Boolean(applyRoom)"
        :room="applyRoom"
        @close="applyRoom = null"
        @sent="onApplied"
      />

      <div
        v-if="state === 'ready' && pageCount > 1"
        ref="sentinel"
        class="square-more"
        aria-live="polite"
      >
        <span class="fine">
          已显示 {{ Math.min(rooms.length, count) }} / {{ count }} 间 ·
          {{ page >= pageCount ? '没有更多了' : '继续下滑自动载入' }}
        </span>
      </div>
    </template>
  </section>
</template>

<style scoped>
/* 漂流墙面板：暖黑底 + 顶部橙光，和匹配页的舞台同一套语言 */


/* 墙上的每一块：整块就是通往寝室详情的链接 */
.wall-tile {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
  width: 100%;
  height: 100%;
  color: inherit;
  text-decoration: none;
  /* 拖动时不希望出现文字被选中的一串蓝 */
  user-select: none;
  -webkit-user-drag: none;
}

.wall-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11px;
  letter-spacing: 0.04em;
}

.wall-code {
  font-family: var(--font-mono, ui-monospace, monospace);
  opacity: 0.66;
}

.wall-seats {
  font-weight: 600;
  white-space: nowrap;
}

.wall-title {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 600;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

.wall-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  font-size: 10.5px;
}

.wall-tag {
  padding: 2px 7px;
  border: 1.5px solid currentColor;
  border-radius: 999px;
  opacity: 0.62;
  white-space: nowrap;
}

.wall-tag.is-quiet {
  opacity: 0.42;
}

/* 窄屏块更小，标签缩一档才塞得下两枚 */
@media (max-width: 640px) {
  .wall-foot {
    font-size: 9.5px;
    gap: 3px;
  }

  .wall-tag {
    padding: 1px 5px;
    border-width: 1px;
  }

  .wall-title {
    font-size: 13.5px;
  }
}

.square {
  display: grid;
  gap: 20px;
}

.square-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.square-head .eyebrow {
  margin: 0 0 6px;
}

.square-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: clamp(24px, 3vw, 32px);
  font-weight: 500;
}

.square-count {
  margin: 0;
  color: var(--muted);
}

.gate-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.square-more {
  padding: 22px 0 6px;
  text-align: center;
}

.pager {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

@media (max-width: 640px) {
  .pager {
    justify-content: space-between;
  }

  .pager .btn {
    min-height: 44px;
  }
}

/* ---------------- 圆顶画廊 ---------------- */

.plaza-masonry {
  margin-top: 18px;
}

.plaza-list {
  display: grid;
  gap: 12px;
  margin-top: 26px;
}

.plaza-list__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.plaza-list__head .fine {
  margin: 0;
}

.room-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(196px, 1fr));
  gap: 14px;
}

.room-tile-btn {
  display: block;
  width: 100%;
  min-width: 0;
  padding: 0;
  border: 0;
  border-radius: 10px;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.room-tile-btn:focus-visible {
  outline: 2px solid var(--ink);
  outline-offset: 3px;
}

@media (max-width: 700px) {
  .room-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
}

.plaza-dome-wrap {
  display: grid;
  gap: 10px;
}

.plaza-dome {
  height: clamp(440px, 62vh, 640px);
  overflow: hidden;
  border-radius: 20px;
  background: #150e06;
}

.dome-hint {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
}

/* 球面上的一块：内容由调用方给，这里只管排版 */
.dome-tile.is-1 {
  border-color: #2c2318;
  background: #3a2f22;
  color: #f7ead6;
}

.dome-tile.is-1 .dome-code,
.dome-tile.is-1 .dome-top {
  color: #c8b294;
}

.dome-tile.is-1 .dome-tag {
  border-color: #6b563c;
  color: #ecdcbf;
}

.dome-tile.is-2 {
  border-color: #2c2318;
  background: var(--coral);
  color: #2a1a05;
}

.dome-tile.is-2 .dome-code,
.dome-tile.is-2 .dome-top {
  color: #5a3a0a;
}

.dome-tile.is-2 .dome-tag {
  border-color: #8a5209;
  color: #3d2503;
}

.dome-tile {
  display: flex;
  flex-direction: column;
  gap: 6px;
  height: 100%;
  padding: 10px 11px;
  border: 1.5px solid var(--ink);
  border-radius: 9px;
  background: var(--paper-raised);
  color: var(--ink);
}

.dome-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  color: var(--muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
}

.dome-code {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dome-seats {
  flex: none;
}

.dome-title {
  display: -webkit-box;
  overflow: hidden;
  font-size: 13px;
  font-weight: 700;
  line-height: 1.25;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.dome-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: auto;
}

.dome-tag {
  padding: 1px 6px;
  border: 1px solid var(--line-strong);
  border-radius: 3px;
  color: var(--ink-soft);
  font-size: 10px;
  line-height: 1.6;
  white-space: nowrap;
}

.dome-tag.is-quiet {
  border-style: dashed;
  color: var(--muted);
}

/* 窄屏：列数减到 20（瓦片更宽），房号省掉，人数和第一个标签留着 */
@media (max-width: 700px) {
  .dome-tile {
    gap: 2px;
    padding: 6px 7px;
    border-radius: 8px;
  }

  .dome-code {
    display: none;
  }

  .dome-top {
    font-size: 9px;
  }

  .dome-seats {
    font-size: 9px;
    font-weight: 700;
  }

  .dome-title {
    font-size: 11px;
    line-height: 1.2;
    -webkit-line-clamp: 2;
  }

  .dome-tags {
    display: flex;
    flex-wrap: nowrap;
    gap: 3px;
    overflow: hidden;
  }

  .dome-tag {
    padding: 0 4px;
    border-width: 1px;
    font-size: 9px;
    line-height: 1.5;
  }

  .dome-tag:nth-child(n + 2) {
    display: none;
  }
}
</style>

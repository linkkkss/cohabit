<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import NoticeBar from '@/components/common/NoticeBar.vue'
import StateBlock from '@/components/common/StateBlock.vue'
import { useRouter } from 'vue-router'
import DomeGallery from '@/components/plaza/DomeGallery.vue'
import RoomCard from '@/components/rooms/RoomCard.vue'
import RoomDomePreview from '@/components/rooms/RoomDomePreview.vue'
import RoomFilters, { type RoomFilterValue } from '@/components/rooms/RoomFilters.vue'
import { loadRoomTagOptions } from '@/components/rooms/tagOptions'
import { roomDetailPath } from '@/components/rooms/roomFormat'
import type { TagOption } from '@/api/profiles'
import {
  fetchRoomSquare,
  roomErrorMessage,
  roomSeatsText,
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
const applied = ref<RoomFilterValue>(emptyFilters())

const state = ref<'gate' | 'loading' | 'ready' | 'error'>('loading')
const errorMessage = ref('')
const rooms = ref<RoomSummary[]>([])
/** 少于这个数量就退回卡片网格：一两条内容撑不起一整面墙 */
const WALL_MIN_ROOMS = 4

const router = useRouter()

function goRoom(item: { code: string }): void {
  previewRoom.value = null
  void router.push(roomDetailPath(item.code))
}

/** 点中瓦片先就地翻开看概况，想深入再进详情页 */
const previewRoom = ref<RoomSummary | null>(null)
const previewOrigin = ref<DOMRect | null>(null)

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

async function load(pageToLoad = page.value, query = applied.value): Promise<void> {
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
  state.value = 'loading'
  errorMessage.value = ''
  try {
    const data = await fetchRoomSquare({
      major_code: query.majorCode,
      capacity: query.capacity,
      tags: query.tags,
      page: pageToLoad,
      pageSize: WALL_PAGE_SIZE,
    })
    rooms.value = data.results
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

function goPage(target: number): void {
  if (target < 1 || target > pageCount.value) {
    return
  }
  void load(target)
}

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
      <div v-else-if="rooms.length >= WALL_MIN_ROOMS" class="plaza-dome-wrap">
        <div class="plaza-dome">
          <DomeGallery
            :items="rooms"
            :fit="0.8"
            :min-radius="900"
            :max-vertical-rotation-deg="20"
            :segments="28"
            :drag-dampening="3"
            :tile-scale="1.74"
            overlay-blur-color="#150e06"
            @open="openPreview"
          >
            <template #tile="{ item: room, x, y }">
              <span class="dome-tile" :class="`is-${Math.abs(x * 3 + y * 5) % 3}`">
                <span class="dome-top">
                  <span class="dome-code">#{{ room.code }}</span>
                  <span class="dome-seats">{{ roomSeatsText(room) }}</span>
                </span>
                <span class="dome-title">{{ room.title || '未命名寝室' }}</span>
                <span class="dome-tags">
                  <span v-for="tag in room.tags.slice(0, 2)" :key="tag" class="dome-tag">
                    {{ tag }}
                  </span>
                  <span v-if="!room.tags.length" class="dome-tag is-quiet">还没有标签</span>
                </span>
              </span>
            </template>
          </DomeGallery>
        </div>
        <p class="dome-hint">按住拖动可以转动圆顶，滚轮横向滑动也行；点一张卡片进寝室详情。</p>
      </div>
      <div v-else class="room-grid">
        <RoomCard v-for="room in rooms" :key="room.code" :room="room" />
      </div>

      <RoomDomePreview
        v-if="previewRoom"
        :room="previewRoom"
        :origin="previewOrigin"
        @close="previewRoom = null"
        @open="goRoom"
      />

      <nav v-if="state === 'ready' && pageCount > 1" class="pager" aria-label="分页">
        <button
          type="button"
          class="btn btn-ghost btn-small"
          :disabled="page <= 1"
          @click="goPage(page - 1)"
        >
          上一页
        </button>
        <span class="fine">第 {{ page }} / {{ pageCount }} 页</span>
        <button
          type="button"
          class="btn btn-ghost btn-small"
          :disabled="page >= pageCount"
          @click="goPage(page + 1)"
        >
          下一页
        </button>
      </nav>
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

/* 窄屏一块只有 ~70px 宽：只留标题，其余细节点进详情看 */
@media (max-width: 640px) {
  .dome-tile {
    gap: 3px;
    padding: 5px 6px;
    border-radius: 7px;
  }

  .dome-top,
  .dome-tags {
    display: none;
  }

  .dome-title {
    font-size: 10px;
    line-height: 1.2;
    -webkit-line-clamp: 3;
  }
}
</style>

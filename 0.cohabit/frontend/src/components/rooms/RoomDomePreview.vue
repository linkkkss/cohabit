<script setup lang="ts">
/**
 * 广场圆顶里点中一张寝室卡片后的「就地翻盖」。
 *
 * 不做整页跳转：卡片从原来那块瓦片的位置长到屏幕中央，翻到背面show概况，
 * 想深入再从背面进详情页。动画分两段——先做位置/尺寸的补间（FLIP），
 * 落地后再交给 FlipCard 的弹簧翻面，避免「一边飞一边翻」看着晕。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import FlipCard from '@/components/fx/FlipCard.vue'
import { roomSeatsText, roomStatusLabel, type RoomSummary } from '@/api/rooms'

const props = defineProps<{
  room: RoomSummary
  /** 被点中那块瓦片的屏幕位置，用来算起始补间 */
  origin?: DOMRect | null
}>()

const emit = defineEmits<{
  close: []
  open: [room: RoomSummary]
  apply: [room: RoomSummary]
}>()

const cardRef = ref<HTMLElement | null>(null)
const entered = ref(false)
const leaving = ref(false)
const flipped = ref(false)

const width = computed(() => Math.min(360, Math.round(window.innerWidth * 0.88)))
const height = computed(() => Math.min(452, Math.round(window.innerHeight * 0.64)))

const startStyle = ref<Record<string, string>>({})

let timers: number[] = []
function later(fn: () => void, ms: number): void {
  timers.push(window.setTimeout(fn, ms))
}

onMounted(async () => {
  await nextTick()
  const el = cardRef.value
  const o = props.origin
  if (el && o && o.width > 0) {
    const box = el.getBoundingClientRect()
    const sx = o.width / box.width
    const sy = o.height / box.height
    const dx = o.left + o.width / 2 - (box.left + box.width / 2)
    const dy = o.top + o.height / 2 - (box.top + box.height / 2)
    startStyle.value = {
      '--pv-dx': `${dx}px`,
      '--pv-dy': `${dy}px`,
      '--pv-scale': `${Math.max(0.18, Math.min(sx, sy))}`,
    }
  }

  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      entered.value = true
      // 边长大边翻开：补间还没走完就起翻，两个动作叠在一起
      later(() => (flipped.value = true), 60)
    })
  })

  window.addEventListener('keydown', onKey)
})

onBeforeUnmount(() => {
  timers.forEach((id) => window.clearTimeout(id))
  timers = []
  window.removeEventListener('keydown', onKey)
})

function onKey(event: KeyboardEvent): void {
  if (event.key === 'Escape') requestClose()
}

function syncFlip(value: boolean): void {
  flipped.value = value
}

function requestClose(): void {
  if (leaving.value) return
  leaving.value = true
  flipped.value = false
  // 回翻和缩小同样叠着走，收起来更利落
  later(() => {
    entered.value = false
    later(() => emit('close'), 300)
  }, 170)
}

function openDetail(): void {
  emit('open', props.room)
}
</script>

<template>
  <Teleport to="body">
    <div
      class="pv"
      :class="{ 'is-in': entered, 'is-out': leaving }"
      role="dialog"
      aria-modal="true"
      :aria-label="`${room.title || '未命名寝室'} 的概况`"
      @click.self="requestClose"
    >
      <div ref="cardRef" class="pv-card" :style="{ ...startStyle, '--pv-w': `${width}px` }">
        <FlipCard
          :width="width"
          :height="height"
          :radius="18"
          background="var(--paper-raised)"
          color="var(--ink)"
          :flipped="flipped"
          :shadow="false"
          :tilt-max="4"
          :glare-opacity="0.1"
          :hover-scale="1"
          :perspective="900"
          aria-label="寝室卡片，点击翻面"
          @flip-change="syncFlip"
        >
          <template #front>
            <div class="pv-front">
              <div class="pv-front-top">
                <span class="pv-code">#{{ room.code }}</span>
                <span class="pv-seats">{{ roomSeatsText(room) }}</span>
              </div>
              <div class="pv-front-body">
                <h3 class="pv-title">{{ room.title || '未命名寝室' }}</h3>
                <p class="pv-front-meta">
                  {{ room.college || '未填写' }}
                  <span v-if="room.major"> · {{ room.major }}</span>
                  <span v-if="room.owner?.nickname"> · 房主 {{ room.owner.nickname }}</span>
                </p>
                <div class="pv-tags">
                  <span v-for="tag in room.tags.slice(0, 4)" :key="tag" class="pv-tag">{{ tag }}</span>
                  <span v-if="!room.tags.length" class="pv-tag is-quiet">还没有标签</span>
                </div>
              </div>
              <p class="pv-hint">点一下翻开，看这间寝室的概况</p>
            </div>
          </template>

          <template #back>
            <div class="pv-back">
              <header class="pv-back-head">
                <p class="pv-back-code">#{{ room.code }}</p>
                <h3 class="pv-back-title">{{ room.title || '未命名寝室' }}</h3>
                <p class="pv-back-status">
                  <span class="pv-chip">{{ roomStatusLabel(room.status) }}</span>
                  <span>{{ roomSeatsText(room) }}</span>
                </p>
              </header>

              <dl class="pv-rows">
                <div>
                  <dt>学院</dt>
                  <dd>{{ room.college || '未填写' }}</dd>
                </div>
                <div>
                  <dt>专业</dt>
                  <dd>{{ room.major || '不限' }}</dd>
                </div>
                <div>
                  <dt>房主</dt>
                  <dd>{{ room.owner?.nickname || '未知' }}</dd>
                </div>
                <div>
                  <dt>成员</dt>
                  <dd class="pv-members">
                    <span
                      v-for="member in room.member_preview.slice(0, 4)"
                      :key="member.uid"
                      class="pv-member"
                    >
                      <span class="pv-member-avatar">{{ member.nickname.slice(0, 1) }}</span>
                      {{ member.nickname }}
                    </span>
                    <span v-if="!room.member_preview.length" class="fine">还没有成员</span>
                  </dd>
                </div>
                <div>
                  <dt>标签</dt>
                  <dd>
                    <span v-for="tag in room.tags" :key="tag" class="pv-tag is-small">{{ tag }}</span>
                    <span v-if="!room.tags.length" class="fine">还没有标签</span>
                  </dd>
                </div>
              </dl>

              <p class="pv-note">
                广场只展示概况；成员与联系方式要进详情页才看得到。
                <template v-if="room.can_apply">点「申请加入」直接把请求发给房主。</template>
              </p>

              <div class="pv-actions">
                <button
                  v-if="room.can_apply"
                  type="button"
                  class="btn btn-primary btn-small"
                  @click.stop="emit('apply', room)"
                >
                  申请加入
                </button>
                <button
                  type="button"
                  class="btn btn-small"
                  :class="room.can_apply ? 'btn-ghost' : 'btn-primary'"
                  @click.stop="openDetail"
                >
                  进入寝室详情
                </button>
                <button type="button" class="btn btn-ghost btn-small" @click.stop="requestClose">
                  收起
                </button>
              </div>
            </div>
          </template>
        </FlipCard>

        <button type="button" class="pv-close" aria-label="关闭" @click.stop="requestClose">×</button>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.pv {
  position: fixed;
  z-index: 70;
  inset: 0;
  display: grid;
  padding: 24px;
  place-items: center;
  background: rgba(18, 12, 6, 0);
  backdrop-filter: blur(0);
  transition:
    background 240ms ease,
    backdrop-filter 240ms ease;
}

.pv.is-in {
  background: rgba(18, 12, 6, 0.62);
  backdrop-filter: blur(4px);
}

.pv-card {
  position: relative;
  width: var(--pv-w);
  opacity: 0;
  transform: translate(var(--pv-dx, 0), var(--pv-dy, 0)) scale(var(--pv-scale, 0.4));
  transition:
    transform 460ms cubic-bezier(0.3, 0.9, 0.32, 1),
    opacity 220ms ease;
}

.pv.is-in .pv-card {
  opacity: 1;
  transform: none;
}

.pv.is-out .pv-card {
  opacity: 0;
  transform: translate(var(--pv-dx, 0), var(--pv-dy, 0)) scale(var(--pv-scale, 0.4));
  transition:
    transform 320ms cubic-bezier(0.4, 0, 1, 1),
    opacity 260ms ease;
}

/* 描边要跟着面一起转，所以挂在两面上而不是外壳上 —— 否则翻到一半会看到
   一个不动的方框框住一张正在旋转的卡片 */
:deep(.flip-card) {
  border-radius: 18px;
}

/* 描边和投影都跟着面走：挂在外壳上会留下一块不动的方形影子，
   卡片转到一半时像个框框在前面 */
:deep(.flip-card__face) {
  border: 2px solid var(--ink);
  border-radius: 18px;
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.32);
}

.pv-close {
  position: absolute;
  top: -14px;
  right: -14px;
  width: 34px;
  height: 34px;
  border: 2px solid var(--ink);
  border-radius: 999px;
  background: var(--paper-raised);
  box-shadow: 3px 3px 0 var(--ink);
  color: var(--ink);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.pv-close:hover {
  transform: translate(-1px, -1px);
}

.pv-front,
.pv-back {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 22px 22px 20px;
}

.pv-front {
  gap: 14px;
}

.pv-front-body {
  display: grid;
  gap: 12px;
  margin: auto 0;
}

.pv-front-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  color: var(--muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.pv-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 26px;
  font-weight: 700;
  line-height: 1.2;
}

.pv-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.pv-tag {
  padding: 2px 8px;
  border: 1.5px solid var(--line-strong);
  border-radius: 4px;
  color: var(--ink-soft);
  font-size: 12px;
  line-height: 1.6;
}

.pv-tag.is-small {
  margin-right: 6px;
  font-size: 11.5px;
}

.pv-tag.is-quiet {
  border-style: dashed;
  color: var(--muted);
}

.pv-front-meta {
  margin: 0;
  color: var(--ink-soft);
  font-size: 12.5px;
}

.pv-hint {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
}

.pv-back {
  gap: 14px;
  overflow-y: auto;
}

.pv-back-head {
  display: grid;
  gap: 6px;
}

.pv-back-code {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.pv-back-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
}

.pv-back-status {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
}

.pv-chip {
  padding: 1px 8px;
  border: 1.5px solid var(--ink);
  border-radius: 4px;
  color: var(--ink);
  font-weight: 600;
}

.pv-rows {
  display: grid;
  gap: 8px;
  margin: 0;
  padding-top: 12px;
  border-top: 1.5px solid var(--line);
}

.pv-rows > div {
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr);
  gap: 10px;
}

.pv-rows dt {
  color: var(--muted);
  font-size: 12px;
}

.pv-rows dd {
  margin: 0;
  font-size: 13px;
}

.pv-members {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pv-member {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
}

.pv-member-avatar {
  display: inline-grid;
  width: 22px;
  height: 22px;
  place-items: center;
  border: 1.5px solid var(--ink);
  border-radius: 999px;
  background: var(--coral-soft);
  font-size: 11px;
  font-weight: 700;
}

.pv-note {
  margin: 0;
  padding: 8px 10px;
  border-left: 3px solid var(--coral);
  background: var(--paper-deep);
  color: var(--ink-soft);
  font-size: 12px;
  line-height: 1.6;
}

.pv-actions {
  display: flex;
  gap: 8px;
  margin-top: auto;
  padding-top: 6px;
}

@media (max-width: 640px) {
  .pv {
    padding: 16px;
  }

  .pv-front,
  .pv-back {
    padding: 18px 16px 16px;
  }

  .pv-title {
    font-size: 22px;
  }
}
</style>

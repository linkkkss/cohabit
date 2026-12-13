<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Lanyard from '@/components/fx/Lanyard.vue'
import type { RoomMember } from '@/api/rooms'
import { formatDate } from '@/components/rooms/roomFormat'

/**
 * 成员吊牌：一张挂在织带上的工牌，正面是成员，翻过来是加入信息。
 * 寝室人多时用上面的头像条切换，吊牌本身只画当前选中的人——
 * 一个 WebGL 上下文比给每个人各起一个便宜得多。
 */
const props = withDefaults(
  defineProps<{
    members: RoomMember[]
    currentUid: string
    activeUid?: string
  }>(),
  { currentUid: '', activeUid: '' },
)

const emit = defineEmits<{ (event: 'update:activeUid', uid: string): void }>()

const innerUid = ref(props.activeUid || props.members[0]?.uid || '')
const activeUid = computed({
  get: () => props.activeUid || innerUid.value,
  set: (uid: string) => {
    innerUid.value = uid
    emit('update:activeUid', uid)
  },
})
const active = computed<RoomMember | null>(
  () => props.members.find((m) => m.uid === activeUid.value) ?? props.members[0] ?? null,
)

watch(
  () => props.members.map((m) => m.uid).join(','),
  () => {
    if (!props.members.some((m) => m.uid === activeUid.value)) {
      activeUid.value = props.members[0]?.uid ?? ''
    }
  },
)

const INK = '#1b1208'
const INK_SOFT = 'rgba(27, 18, 8, 0.72)'
const PAPER = '#fdf6e9'
const CORAL = '#ff8a00'
const SERIF = "'Noto Serif SC', 'Songti SC', Georgia, serif"
const SANS = "'Inter', 'Noto Sans SC', system-ui, -apple-system, sans-serif"

const FRONT_W = 1024
const FRONT_H = 1440

function roundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
): void {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function paintBase(ctx: CanvasRenderingContext2D): void {
  ctx.fillStyle = PAPER
  ctx.fillRect(0, 0, FRONT_W, FRONT_H)
  ctx.strokeStyle = 'rgba(43, 27, 8, 0.055)'
  ctx.lineWidth = 1
  for (let x = 64; x < FRONT_W; x += 64) {
    ctx.beginPath()
    ctx.moveTo(x + 0.5, 0)
    ctx.lineTo(x + 0.5, FRONT_H)
    ctx.stroke()
  }
  for (let y = 64; y < FRONT_H; y += 64) {
    ctx.beginPath()
    ctx.moveTo(0, y + 0.5)
    ctx.lineTo(FRONT_W, y + 0.5)
    ctx.stroke()
  }
}

function paintFront(member: RoomMember): string {
  const canvas = document.createElement('canvas')
  canvas.width = FRONT_W
  canvas.height = FRONT_H
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  paintBase(ctx)

  ctx.fillStyle = INK_SOFT
  ctx.font = `600 26px ${SANS}`
  ctx.textAlign = 'left'
  ctx.fillText('COHABIT', 84, 120)
  ctx.fillText('·', 214, 120)
  ctx.font = `500 26px ${SANS}`
  ctx.fillText('寝室成员', 244, 120)

  // 头像圈
  ctx.beginPath()
  ctx.arc(FRONT_W / 2, 512, 190, 0, Math.PI * 2)
  ctx.fillStyle = 'rgba(255, 138, 0, 0.16)'
  ctx.fill()
  ctx.lineWidth = 6
  ctx.strokeStyle = INK
  ctx.stroke()

  ctx.fillStyle = INK
  ctx.font = `700 196px ${SERIF}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(member.nickname.slice(0, 1), FRONT_W / 2, 524)
  ctx.textBaseline = 'alphabetic'

  ctx.font = `700 92px ${SERIF}`
  ctx.fillText(member.nickname, FRONT_W / 2, 862)

  // 身份徽标
  const isOwner = member.role === 'OWNER'
  const label = isOwner ? '房主' : '成员'
  ctx.font = `600 34px ${SANS}`
  const labelWidth = ctx.measureText(label).width + 64
  const chipX = FRONT_W / 2 - labelWidth / 2
  roundRect(ctx, chipX, 916, labelWidth, 66, 33)
  if (isOwner) {
    ctx.fillStyle = INK
    ctx.fill()
    ctx.fillStyle = PAPER
  } else {
    ctx.lineWidth = 3
    ctx.strokeStyle = INK
    ctx.stroke()
    ctx.fillStyle = INK
  }
  ctx.fillText(label, FRONT_W / 2, 962)

  ctx.fillStyle = INK_SOFT
  ctx.font = `500 30px ${SANS}`
  ctx.fillText(`加入于 ${formatDate(member.created_at)}`, FRONT_W / 2, 1080)

  ctx.strokeStyle = 'rgba(43, 27, 8, 0.18)'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.moveTo(120, 1180)
  ctx.lineTo(FRONT_W - 120, 1180)
  ctx.stroke()

  ctx.fillStyle = CORAL
  ctx.font = `600 28px ${SANS}`
  ctx.fillText('拖动可以甩起来 · 点一下翻面', FRONT_W / 2, 1250)

  ctx.fillStyle = 'rgba(43, 27, 8, 0.4)'
  ctx.font = `500 24px ${SANS}`
  ctx.fillText('COHABIT · 寝投意合', FRONT_W / 2, 1330)

  return canvas.toDataURL('image/png')
}

function paintBack(member: RoomMember): string {
  const canvas = document.createElement('canvas')
  canvas.width = FRONT_W
  canvas.height = FRONT_H
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  paintBase(ctx)

  ctx.fillStyle = INK_SOFT
  ctx.font = `600 26px ${SANS}`
  ctx.textAlign = 'left'
  ctx.fillText('MEMBER CARD', 84, 120)

  ctx.fillStyle = INK
  ctx.font = `700 108px ${SERIF}`
  ctx.fillText('成员卡', 84, 320)

  const rows: Array<[string, string]> = [
    ['昵称', member.nickname],
    ['身份', member.role === 'OWNER' ? '房主' : '成员'],
    ['状态', member.status === 'ACTIVE' ? '在寝' : member.status],
    ['加入时间', formatDate(member.created_at)],
  ]
  let y = 470
  for (const [key, value] of rows) {
    ctx.fillStyle = INK_SOFT
    ctx.font = `500 28px ${SANS}`
    ctx.fillText(key, 84, y)
    ctx.fillStyle = INK
    ctx.font = `600 34px ${SANS}`
    ctx.fillText(value, 320, y)
    ctx.strokeStyle = 'rgba(43, 27, 8, 0.12)'
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(84, y + 34)
    ctx.lineTo(FRONT_W - 84, y + 34)
    ctx.stroke()
    y += 116
  }

  roundRect(ctx, 84, 1010, FRONT_W - 168, 190, 18)
  ctx.fillStyle = 'rgba(255, 138, 0, 0.12)'
  ctx.fill()
  ctx.strokeStyle = INK
  ctx.lineWidth = 3
  ctx.stroke()
  ctx.fillStyle = INK
  ctx.font = `600 30px ${SANS}`
  ctx.fillText('这张牌上的信息只有寝室成员可见。', 120, 1082)
  ctx.fillStyle = INK_SOFT
  ctx.font = `500 26px ${SANS}`
  ctx.fillText('遇到骚扰可以举报或拉黑，不会惊动对方。', 120, 1136)

  ctx.fillStyle = 'rgba(43, 27, 8, 0.4)'
  ctx.font = `500 24px ${SANS}`
  ctx.fillText('COHABIT · 寝投意合', 84, 1330)

  return canvas.toDataURL('image/png')
}

// 先画一次，避免首帧是空白牌
const faces = ref({ front: '', back: '' })
watch(
  active,
  (member) => {
    if (!member) return
    faces.value = { front: paintFront(member), back: paintBack(member) }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  faces.value = { front: '', back: '' }
})
</script>

<template>
  <div class="member-lanyard">
    <div v-if="members.length > 1" class="member-lanyard__switch" role="tablist" aria-label="选择成员">
      <button
        v-for="member in members"
        :key="member.uid"
        type="button"
        role="tab"
        class="member-chip"
        :class="{ 'is-active': member.uid === active?.uid }"
        :aria-selected="member.uid === active?.uid"
        @click="activeUid = member.uid"
      >
        <span class="member-chip__avatar">{{ member.nickname.slice(0, 1) }}</span>
        <span class="member-chip__name">{{ member.nickname }}</span>
        <span v-if="member.role === 'OWNER'" class="member-chip__role">房主</span>
      </button>
    </div>

    <div class="member-lanyard__stage">
      <Lanyard
        v-if="faces.front"
        :front-image="faces.front"
        :back-image="faces.back"
        :label="`${active?.nickname ?? '成员'}的寝室吊牌`"
        card-color="#fdf6e9"
        finish="matte"
        :size="0.84"
        :strap-length="0.22"
        strap-color="#2b1b08"
        metal="graphite"
        :corner-radius="0.26"
        :breeze="0.35"
        :damping="0.62"
      />
      <p v-else class="fine">这间寝室还没有成员。</p>
    </div>
  </div>
</template>

<style scoped>
.member-lanyard {
  display: grid;
  gap: 12px;
}

.member-lanyard__switch {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.member-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px 6px 6px;
  border: 2px solid var(--line);
  border-radius: 999px;
  background: var(--paper-raised);
  color: var(--ink-soft);
  font-size: 13px;
  cursor: pointer;
}

.member-chip:hover {
  border-color: var(--ink);
  color: var(--ink);
}

.member-chip.is-active {
  border-color: var(--ink);
  background: var(--ink);
  color: var(--paper-raised);
}

.member-chip__avatar {
  display: inline-grid;
  width: 26px;
  height: 26px;
  place-items: center;
  border: 2px solid currentColor;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}

.member-chip__role {
  font-size: 11px;
  opacity: 0.7;
}

.member-lanyard__stage {
  position: relative;
  height: 560px;
  border: 2px solid var(--line);
  border-radius: 16px;
  background:
    radial-gradient(120% 90% at 50% 0%, rgba(255, 138, 0, 0.1), transparent 62%),
    var(--paper-deep);
  overflow: hidden;
}

@media (max-width: 640px) {
  .member-lanyard__stage {
    height: 500px;
  }
}
</style>

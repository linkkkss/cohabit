<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

/**
 * React Bits <Folder /> 的 Vue 版（flap / book 两种开合，solid / matte / glass 三种材质）。
 *
 * 原版用 WebGL 做玻璃折射、用弹簧积分器驱动每张纸；这里改成纯 CSS 3D：
 * 前盖绕底边绕 X 轴翻起，纸从里面抬出来，过渡用带一点回弹的贝塞尔曲线。
 * 保留的行为：点一下开合、悬停时纸会被“勾”出来一点、点纸触发 itemClick、
 * Esc / 点外面收起、进视口时纸先落下再合盖。
 */
type FolderItem =
  | string
  | { title?: string; description?: string; image?: string; alt?: string }

const props = withDefaults(
  defineProps<{
    items?: FolderItem[]
    label?: string
    /** flap：立着、前盖往下翻；book：平放、封面像书一样掀开 */
    mode?: 'flap' | 'book'
    /** solid：实色；matte：哑光；glass：半透明（此处用 backdrop-filter 近似） */
    variant?: 'solid' | 'glass' | 'matte'
    /** 文件夹主色 */
    color?: string
    /** 纸张颜色 */
    paperColor?: string
    tabPosition?: 'left' | 'center' | 'right'
    /** 打开后纸的排布：spread 扇形、stack 叠放、row 一字排开 */
    layout?: 'spread' | 'stack' | 'row'
    /** 整体缩放 */
    size?: number
    openOn?: 'click' | 'hover'
    /** 受控开合；不传则自己管 */
    open?: boolean
    defaultOpen?: boolean
    peek?: boolean
    tilt?: number
    speed?: number
    intro?: boolean
    draggable?: boolean
    focus?: number
    scatter?: boolean
  }>(),
  {
    items: () => [],
    label: '',
    mode: 'flap',
    variant: 'solid',
    color: '#ff8a00',
    paperColor: '#fffaf1',
    tabPosition: 'right',
    layout: 'spread',
    size: 1,
    openOn: 'click',
    open: undefined,
    defaultOpen: false,
    peek: true,
    tilt: 0.5,
    speed: 1,
    intro: true,
    draggable: false,
    focus: -1,
    scatter: true,
  },
)

const emit = defineEmits<{
  (event: 'update:open', value: boolean): void
  (event: 'openChange', value: boolean): void
  (event: 'itemClick', item: FolderItem, index: number): void
}>()

const MAX_ITEMS = 6
const root = ref<HTMLElement | null>(null)
const innerOpen = ref(props.defaultOpen)
const hovered = ref(false)
const hoveredItem = ref(-1)
const tiltX = ref(0)
const tiltY = ref(0)
const appear = ref(props.intro ? 0 : 1)

const isControlled = computed(() => props.open !== undefined)
const isOpen = computed(() => (isControlled.value ? Boolean(props.open) : innerOpen.value))
const book = computed(() => props.mode === 'book')

const scale = computed(() => Math.max(0.5, Number(props.size) || 1))
const width = computed(() => (book.value ? 180 : 224) * scale.value)
const height = computed(() => (book.value ? 232 : 176) * scale.value)
const tabHeight = computed(() => 20 * scale.value)
const radius = computed(() => 12 * scale.value)
const docWidth = computed(() => (book.value ? width.value * 0.8 : width.value * 0.54))
const docHeight = computed(() => docWidth.value * (book.value ? 1.28 : 1.22))
const totalHeight = computed(() => tabHeight.value + height.value)

const entries = computed(() => (props.items ?? []).slice(0, MAX_ITEMS))
const count = computed(() => entries.value.length)

/** 标签宽度决定 tab 的宽度；先给个按字数的估值，挂载后再量真实宽度 */
const tabWidth = ref(0)
const labelEl = ref<HTMLElement | null>(null)

function measureLabel(): void {
  if (!labelEl.value) {
    tabWidth.value = 0
    return
  }
  tabWidth.value = labelEl.value.offsetWidth + 14 * scale.value
}

const tabBox = computed(() => {
  const w = width.value
  const shoulder = tabHeight.value * 0.75
  const fallback = w * 0.34
  const wanted = props.label ? tabWidth.value || fallback : fallback
  const max = Math.max(w * 0.3, w - radius.value * 2 - shoulder * 2 - 10 * scale.value)
  const tabW = Math.min(Math.max(wanted, Math.min(w * 0.3, max)), max)
  const left =
    props.tabPosition === 'left'
      ? radius.value + 5 * scale.value + shoulder
      : props.tabPosition === 'center'
        ? (w - tabW) / 2
        : w - radius.value - 5 * scale.value - shoulder - tabW
  return { x: left, width: tabW, shoulder }
})

const rootVars = computed(() => ({
  '--fx-w': `${width.value}px`,
  '--fx-h': `${height.value}px`,
  '--fx-tab-h': `${tabHeight.value}px`,
  '--fx-r': `${radius.value}px`,
  '--fx-doc-w': `${docWidth.value}px`,
  '--fx-doc-h': `${docHeight.value}px`,
  '--fx-scale': String(scale.value),
  '--fx-color': props.color,
  '--fx-paper': props.paperColor,
  '--fx-speed': String(1 / Math.max(0.4, props.speed)),
  opacity: appear.value,
  transform: `translateY(${(1 - appear.value) * 12}px)`,
}))

const stageStyle = computed(() => ({
  perspective: `${Math.round(Math.max(width.value, height.value) * 5)}px`,
  perspectiveOrigin: `${width.value / 2}px ${totalHeight.value / 2}px`,
}))

const deskStyle = computed(() => ({
  transform: `rotateX(${tiltX.value.toFixed(2)}deg) rotateY(${tiltY.value.toFixed(2)}deg)`,
}))

/** 每张纸被拖走后的偏移（index → 位移/旋转/层级） */
const offsets = reactive<Record<number, { x: number; y: number; r: number; z: number }>>({})
let dragState: { index: number; startX: number; startY: number; baseX: number; baseY: number; moved: boolean } | null = null
let topZ = 100
const draggingIndex = ref(-1)

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value))
}

/** 散落角度/位移用固定表，保证每次打开位置一致（像被人随手摊在桌上） */
const SCATTER = [
  { dx: -0.32, dy: -0.16, r: -9 },
  { dx: -0.16, dy: -0.26, r: -3 },
  { dx: 0.02, dy: -0.2, r: 2 },
  { dx: 0.2, dy: -0.27, r: 6 },
  { dx: 0.33, dy: -0.14, r: 10 },
  { dx: 0.1, dy: -0.1, r: -5 },
]

function onPagePointerDown(event: PointerEvent, index: number): void {
  if (!props.draggable || event.button !== 0) return
  const current = offsets[index] ?? { x: 0, y: 0, r: 0, z: 0 }
  draggingIndex.value = index
  dragState = {
    index,
    startX: event.clientX,
    startY: event.clientY,
    baseX: current.x,
    baseY: current.y,
    moved: false,
  }
  ;(event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId)
}

function onPagePointerMove(event: PointerEvent): void {
  if (!dragState) return
  const dx = event.clientX - dragState.startX
  const dy = event.clientY - dragState.startY
  if (!dragState.moved && Math.hypot(dx, dy) > 4) dragState.moved = true
  if (!dragState.moved) return
  const limitX = width.value * 1.1
  const limitY = height.value * 0.9
  const next = {
    x: clamp(dragState.baseX + dx, -limitX, limitX),
    y: clamp(dragState.baseY + dy, -limitY, limitY),
    r: clamp(dx * 0.04, -12, 12),
    z: ++topZ,
  }
  offsets[dragState.index] = next
}

function onPagePointerUp(): void {
  if (!dragState) return
  const moved = dragState.moved
  dragState = null
  draggingIndex.value = -1
  if (moved) suppressClick = true
}

let suppressClick = false

/** 每张纸的落点：合着时塞在袋里，打开时按 layout 散开 */
function pageStyle(index: number): Record<string, string> {
  const open = isOpen.value
  const raised = !open && props.peek && hovered.value && hoveredItem.value === index
  const baseZ = isOpen.value ? 60 + index : 6 + index
  if (book.value) {
    if (!open) {
      return {
        zIndex: String(baseZ),
        transform: `translate(${width.value / 2 - docWidth.value / 2 + index * 2.2 * scale.value}px, ${
          tabHeight.value + height.value * 0.12 + index * 1.5
        }px) rotate(${index * 1.2}deg)${raised ? ' translateY(-6px)' : ''}`,
      }
    }
    // 书翻开：纸从书脊往右散，像摊在桌上的一叠请求
    const plan = SCATTER[index % SCATTER.length]
    const mid = (count.value - 1) / 2
    const fit = count.value > 4 ? 0.66 : 0.74
    const off = offsets[index] ?? { x: 0, y: 0, r: 0, z: 0 }
    const focused = props.focus === index
    const zoom = focused ? 1.5 : 1
    return {
      zIndex: String(focused ? 900 : off.z || baseZ),
      transform:
        `translate3d(${width.value * 0.5 + plan.dx * width.value * 0.62 + (index - mid) * 3 + off.x}px, ` +
        `${tabHeight.value + height.value * 0.06 + plan.dy * height.value * 0.6 + off.y}px, ${18 + index}px) ` +
        `rotate(${plan.r * 0.8 + off.r}deg) scale(${fit * zoom})`,
    }
  }
  const mid = (count.value - 1) / 2
  const restX = width.value / 2 - docWidth.value / 2 + index * 2 * scale.value
  // 合上时纸要完全收进封皮里（否则会从下沿露出一截）
  const restY = tabHeight.value + height.value * 0.12 + index * 1.2 * scale.value
  if (!open) {
    const lift = raised ? -18 * scale.value : 0
    return {
      zIndex: String(baseZ),
      transform: `translate(${restX}px, ${restY + lift}px) rotate(${index * 1.4}deg)`,
    }
  }
  if (props.layout === 'row') {
    const gap = 14 * scale.value
    const fit = Math.min(0.92, (width.value * 2.1 - gap * (count.value - 1)) / (count.value * docWidth.value))
    const step = docWidth.value * fit + gap
    const x = width.value / 2 - (docWidth.value * fit) / 2 + (index - mid) * step
    return {
      zIndex: String(baseZ),
      transform: `translate(${x}px, ${tabHeight.value - height.value * 0.22}px) rotate(${(index - mid) * 3}deg) scale(${fit})`,
    }
  }
  // 散落：按 SCATTER 表摊开，拖过的纸用拖动后的位移
  const plan = SCATTER[index % SCATTER.length]
  const fit = count.value > 4 ? 0.68 : 0.76
  const bornX = width.value / 2 - (docWidth.value * fit) / 2 + (props.scatter ? plan.dx * width.value : (index - mid) * 18)
  // 负的 dy 把纸摊到文件夹上方，像散在桌面上；正的会压进翻下来的封皮里
  const bornY = tabHeight.value + height.value * (props.scatter ? plan.dy : 0.1)
  const off = offsets[index] ?? { x: 0, y: 0, r: 0, z: 0 }
  const focused = props.focus === index
  const zoom = focused ? 1.42 : 1
  return {
    zIndex: String(focused ? 900 : off.z || baseZ),
    transform:
      /* 这一层是 preserve-3d：叠放顺序按 3D 深度排，z-index 不管用，
         所以摊开的纸要抬到封皮（translateZ(2px)）前面 */
      `translate3d(${bornX + off.x}px, ${bornY + off.y}px, 26px) ` +
      `rotate(${(props.scatter ? plan.r : 0) + off.r}deg) scale(${fit * zoom})`,
  }
}

function photoSrc(item: FolderItem): string {
  return typeof item === 'object' && item !== null && item.image ? item.image : ''
}

function photoAlt(item: FolderItem): string {
  return typeof item === 'object' && item !== null ? (item.alt ?? item.title ?? '') : ''
}

function itemTitle(item: FolderItem): string {
  if (typeof item === 'string') return item
  return item?.title ?? ''
}

function itemText(item: FolderItem): string {
  return typeof item === 'object' && item !== null ? (item.description ?? '') : ''
}

function setOpen(next: boolean): void {
  if (isControlled.value) {
    if (next !== props.open) {
      emit('update:open', next)
      emit('openChange', next)
    }
    return
  }
  if (next === innerOpen.value) return
  innerOpen.value = next
  emit('update:open', next)
  emit('openChange', next)
}

function toggle(): void {
  if (props.openOn === 'hover') return
  setOpen(!isOpen.value)
}

function onStageClick(): void {
  toggle()
}

function onPageClick(index: number, event: Event): void {
  event.stopPropagation()
  if (suppressClick) {
    suppressClick = false
    return
  }
  if (!isOpen.value) {
    setOpen(true)
    return
  }
  emit('itemClick', entries.value[index], index)
}

function onPointerMove(event: PointerEvent): void {
  if (!root.value) return
  const box = root.value.getBoundingClientRect()
  if (!box.width || !box.height) return
  const nx = ((event.clientX - box.left) / box.width) * 2 - 1
  const ny = ((event.clientY - box.top) / box.height) * 2 - 1
  hovered.value = true
  const amp = Math.max(0, props.tilt) * 4
  tiltY.value = Math.max(-amp, Math.min(amp, nx * amp))
  tiltX.value = Math.max(-amp, Math.min(amp, -ny * amp))
}

function onPointerLeave(): void {
  hovered.value = false
  hoveredItem.value = -1
  tiltX.value = 0
  tiltY.value = 0
  if (props.openOn === 'hover') setOpen(false)
}

function onPointerEnter(): void {
  hovered.value = true
  if (props.openOn === 'hover') setOpen(true)
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && isOpen.value) {
    setOpen(false)
    return
  }
  if (event.key === 'Enter' || event.key === ' ') {
    if (event.target !== event.currentTarget) return
    event.preventDefault()
    toggle()
  }
}

function onDocumentPointerDown(event: PointerEvent): void {
  if (!isOpen.value) return
  if (root.value && event.target instanceof Node && root.value.contains(event.target)) return
  setOpen(false)
}

let observer: IntersectionObserver | null = null
let revealTimer = 0

onMounted(() => {
  measureLabel()
  document.fonts?.ready.then(measureLabel)
  document.addEventListener('pointerdown', onDocumentPointerDown)
  if (!props.intro || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    appear.value = 1
    return
  }
  appear.value = 0
  if (typeof IntersectionObserver === 'undefined') {
    requestAnimationFrame(() => (appear.value = 1))
    return
  }
  const reveal = () => {
    observer?.disconnect()
    observer = null
    window.clearTimeout(revealTimer)
    if (!appear.value) appear.value = 1
  }
  observer = new IntersectionObserver(
    (list) => {
      if (!list.some((entry) => entry.isIntersecting)) return
      requestAnimationFrame(reveal)
    },
    { threshold: 0.05 },
  )
  if (root.value) observer.observe(root.value)
  // 保险：某些环境（后台标签页、无头截图）IntersectionObserver 不回调，
  // 到点直接出现，别让内容永远停在 opacity:0
  revealTimer = window.setTimeout(reveal, 600)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown)
  observer?.disconnect()
  window.clearTimeout(revealTimer)
})

watch(
  () => props.label,
  () => requestAnimationFrame(measureLabel),
)
</script>

<template>
  <div
    ref="root"
    class="folder"
    :data-open="isOpen ? '' : undefined"
    :data-focus="focus >= 0 ? '' : undefined"
    :data-mode="book ? 'book' : 'flap'"
    :data-variant="variant"
    :style="rootVars"
    @pointerenter="onPointerEnter"
    @pointermove="onPointerMove"
    @pointerleave="onPointerLeave"
  >
    <div
      class="folder__stage"
      role="button"
      tabindex="0"
      :aria-expanded="isOpen"
      :aria-label="label ? `${label} 文件夹` : '文件夹'"
      :style="stageStyle"
      @click="onStageClick"
      @keydown="onKeydown"
    >
      <div class="folder__desk" :style="deskStyle">
        <span class="folder__ground" aria-hidden="true" />

        <template v-if="book">
          <span class="folder__spine" aria-hidden="true" />
          <span class="folder__block" aria-hidden="true" />
        </template>

        <div class="folder__back" aria-hidden="true">
          <span class="folder__tab" :style="{ left: `${tabBox.x}px`, width: `${tabBox.width}px` }">
            {{ label }}
          </span>
        </div>

        <button
          v-for="(item, index) in entries"
          :key="index"
          type="button"
          class="folder__page"
          :style="pageStyle(index)"
          :tabindex="isOpen ? 0 : -1"
          :aria-label="itemTitle(item) || `第 ${index + 1} 页`"
          :class="{
            'is-focus': focus === index,
            'is-dragged': Boolean(offsets[index]?.z),
            'is-dragging': draggingIndex === index,
          }"
          @click="onPageClick(index, $event)"
          @pointerdown="onPagePointerDown($event, index)"
          @pointermove="onPagePointerMove"
          @pointerup="onPagePointerUp"
          @pointercancel="onPagePointerUp"
          @pointerenter="hoveredItem = index"
          @pointerleave="hoveredItem = -1"
        >
          <span v-if="photoSrc(item)" class="folder__photo">
            <img :src="photoSrc(item)" :alt="photoAlt(item)" />
          </span>
          <span v-else class="folder__doc">
            <span class="folder__doc-title">{{ itemTitle(item) }}</span>
            <span v-if="itemText(item)" class="folder__doc-text">{{ itemText(item) }}</span>
            <span class="folder__doc-line" style="width: 92%" />
            <span class="folder__doc-line" style="width: 84%" />
            <span class="folder__doc-block" />
            <span class="folder__doc-line" style="width: 76%" />
          </span>
        </button>

        <div class="folder__flap" aria-hidden="true">
          <span class="folder__flap-face" />
        </div>
      </div>
    </div>

    <span v-if="label" ref="labelEl" class="folder__label-probe" aria-hidden="true">{{ label }}</span>
  </div>
</template>

<style scoped>
.folder {
  position: relative;
  display: inline-block;
  width: var(--fx-w);
  height: calc(var(--fx-tab-h) + var(--fx-h));
  vertical-align: middle;
  user-select: none;
  transition: transform 520ms cubic-bezier(0.22, 1.12, 0.36, 1);
}

.folder__stage {
  position: absolute;
  inset: 0;
  cursor: pointer;
  outline: none;
}

.folder__desk {
  position: absolute;
  inset: 0;
  transform-style: preserve-3d;
  transition: transform 420ms cubic-bezier(0.22, 1, 0.36, 1);
}

.folder__ground {
  position: absolute;
  left: 6%;
  bottom: calc(var(--fx-h) * -0.02);
  width: 88%;
  height: calc(var(--fx-h) * 0.1);
  border-radius: 50%;
  background: rgba(54, 36, 12, 0.28);
  filter: blur(calc(var(--fx-h) * 0.045));
  transition: opacity 300ms ease;
}

.folder:not([data-open]) .folder__ground {
  opacity: 0.85;
}

/* 背板：矩形 + 顶部的 tab，用 clip-path 裁出形状 */
.folder__back {
  position: absolute;
  inset: 0;
  z-index: 4;
  background: color-mix(in srgb, var(--fx-color) 86%, #000 14%);
  border: 2px solid var(--ink, #2b1b08);
  border-radius: var(--fx-r);
  clip-path: polygon(
    0 calc(var(--fx-tab-h) + var(--fx-r)),
    0 var(--fx-tab-h),
    calc(var(--fx-tab-h) * 0.75) var(--fx-tab-h),
    calc(var(--fx-tab-h) * 1.4) 0,
    calc(100% - var(--fx-tab-h) * 1.4) 0,
    calc(100% - var(--fx-tab-h) * 0.75) var(--fx-tab-h),
    100% var(--fx-tab-h),
    100% calc(100% - var(--fx-r))
  );
}

.folder[data-mode='book'] .folder__back {
  clip-path: none;
}

.folder__tab {
  position: absolute;
  top: 0;
  height: var(--fx-tab-h);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 6px;
  overflow: hidden;
  color: var(--fx-ink, #2b1b08);
  font-size: calc(11px * var(--fx-scale));
  font-weight: 700;
  letter-spacing: 0.02em;
  white-space: nowrap;
  text-overflow: ellipsis;
}

/* 纸张 */
.folder__page {
  position: absolute;
  left: 0;
  top: 0;
  width: var(--fx-doc-w);
  height: var(--fx-doc-h);
  padding: 0;
  overflow: hidden;
  border: 1.5px solid rgba(43, 27, 8, 0.7);
  border-radius: calc(5px * var(--fx-scale));
  background: var(--fx-paper);
  box-shadow: 0 3px 10px rgba(43, 27, 8, 0.18);
  cursor: default;
  text-align: left;
  transform-origin: 50% 100%;
  transition:
    transform 460ms cubic-bezier(0.2, 1.06, 0.35, 1),
    box-shadow 260ms ease;
}

.folder[data-open] .folder__page {
  cursor: grab;
  touch-action: none;
}

.folder__page.is-dragging {
  cursor: grabbing;
  transition: none;
  z-index: 999 !important;
}

.folder[data-open] .folder__page.is-focus {
  z-index: 900;
  box-shadow:
    0 0 0 2px var(--ink, #2b1b08),
    0 18px 40px rgba(43, 27, 8, 0.34);
}

/* 其它纸在被放大时退到后面一点 */
.folder[data-open][data-focus] .folder__page:not(.is-focus) {
  filter: saturate(0.86) brightness(0.94);
}

.folder[data-open] .folder__page:hover,
.folder[data-open] .folder__page:focus-visible {
  box-shadow: 0 10px 22px rgba(43, 27, 8, 0.26);
  outline: none;
}

.folder__doc {
  display: flex;
  height: 100%;
  flex-direction: column;
  gap: calc(5px * var(--fx-scale));
  padding: calc(11px * var(--fx-scale)) calc(10px * var(--fx-scale));
  box-sizing: border-box;
}

.folder__doc-title {
  overflow: hidden;
  color: var(--ink, #2b1b08);
  font-size: calc(12px * var(--fx-scale));
  font-weight: 700;
  line-height: 1.22;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.folder__doc-text {
  color: var(--ink-soft, #6b5a44);
  font-size: calc(10.5px * var(--fx-scale));
  line-height: 1.35;
}

.folder__doc-line {
  height: calc(3px * var(--fx-scale));
  flex: none;
  border-radius: 999px;
  background: color-mix(in srgb, var(--ink, #2b1b08) 18%, transparent);
}

.folder__doc-block {
  height: calc(30px * var(--fx-scale));
  flex: none;
  margin: calc(2px * var(--fx-scale)) 0;
  border-radius: calc(3px * var(--fx-scale));
  background: color-mix(in srgb, var(--ink, #2b1b08) 12%, transparent);
}

.folder__photo {
  position: absolute;
  inset: calc(4px * var(--fx-scale));
}

.folder__photo img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

/* 前盖：绕底边翻下去 */
.folder__flap {
  position: absolute;
  left: 0;
  top: var(--fx-tab-h);
  width: 100%;
  height: var(--fx-h);
  z-index: 40;
  transform-origin: 50% 100%;
  transform: translateZ(2px) rotateX(0deg);
  transition: transform 520ms cubic-bezier(0.2, 1.08, 0.3, 1);
  pointer-events: none;
}

.folder[data-mode='book'] .folder__stage {
  overflow: visible;
}

.folder[data-mode='book'] .folder__flap {
  transform-origin: 0% 50%;
  /* 封面转过去以后看到的是「封套内侧」，给它自己的玻璃底，不然左边空一片 */
  border: 2px solid var(--ink, #2b1b08);
  border-radius: var(--fx-r);
  background:
    linear-gradient(160deg, rgba(255, 255, 255, 0.55), rgba(255, 255, 255, 0.16) 60%, rgba(255, 255, 255, 0.34)),
    color-mix(in srgb, var(--fx-color) 24%, rgba(255, 250, 241, 0.72));
  backdrop-filter: blur(6px) saturate(1.4);
  -webkit-backdrop-filter: blur(9px) saturate(1.5);
}

.folder[data-open] .folder__flap-face {
  opacity: 0;
}

.folder__flap-face {
  position: absolute;
  inset: 0;
  border: 2px solid var(--ink, #2b1b08);
  border-radius: var(--fx-r);
  background: linear-gradient(
    160deg,
    color-mix(in srgb, var(--fx-color) 88%, #fff 12%),
    var(--fx-color) 46%,
    color-mix(in srgb, var(--fx-color) 84%, #000 16%)
  );
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.35);
}

.folder[data-variant='matte'] .folder__flap-face {
  background: var(--fx-color);
}

.folder[data-variant='glass'] .folder__flap-face {
  background:
    linear-gradient(160deg, rgba(255, 255, 255, 0.42), rgba(255, 255, 255, 0.12) 52%, rgba(255, 255, 255, 0.26)),
    color-mix(in srgb, var(--fx-color) 26%, transparent);
  backdrop-filter: blur(6px) saturate(1.6);
}

.folder[data-open][data-mode='flap'] .folder__flap-face {
  opacity: 1;
}

.folder[data-open][data-mode='flap'] .folder__flap {
  /* 翻开后把封皮压到纸后面并淡出：preserve-3d 下深度排序按像素插值，
     只靠 translateZ 仍会插到纸中间，淡掉最稳 */
  transform: translateZ(-30px) rotateX(-64deg);
  /* 折下去之后彻底淡出，纸面才不会被这块橙色插进去 */
  opacity: 0;
  transition:
    transform 520ms cubic-bezier(0.2, 1.08, 0.3, 1),
    opacity 200ms ease 380ms;
}

.folder[data-open][data-mode='book'] .folder__flap {
  /* 封面往左翻开，保留玻璃质感，不淡出 */
  /* 摊开成左右两页：封面平移到左边当左页，避免和纸抢 3D 深度 */
  transform: translate3d(calc(var(--fx-w) * -1.02), 0, 0);
}

.folder[data-mode='book'] .folder__tab {
  background: color-mix(in srgb, var(--fx-color) 88%, #fff 12%);
  color: var(--fx-paper, #fffaf1);
  border: 2px solid var(--ink, #2b1b08);
  border-bottom: 0;
  border-radius: var(--fx-r) var(--fx-r) 0 0;
}

.folder__label-probe {
  position: absolute;
  left: 0;
  top: -9999px;
  visibility: hidden;
  padding: 0;
  font-size: calc(10.5px * var(--fx-scale));
  font-weight: 700;
  white-space: nowrap;
}

@media (prefers-reduced-motion: reduce) {
  .folder,
  .folder__flap,
  .folder__page,
  .folder__desk {
    transition-duration: 1ms;
  }
}

/* ---------- 书页内衬 & 玻璃 ---------- */

/* 翻开后露出的内页是纸色，不再是一整块橙色 */
.folder__back::after {
  content: '';
  position: absolute;
  inset: 3px;
  border-radius: calc(var(--fx-r) - 3px);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.55), rgba(255, 250, 241, 0.2)),
    #fffaf1;
  opacity: 0;
  transition: opacity 260ms ease;
}

/* 只有书模式需要纸色内衬；文件夹模式保持橙色本体，
   这样纸散出来以后文件夹的轮廓还在 */
.folder[data-open][data-mode='book'] .folder__back::after {
  opacity: 1;
}

/* 书脊：书模式左侧一条阴影，让「翻开」有装订感 */
.folder[data-mode='book'] .folder__back::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 14px;
  border-radius: var(--fx-r) 0 0 var(--fx-r);
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--fx-color) 70%, #000 18%),
    color-mix(in srgb, var(--fx-color) 40%, transparent)
  );
  z-index: 3;
}

.folder[data-mode='book'] .folder__page {
  border-radius: 2px calc(var(--fx-r) * 0.7) calc(var(--fx-r) * 0.7) 2px;
}

.folder[data-mode='book'] .folder__tab {
  height: calc(var(--fx-tab-h) * 1.05);
  line-height: 1;
  padding-top: 1px;
}

/* 玻璃：封面、封底、书页都换成磨砂，边框仍是墨线 */
.folder[data-variant='glass'][data-mode='book'] .folder__back {
  background:
    linear-gradient(150deg, rgba(255, 255, 255, 0.46), rgba(255, 255, 255, 0.14) 58%, rgba(255, 255, 255, 0.3)),
    color-mix(in srgb, var(--fx-color) 30%, transparent);
  backdrop-filter: blur(9px) saturate(1.5);
  -webkit-backdrop-filter: blur(9px) saturate(1.5);
}

.folder[data-variant='glass'][data-mode='book'] .folder__back::after {
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.6), rgba(255, 255, 255, 0.12)),
    rgba(255, 250, 241, 0.62);
  backdrop-filter: blur(3px);
}

.folder[data-variant='glass'] .folder__page {
  border-color: rgba(43, 27, 8, 0.36);
  background:
    linear-gradient(160deg, rgba(255, 255, 255, 0.5), rgba(255, 255, 255, 0.08)),
    rgba(255, 250, 241, 0.74);
  /* 每张纸都挂 backdrop-filter 会让合成器吃不消：玻璃感靠半透明+高光，
     真正的模糊只留在封面这一层 */
  box-shadow:
    0 1px 0 rgba(255, 255, 255, 0.6) inset,
    0 10px 22px rgba(43, 27, 8, 0.16);
}

/* ---------- 立起来的书：透视 + 书脊 + 书页厚度 ---------- */

.folder[data-mode='book'] .folder__stage {
  transform-style: preserve-3d;
  /* 立着看：往上压一点、往左转一点，能同时看到封面和书的厚度 */
  transform: perspective(1200px) rotateX(9deg) rotateY(-17deg);
}

.folder[data-mode='book'] {
  padding-bottom: calc(var(--fx-h) * 0.06);
}

/* 书脊：左侧一条有厚度的竖面 */
.folder__spine {
  position: absolute;
  left: 0;
  top: calc(var(--fx-tab-h) + 4px);
  width: 18px;
  height: calc(var(--fx-h) - 8px);
  transform-origin: 0% 50%;
  transform: rotateY(-84deg);
  border-radius: 3px 0 0 3px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--fx-color) 52%, #241606 30%),
    color-mix(in srgb, var(--fx-color) 30%, #fff 20%)
  );
  box-shadow: inset -3px 0 8px rgba(0, 0, 0, 0.28);
  z-index: 2;
}

/* 书页厚度：右侧一叠纸边 */
.folder__block {
  position: absolute;
  right: 0;
  top: calc(var(--fx-tab-h) + 10px);
  width: 14px;
  height: calc(var(--fx-h) - 22px);
  transform-origin: 100% 50%;
  transform: rotateY(84deg);
  border-radius: 0 3px 3px 0;
  background:
    repeating-linear-gradient(
      90deg,
      rgba(255, 252, 244, 0.95) 0 1px,
      rgba(206, 188, 158, 0.9) 1px 2px
    );
  box-shadow: inset 3px 0 6px rgba(0, 0, 0, 0.12);
  z-index: 2;
}

/* 毛玻璃封面：更明显的磨砂 + 边缘高光 */
.folder[data-mode='book'][data-variant='glass'] .folder__flap {
  background:
    linear-gradient(155deg, rgba(255, 255, 255, 0.62), rgba(255, 255, 255, 0.18) 46%, rgba(255, 255, 255, 0.42)),
    color-mix(in srgb, var(--fx-color) 22%, rgba(255, 250, 241, 0.55));
  backdrop-filter: blur(8px) saturate(1.55);
  -webkit-backdrop-filter: blur(8px) saturate(1.55);
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.45) inset,
    0 26px 46px rgba(43, 27, 8, 0.22);
}

.folder[data-mode='book'][data-variant='glass'] .folder__flap-face {
  background:
    linear-gradient(150deg, rgba(255, 255, 255, 0.5), rgba(255, 255, 255, 0.08) 55%, rgba(255, 255, 255, 0.3)),
    color-mix(in srgb, var(--fx-color) 18%, transparent);
  backdrop-filter: blur(10px) saturate(1.6);
}

/* 合上时纸完全收起来：直接不显示，避免和封皮抢 3D 深度 */
.folder:not([data-open]) .folder__page {
  opacity: 0;
  pointer-events: none;
  transition: opacity 160ms ease;
}
</style>

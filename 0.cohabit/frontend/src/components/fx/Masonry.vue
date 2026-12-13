<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * 砌体（瀑布流）布局
 * 移植自 React Bits 的 Masonry：按列高最短优先落位、支持 span，
 * 入场用弹簧 + 逐块错峰，滚动到视口才浮现。
 * 这里去掉了拖拽换序（这些格子是可点的卡片，拖动会和点击打架），
 * 其余参数与用法保持一致；格子内容通过 #item 插槽渲染。
 */
export interface MasonryItem {
  id: string | number
  /** 高宽比，用于事先算出高度（图片类可直接给 width/height） */
  aspect?: number
  width?: number
  height?: number
  /** 占几列 */
  span?: number
}

const props = withDefaults(
  defineProps<{
    items: MasonryItem[]
    columns?: 'auto' | number
    columnWidth?: number
    gap?: number
    radius?: number
    animateFrom?: 'bottom' | 'top' | 'left' | 'right' | 'center' | 'random' | 'none'
    stagger?: number
    duration?: number
    bounce?: number
    blurToFocus?: boolean
    revealOnScroll?: boolean
    hoverEffect?: 'zoom' | 'lift' | 'tilt' | 'none'
    focusOnHover?: boolean
  }>(),
  {
    columns: 'auto',
    columnWidth: 260,
    gap: 16,
    radius: 0,
    animateFrom: 'bottom',
    stagger: 0.05,
    duration: 0.62,
    bounce: 0.16,
    blurToFocus: true,
    revealOnScroll: true,
    hoverEffect: 'lift',
    focusOnHover: false,
  },
)

const emit = defineEmits<{
  (e: 'item-click', payload: { item: MasonryItem; index: number; event: MouseEvent }): void
}>()

const root = ref<HTMLDivElement | null>(null)
const nodes = new Map<string, HTMLElement>()
const width = ref(0)
const height = ref(0)

const keyOf = (item: MasonryItem): string => String(item.id)

const aspectOf = (item: MasonryItem): number => {
  if (item.aspect && item.aspect > 0) return item.aspect
  if (item.width && item.height) return item.height / item.width
  return 1
}

const columnsOf = (w: number): number => {
  const fixed = Number(props.columns)
  if (props.columns !== 'auto' && fixed > 0) return Math.max(1, Math.round(fixed))
  return Math.max(1, Math.floor((w + props.gap) / (Math.max(40, props.columnWidth) + props.gap)))
}

interface Placed {
  item: MasonryItem
  id: string
  x: number
  y: number
  w: number
  h: number
  index: number
}

const layout = computed<{ tiles: Placed[]; height: number }>(() => {
  const w = width.value
  if (!w) return { tiles: [], height: 0 }
  const gap = props.gap
  const count = columnsOf(w)
  const size = Math.max(1, (w - gap * (count - 1)) / count)
  const heights = new Array(count).fill(0)
  const tiles: Placed[] = props.items.map((item, index) => {
    const span = Math.min(count, Math.max(1, Math.round(item.span || 1)))
    let column = 0
    let top = Infinity
    for (let start = 0; start <= count - span; start++) {
      let y = 0
      for (let k = start; k < start + span; k++) y = Math.max(y, heights[k])
      if (y < top - 0.5) {
        top = y
        column = start
      }
    }
    const tileW = size * span + gap * (span - 1)
    const tileH = Math.max(1, tileW * aspectOf(item))
    for (let k = column; k < column + span; k++) heights[k] = top + tileH + gap
    return {
      item,
      id: keyOf(item),
      x: Math.round(column * (size + gap)),
      y: Math.round(top),
      w: Math.round(tileW),
      h: Math.round(tileH),
      index,
    }
  })
  return { tiles, height: Math.max(0, Math.round(Math.max(...heights) - gap)) }
})

const placed = computed<Placed[]>(() => layout.value.tiles)
const totalHeight = computed(() => layout.value.height)

interface Spring {
  x: number
  y: number
  s: number
  vx: number
  vy: number
  vs: number
  tx: number
  ty: number
  w: number
  h: number
  shown: boolean
  blur: boolean
  reveal: number
  start: number
}

const springs = new Map<string, Spring>()
let raf = 0
let flush = 0
let last = 0
const pending = new Set<string>()

const reduced = (): boolean =>
  typeof window !== 'undefined' && (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false)

const paint = (id: string, spring: Spring): void => {
  const node = nodes.get(id)
  if (!node) return
  node.style.transform = `translate3d(${spring.x.toFixed(2)}px, ${spring.y.toFixed(2)}px, 0) scale(${spring.s.toFixed(4)})`
  if (spring.reveal < 1) {
    const eased = 1 - Math.pow(1 - Math.max(0, spring.reveal), 3)
    node.style.opacity = String(eased)
    node.style.filter = spring.blur ? `blur(${((1 - eased) * 10).toFixed(2)}px)` : ''
  } else if (node.style.opacity !== '') {
    node.style.opacity = ''
    node.style.filter = ''
  }
}

const frame = (now: number): void => {
  raf = 0
  const elapsed = Math.min(1 / 20, Math.max(0, (now - last) / 1000))
  last = now
  const omega = (Math.PI * 2) / Math.max(0.05, props.duration)
  const zeta = Math.min(1, Math.max(0.1, 1 - props.bounce))
  const steps = Math.max(1, Math.ceil(elapsed / (1 / 240)))
  const dt = elapsed / steps
  let active = false
  springs.forEach((spring, id) => {
    if (!spring.shown) return
    if (now < spring.start) {
      active = true
      return
    }
    for (let i = 0; i < steps; i++) {
      spring.vx += (-omega * omega * (spring.x - spring.tx) - 2 * zeta * omega * spring.vx) * dt
      spring.vy += (-omega * omega * (spring.y - spring.ty) - 2 * zeta * omega * spring.vy) * dt
      spring.vs += (-omega * omega * (spring.s - 1) - 2 * zeta * omega * spring.vs) * dt
      spring.x += spring.vx * dt
      spring.y += spring.vy * dt
      spring.s += spring.vs * dt
    }
    const resting =
      Math.abs(spring.x - spring.tx) < 0.05 &&
      Math.abs(spring.y - spring.ty) < 0.05 &&
      Math.abs(spring.s - 1) < 0.0005 &&
      Math.abs(spring.vx) + Math.abs(spring.vy) < 0.05
    if (resting) {
      spring.x = spring.tx
      spring.y = spring.ty
      spring.s = 1
      spring.vx = spring.vy = spring.vs = 0
    } else {
      active = true
    }
    if (spring.reveal < 1) {
      spring.reveal = Math.min(1, (now - spring.start) / (props.duration * 1000))
      if (spring.reveal < 1) active = true
    }
    paint(id, spring)
  })
  if (active) raf = requestAnimationFrame(frame)
}

const kick = (): void => {
  if (raf) return
  last = performance.now()
  raf = requestAnimationFrame(frame)
}

const doReveal = (id: string): void => {
  const spring = springs.get(id)
  if (!spring || spring.shown) return
  pending.add(id)
  if (!flush) flush = requestAnimationFrame(flushReveal)
}

const flushReveal = (): void => {
  flush = 0
  const batch: Array<{ id: string; spring: Spring }> = []
  pending.forEach((id) => {
    const spring = springs.get(id)
    if (spring && !spring.shown) batch.push({ id, spring })
  })
  pending.clear()
  if (!batch.length) return
  batch.sort((a, b) => a.spring.ty - b.spring.ty || a.spring.tx - b.spring.tx)
  const now = performance.now()
  const still = reduced() || props.animateFrom === 'none'
  const rootWidth = root.value?.clientWidth ?? 0
  batch.forEach(({ id, spring }, rank) => {
    spring.shown = true
    spring.blur = props.blurToFocus && !still
    if (still) {
      spring.x = spring.tx
      spring.y = spring.ty
      spring.s = 1
      spring.reveal = 1
      spring.start = now
      paint(id, spring)
      return
    }
    const distance = 56 + Math.min(spring.h, 260) * 0.32
    spring.x = spring.tx
    spring.y = spring.ty
    spring.s = 0.97
    const from = props.animateFrom === 'random'
      ? (['bottom', 'top', 'left', 'right'] as const)[Math.floor(Math.random() * 4)]
      : props.animateFrom
    if (from === 'center') {
      spring.x = rootWidth / 2 - spring.w / 2
      spring.y = spring.ty
      spring.s = 0.9
    } else if (from === 'bottom') spring.y += distance
    else if (from === 'top') spring.y -= distance
    else if (from === 'left') spring.x -= distance
    else if (from === 'right') spring.x += distance
    spring.vx = spring.vy = spring.vs = 0
    spring.reveal = 0
    spring.start = now + rank * props.stagger * 1000
    paint(id, spring)
  })
  kick()
}

let observer: IntersectionObserver | null = null

const sync = (): void => {
  const tiles = placed.value
  const live = new Set(tiles.map((tile) => tile.id))
  Array.from(springs.keys()).forEach((id) => {
    if (!live.has(id)) springs.delete(id)
  })
  tiles.forEach((tile) => {
    let spring = springs.get(tile.id)
    if (!spring) {
      spring = {
        x: tile.x,
        y: tile.y,
        s: 1,
        vx: 0,
        vy: 0,
        vs: 0,
        tx: tile.x,
        ty: tile.y,
        w: tile.w,
        h: tile.h,
        shown: false,
        blur: false,
        reveal: 0,
        start: 0,
      }
      springs.set(tile.id, spring)
      const node = nodes.get(tile.id)
      if (node) {
        node.style.opacity = '0'
        node.style.transform = `translate3d(${tile.x}px, ${tile.y}px, 0)`
      }
    } else {
      if (spring.shown && Math.abs(spring.w - tile.w) > 0.5 && !reduced()) {
        spring.s *= spring.w / tile.w
      }
      spring.tx = tile.x
      spring.ty = tile.y
      spring.w = tile.w
      spring.h = tile.h
      if (!spring.shown) {
        spring.x = tile.x
        spring.y = tile.y
        const node = nodes.get(tile.id)
        if (node) node.style.transform = `translate3d(${tile.x}px, ${tile.y}px, 0)`
      }
    }
  })
  height.value = totalHeight.value
  kick()
  if (!props.revealOnScroll || typeof IntersectionObserver === 'undefined') {
    tiles.forEach((tile) => doReveal(tile.id))
    return
  }
  observer?.disconnect()
  observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return
        const id = (entry.target as HTMLElement).dataset.mid
        if (id) doReveal(id)
        observer?.unobserve(entry.target)
      })
    },
    { rootMargin: '0px 0px -6% 0px' },
  )
  tiles.forEach((tile) => {
    const node = nodes.get(tile.id)
    if (node && !springs.get(tile.id)?.shown) observer?.observe(node)
  })
}

const setNode = (id: string, el: Element | null): void => {
  if (!(el instanceof HTMLElement)) {
    nodes.delete(id)
    return
  }
  nodes.set(id, el)
  // 节点挂载晚于弹簧创建：这里补一次定位，否则未揭示的格子会全叠在左上角
  const spring = springs.get(id)
  if (!spring) return
  if (spring.shown) {
    paint(id, spring)
  } else {
    el.style.opacity = '0'
    el.style.transform = `translate3d(${spring.x}px, ${spring.y}px, 0)`
  }
}

const hovered = ref('')

const onEnter = (id: string): void => {
  hovered.value = props.focusOnHover ? id : ''
}

const onCardClick = (tile: Placed, event: MouseEvent): void => {
  emit('item-click', { item: tile.item, index: tile.index, event })
}

const onTilt = (event: PointerEvent): void => {
  if (props.hoverEffect !== 'tilt') return
  const el = event.currentTarget as HTMLElement
  const rect = el.getBoundingClientRect()
  const px = (event.clientX - rect.left) / rect.width - 0.5
  const py = (event.clientY - rect.top) / rect.height - 0.5
  el.style.setProperty('--msn-tilt-x', `${(-py * 8).toFixed(2)}deg`)
  el.style.setProperty('--msn-tilt-y', `${(px * 8).toFixed(2)}deg`)
}

const onLeave = (event: PointerEvent): void => {
  hovered.value = ''
  const el = event.currentTarget as HTMLElement
  el.style.removeProperty('--msn-tilt-x')
  el.style.removeProperty('--msn-tilt-y')
}

let resizeObserver: ResizeObserver | null = null

onMounted(() => {
  const el = root.value
  if (!el) return
  width.value = Math.round(el.getBoundingClientRect().width)
  resizeObserver = new ResizeObserver(([entry]) => {
    width.value = Math.round(entry.contentRect.width)
  })
  resizeObserver.observe(el)
  // 等首帧渲染出节点再布局，否则观察不到任何格子
  void nextTick(() => sync())
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  observer?.disconnect()
  if (raf) cancelAnimationFrame(raf)
  if (flush) cancelAnimationFrame(flush)
})

watch(
  () => [props.items, width.value, props.columnWidth, props.gap, props.columns],
  () => {
    void nextTick(() => sync())
  },
  { deep: false, flush: 'post' },
)
</script>

<template>
  <div
    ref="root"
    class="msn"
    :data-hover="hoverEffect"
    :style="{ height: `${height}px`, '--msn-radius': `${radius}px`, '--msn-gap': `${gap}px` }"
    role="list"
  >
    <div
      v-for="tile in placed"
      :key="tile.id"
      :ref="(el) => setNode(tile.id, el as Element | null)"
      class="msn__item"
      :style="{ width: `${tile.w}px`, height: `${tile.h}px` }"
      :data-mid="tile.id"
      :data-dimmed="hovered && hovered !== tile.id ? '' : undefined"
      role="listitem"
      @pointerenter="onEnter(tile.id)"
      @pointerleave="onLeave"
    >
      <button
        type="button"
        class="msn__card"
        @click="onCardClick(tile, $event)"
        @pointermove="onTilt"
      >
        <slot name="item" :item="tile.item" :index="tile.index" :tile="tile" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.msn {
  position: relative;
  width: 100%;
}

.msn__item {
  position: absolute;
  top: 0;
  left: 0;
  will-change: transform;
}

.msn__item[data-dimmed] {
  opacity: 0.4;
  transition: opacity 220ms ease;
}

.msn__card {
  display: block;
  width: 100%;
  height: 100%;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transform: perspective(900px) rotateX(var(--msn-tilt-x, 0deg)) rotateY(var(--msn-tilt-y, 0deg))
    translateY(var(--msn-lift, 0px)) scale(var(--msn-scale, 1));
  transition:
    transform 0.45s cubic-bezier(0.2, 0.8, 0.2, 1),
    box-shadow 0.45s cubic-bezier(0.2, 0.8, 0.2, 1);
}

.msn__card:focus-visible {
  outline: 2px solid var(--ink, #2b1b08);
  outline-offset: 3px;
}

.msn[data-hover='lift'] .msn__item:hover .msn__card {
  --msn-lift: -4px;
  --msn-scale: 1.01;
}

.msn[data-hover='tilt'] .msn__item:hover .msn__card {
  --msn-scale: 1.01;
}

@media (prefers-reduced-motion: reduce) {
  .msn__card {
    transition: none;
  }
}
</style>

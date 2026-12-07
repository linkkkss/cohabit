<script setup lang="ts">
/**
 * FoldText（React Bits 移植，去掉 gsap 依赖）：
 * 每个字像纸片一样绕折痕「翻开」，依次落位。
 *
 * 用 perspective + rotateX/rotateY 做出折页厚度，再用阶梯延迟排队。
 * trigger="view" 进入视口才翻开，trigger="hover" 悬停才翻开，
 * trigger="mount" 挂载即播放。
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    text: string
    trigger?: 'mount' | 'view' | 'hover'
    angle?: number
    duration?: number
    stagger?: number
    perspective?: number
    fontSize?: string
    fontWeight?: string | number
    hinge?: 'top' | 'bottom' | 'left' | 'right'
  }>(),
  {
    trigger: 'view',
    angle: 92,
    duration: 0.62,
    stagger: 0.045,
    perspective: 720,
    fontSize: 'inherit',
    fontWeight: 'inherit',
    hinge: 'top',
  },
)

const root = ref<HTMLElement | null>(null)
const open = ref(props.trigger === 'mount')
let observer: IntersectionObserver | null = null
let hoverHandler: (() => void) | null = null

const chars = Array.from(props.text)

const axis = props.hinge === 'left' || props.hinge === 'right' ? 'rotateY' : 'rotateX'
const sign = props.hinge === 'top' || props.hinge === 'right' ? -1 : 1
const origin =
  props.hinge === 'top'
    ? '50% 0%'
    : props.hinge === 'bottom'
      ? '50% 100%'
      : props.hinge === 'left'
        ? '0% 50%'
        : '100% 50%'

function charTransform(index: number) {
  if (open.value) return `${axis}(0deg)`
  // 阶梯起点：让同一行的字从略微不同的角度翻开，避免像一整块板。
  const drift = ((index % 3) - 1) * 4
  return `${axis}(${props.angle * sign + drift}deg)`
}

onMounted(() => {
  const el = root.value
  if (!el) return
  if (props.trigger === 'hover') {
    hoverHandler = () => {
      open.value = false
      window.requestAnimationFrame(() => {
        open.value = true
      })
    }
    el.addEventListener('pointerenter', hoverHandler)
    return
  }
  if (props.trigger !== 'view') return
  if (typeof IntersectionObserver === 'undefined') {
    open.value = true
    return
  }
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        open.value = true
        observer?.disconnect()
        observer = null
      }
    },
    { threshold: 0.3 },
  )
  observer.observe(el)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
  if (root.value && hoverHandler) root.value.removeEventListener('pointerenter', hoverHandler)
  hoverHandler = null
})
</script>

<template>
  <span
    ref="root"
    class="fold-text"
    :class="[`is-${props.trigger}`, { 'is-open': open }]"
    :style="{
      '--fold-duration': `${props.duration}s`,
      '--fold-stagger': `${props.stagger}s`,
      '--fold-perspective': `${props.perspective}px`,
      '--fold-size': props.fontSize,
      '--fold-weight': String(props.fontWeight),
    }"
    :aria-label="props.text"
  >
    <span class="fold-text-visual" aria-hidden="true">
      <span
        v-for="(char, index) in chars"
        :key="`${index}-${char}`"
        class="fold-char"
        :style="{
          '--i': index,
          transform: charTransform(index),
          transformOrigin: origin,
          opacity: open ? 1 : 0.001,
        }"
        >{{ char === ' ' ? '\u00A0' : char }}</span
      >
    </span>
  </span>
</template>

<style scoped>
.fold-text {
  display: inline-block;
  font-size: var(--fold-size);
  font-weight: var(--fold-weight);
}

.fold-text-visual {
  display: inline-block;
  perspective: var(--fold-perspective);
}

.fold-char {
  display: inline-block;
  backface-visibility: hidden;
  transition:
    transform var(--fold-duration) cubic-bezier(0.2, 0.9, 0.2, 1),
    opacity calc(var(--fold-duration) * 0.6) ease-out;
  transition-delay: calc(var(--i) * var(--fold-stagger));
  will-change: transform, opacity;
}

@media (prefers-reduced-motion: reduce) {
  .fold-char {
    transform: none !important;
    opacity: 1 !important;
    transition: none !important;
  }
}
</style>

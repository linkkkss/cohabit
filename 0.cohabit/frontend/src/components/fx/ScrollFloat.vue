<script setup lang="ts">
/**
 * ScrollFloat（React Bits 移植，去掉 gsap 依赖）：
 * 逐字从下方「拉长」着浮上来，进入视口时触发一次。
 *
 * 做法是给每个字一个 --i，用 transition-delay 排成阶梯；
 * 位移与纵向拉伸都由 CSS 完成，服务端渲染与降级都安全。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    text: string
    as?: 'h1' | 'h2' | 'h3' | 'p' | 'span' | 'div'
    stagger?: number
    duration?: number
    distance?: number
    stretch?: number
    splitBy?: 'chars' | 'words'
  }>(),
  {
    as: 'span',
    stagger: 0.035,
    duration: 0.75,
    distance: 110,
    stretch: 2.1,
    splitBy: 'chars',
  },
)

const root = ref<HTMLElement | null>(null)
const shown = ref(false)
let observer: IntersectionObserver | null = null

/** 按字符或按词切分；空格保留成可断行的空档。 */
const pieces = computed(() => {
  if (props.splitBy === 'words') {
    return props.text.split(/(\s+)/).filter((part) => part.length > 0).map((part) => ({ text: part, space: /^\s+$/.test(part) }))
  }
  return Array.from(props.text).map((char) => ({ text: char, space: char === ' ' }))
})

onMounted(() => {
  const el = root.value
  if (!el) return
  if (typeof IntersectionObserver === 'undefined') {
    shown.value = true
    return
  }
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        shown.value = true
        observer?.disconnect()
        observer = null
      }
    },
    { threshold: 0.25 },
  )
  observer.observe(el)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
})
</script>

<template>
  <component
    :is="props.as"
    ref="root"
    class="scroll-float"
    :class="{ 'is-in': shown }"
    :style="{
      '--sf-stagger': `${props.stagger}s`,
      '--sf-duration': `${props.duration}s`,
      '--sf-distance': `${props.distance}%`,
      '--sf-stretch': props.stretch,
    }"
    :aria-label="props.text"
  >
    <span class="scroll-float-visual" aria-hidden="true">
      <template v-for="(piece, index) in pieces" :key="`${index}-${piece.text}`">
        <span v-if="piece.space" class="sf-space">&nbsp;</span>
        <span v-else class="sf-char" :style="{ '--i': index }">{{ piece.text }}</span>
      </template>
    </span>
  </component>
</template>

<style scoped>
.scroll-float {
  display: block;
  margin: 0;
}

.scroll-float-visual {
  display: inline-block;
  overflow: hidden;
  padding-bottom: 0.08em;
}

.sf-char {
  display: inline-block;
  transform: translateY(var(--sf-distance)) scaleY(var(--sf-stretch));
  transform-origin: 50% 0%;
  opacity: 0;
  transition:
    transform var(--sf-duration) cubic-bezier(0.2, 0.9, 0.2, 1),
    opacity calc(var(--sf-duration) * 0.7) ease-out;
  transition-delay: calc(var(--i) * var(--sf-stagger));
  will-change: transform, opacity;
}

.sf-space {
  display: inline-block;
}

.is-in .sf-char {
  transform: translateY(0) scaleY(1);
  opacity: 1;
}

@media (prefers-reduced-motion: reduce) {
  .sf-char {
    transform: none;
    opacity: 1;
    transition: none;
  }
}
</style>

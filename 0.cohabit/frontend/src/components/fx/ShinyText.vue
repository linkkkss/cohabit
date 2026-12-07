<script setup lang="ts">
/**
 * ShinyText（React Bits 移植）：文字表面扫过一道斜光。
 *
 * 用 background-clip: text 把渐变裁成文字形状，靠 background-position 移动光带，
 * 不依赖任何动画库。trigger="view" 时进入视口才点亮，避免首屏外无谓动画。
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    text: string
    color?: string
    shineColor?: string
    speed?: number
    angle?: number
    shineWidth?: number
    trigger?: 'loop' | 'hover' | 'view'
    delay?: number
  }>(),
  {
    color: 'inherit',
    shineColor: 'var(--coral)',
    speed: 3.6,
    angle: 110,
    shineWidth: 42,
    trigger: 'view',
    delay: 0.2,
  },
)

const root = ref<HTMLElement | null>(null)
const active = ref(props.trigger === 'loop')
let observer: IntersectionObserver | null = null

onMounted(() => {
  if (props.trigger !== 'view' || !root.value) return
  if (typeof IntersectionObserver === 'undefined') {
    active.value = true
    return
  }
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        active.value = true
        observer?.disconnect()
        observer = null
      }
    },
    { threshold: 0.35 },
  )
  observer.observe(root.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
})
</script>

<template>
  <span
    ref="root"
    class="shiny-text"
    :class="[`is-${props.trigger}`, { 'is-active': active }]"
    :style="{
      '--shiny-base': props.color === 'inherit' ? 'currentColor' : props.color,
      '--shiny-light': props.shineColor,
      '--shiny-speed': `${props.speed}s`,
      '--shiny-angle': `${props.angle}deg`,
      '--shiny-width': `${props.shineWidth}%`,
      '--shiny-delay': `${props.delay}s`,
    }"
    >{{ props.text }}</span
  >
</template>

<style scoped>
.shiny-text {
  display: inline-block;
  /* 渐变是从元素自己的盒子里裁出来的，行高太紧会把汉字的下半截一起裁掉 */
  padding-block: 0.14em;
  line-height: 1.5;
  color: var(--shiny-base);
  background-image: linear-gradient(
    var(--shiny-angle),
    var(--shiny-base) 0%,
    var(--shiny-base) 38%,
    var(--shiny-light) 50%,
    var(--shiny-base) 62%,
    var(--shiny-base) 100%
  );
  /* 渐变两端是同一个底色，所以可平铺：否则 background-position 一挪，
     盒子边缘会露出"没有背景"的透明区，文字就缺一块 */
  background-repeat: repeat;
  background-size: 260% 100%;
  background-position: 140% 0;
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.shiny-text.is-loop.is-active,
.shiny-text.is-view.is-active,
.shiny-text.is-hover:hover {
  animation: shiny-sweep var(--shiny-speed) var(--shiny-delay) linear infinite;
}

@keyframes shiny-sweep {
  from {
    background-position: 140% 0;
  }
  to {
    background-position: -140% 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .shiny-text {
    animation: none !important;
    -webkit-text-fill-color: currentColor;
    background-image: none;
  }
}
</style>

<script setup lang="ts">
/**
 * GradualBlur（React Bits 移植）：视口边缘的渐进模糊，滚动时慢慢「化开」。
 *
 * 由多层 backdrop-filter 叠出来：靠近边缘的层模糊更重、覆盖更窄，
 * 于是形成一条从清晰到失焦的斜坡，而不是一刀切的模糊条。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    position?: 'top' | 'bottom'
    height?: string
    strength?: number
    layers?: number
    tint?: string
    autoHide?: boolean
  }>(),
  {
    position: 'bottom',
    height: '5.5rem',
    strength: 1.6,
    layers: 5,
    tint: 'transparent',
    autoHide: true,
  },
)

const visible = ref(true)

const stack = computed(() => {
  const count = Math.min(Math.max(Math.round(props.layers), 1), 8)
  const maxBlur = Math.max(props.strength, 0) * 12
  return Array.from({ length: count }, (_, index) => {
    const ratio = (index + 1) / count
    const blur = maxBlur * ratio * ratio
    const band = (1 - (index + 0.15) / count) * 100
    return {
      blur: `${blur.toFixed(2)}px`,
      start: `${Math.max(0, band).toFixed(2)}%`,
    }
  })
})

const gradient = computed(() => (props.position === 'bottom' ? 'to top' : 'to bottom'))

let frame = 0

function update() {
  frame = 0
  if (!props.autoHide) {
    visible.value = true
    return
  }
  const doc = document.documentElement
  const offset = window.scrollY
  const limit = doc.scrollHeight - window.innerHeight
  const room = props.position === 'bottom' ? limit - offset : offset
  visible.value = room > 8
}

function onScroll() {
  if (frame) return
  frame = requestAnimationFrame(update)
}

onMounted(() => {
  update()
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('resize', onScroll)
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('resize', onScroll)
  if (frame) cancelAnimationFrame(frame)
  frame = 0
})
</script>

<template>
  <div
    class="gradual-blur"
    :class="`is-${props.position}`"
    :data-hidden="visible ? undefined : ''"
    :style="{ '--gb-height': props.height, '--gb-tint': props.tint }"
    aria-hidden="true"
  >
    <span
      v-for="(layer, index) in stack"
      :key="index"
      class="gradual-blur-layer"
      :style="{
        backdropFilter: `blur(${layer.blur})`,
        WebkitBackdropFilter: `blur(${layer.blur})`,
        maskImage: `linear-gradient(${gradient}, #000 ${layer.start}, transparent 100%)`,
        WebkitMaskImage: `linear-gradient(${gradient}, #000 ${layer.start}, transparent 100%)`,
      }"
    />
    <span class="gradual-blur-tint" />
  </div>
</template>

<style scoped>
.gradual-blur {
  position: fixed;
  right: 0;
  left: 0;
  z-index: 15;
  height: var(--gb-height);
  pointer-events: none;
  transition: opacity 0.28s ease;
}

.gradual-blur.is-bottom {
  bottom: 0;
}

.gradual-blur.is-top {
  top: var(--shell-header-h, 0px);
}

.gradual-blur[data-hidden] {
  opacity: 0;
}

.gradual-blur-layer {
  position: absolute;
  inset: 0;
}

.gradual-blur-tint {
  position: absolute;
  inset: 0;
  background: var(--gb-tint);
}

@media (prefers-reduced-motion: reduce) {
  .gradual-blur {
    transition: none;
  }
}
</style>

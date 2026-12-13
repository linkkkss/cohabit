<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watchEffect } from 'vue'
import {
  createLanyard,
  type LanyardAnchor,
  type LanyardFinish,
  type LanyardHandle,
  type LanyardImageFit,
  type LanyardMetal,
  type LanyardOrientation,
  type LanyardSettings,
} from './lanyard-engine'

/**
 * 吊牌（React Bits <Lanyard /> 的 Vue 版）：一张卡挂在织带上，
 * 可拖拽、可翻面，空闲时随风轻摆。真正的 three.js 场景在 lanyard-engine.ts 里。
 */
const props = withDefaults(
  defineProps<{
    frontImage?: string
    backImage?: string
    imageFit?: LanyardImageFit
    cardColor?: string
    orientation?: LanyardOrientation
    finish?: LanyardFinish
    cornerRadius?: number
    size?: number
    anchor?: LanyardAnchor
    strapLength?: number
    strapImage?: string
    strapColor?: string
    strapWidth?: number
    metal?: LanyardMetal
    gravity?: number
    damping?: number
    elasticity?: number
    breeze?: number
    interactive?: boolean
    intro?: boolean
    label?: string
  }>(),
  {
    imageFit: 'cover',
    cardColor: '#ffffff',
    orientation: 'portrait',
    finish: 'glossy',
    cornerRadius: 0.3,
    size: 0.6,
    anchor: 'center',
    strapLength: 0.5,
    strapColor: '#111111',
    strapWidth: 0.65,
    metal: 'silver',
    gravity: 1,
    damping: 0.5,
    elasticity: 0.5,
    breeze: 0.5,
    interactive: true,
    intro: true,
    label: '吊牌',
  },
)

const container = ref<HTMLDivElement | null>(null)
let handle: LanyardHandle | null = null

const readSettings = (): LanyardSettings => ({
  frontImage: props.frontImage,
  backImage: props.backImage,
  imageFit: props.imageFit,
  cardColor: props.cardColor,
  orientation: props.orientation,
  finish: props.finish,
  cornerRadius: props.cornerRadius,
  size: props.size,
  anchor: props.anchor,
  strapLength: props.strapLength,
  strapImage: props.strapImage,
  strapColor: props.strapColor,
  strapWidth: props.strapWidth,
  metal: props.metal,
  gravity: props.gravity,
  damping: props.damping,
  elasticity: props.elasticity,
  breeze: props.breeze,
  interactive: props.interactive,
  intro: props.intro,
})

onMounted(() => {
  if (!container.value) return
  handle = createLanyard(container.value, readSettings)
})

// 参数一变就让引擎重新套用（和 React 版每次 render 后 apply 的语义一致）
watchEffect(() => {
  // 读一遍所有 props，建立依赖
  void [props.frontImage, props.backImage, props.imageFit, props.cardColor, props.orientation, props.finish]
  void [props.cornerRadius, props.size, props.anchor, props.strapLength, props.strapImage, props.strapColor]
  void [props.strapWidth, props.metal, props.gravity, props.damping, props.elasticity, props.breeze]
  void [props.interactive, props.intro]
  handle?.apply()
})

onBeforeUnmount(() => {
  handle?.dispose()
  handle = null
})
</script>

<template>
  <div ref="container" class="lanyard" role="img" :aria-label="label" />
</template>

<style scoped>
.lanyard {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
}

.lanyard :deep(.lanyard-canvas) {
  display: block;
  width: 100%;
  height: 100%;
}
</style>

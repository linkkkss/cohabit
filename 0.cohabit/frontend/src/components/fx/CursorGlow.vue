<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

/**
 * 鼠标高光：一片暖色柔光跟着指针走，带一点惯性，像一盏小灯照在纸面上。
 * - 只在细指针设备上启用；触屏 / prefers-reduced-motion 直接不启用。
 * - 挂进 top layer（popover），弹层打开时也能看见。
 * - 不再画那圈光环和中心点：指针本身的箭头已经够明确了。
 */
const host = ref<HTMLElement | null>(null)
const halo = ref<HTMLElement | null>(null)

let raf = 0
let targetX = 0
let targetY = 0
let haloX = 0
let haloY = 0
let enabled = false

function onMove(event: PointerEvent) {
  targetX = event.clientX
  targetY = event.clientY
}

function tick() {
  raf = requestAnimationFrame(tick)
  if (!enabled) return
  haloX += (targetX - haloX) * 0.22
  haloY += (targetY - haloY) * 0.22
  if (halo.value) {
    halo.value.style.transform = `translate3d(${haloX}px, ${haloY}px, 0)`
  }
}

function enable() {
  const fine = window.matchMedia('(pointer: fine)').matches
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  enabled = fine && !reduced
  const node = host.value
  if (!node) return
  node.classList.toggle('is-off', !enabled)
  if (enabled && typeof node.showPopover === 'function') {
    try {
      node.showPopover()
    } catch {
      /* 已经打开 */
    }
  }
}

onMounted(() => {
  enable()
  window.addEventListener('pointermove', onMove, { passive: true })
  raf = requestAnimationFrame(tick)
})

onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  window.removeEventListener('pointermove', onMove)
})
</script>

<template>
  <Teleport to="body">
    <div ref="host" popover="manual" class="cursor-glow is-off" aria-hidden="true">
      <div ref="halo" class="cursor-glow__halo" />
    </div>
  </Teleport>
</template>

<style scoped>
.cursor-glow {
  position: fixed;
  inset: 0;
  z-index: 95;
  width: 100vw;
  height: 100vh;
  max-width: none;
  max-height: none;
  margin: 0;
  padding: 0;
  border: 0;
  background: transparent;
  overflow: visible;
  pointer-events: none;
}

.cursor-glow.is-off {
  display: none;
}

/* 暖色柔光：直径 132px（原来 360），就是贴着光标的一小片暖色 */
.cursor-glow__halo {
  position: absolute;
  left: -66px;
  top: -66px;
  width: 132px;
  height: 132px;
  border-radius: 50%;
  background: radial-gradient(
    circle,
    rgba(255, 150, 40, 0.17) 0%,
    rgba(255, 150, 40, 0.06) 38%,
    rgba(255, 150, 40, 0) 62%
  );
  will-change: transform;
}
</style>

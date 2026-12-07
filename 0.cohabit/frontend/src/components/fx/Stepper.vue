<script setup lang="ts">
/**
 * Stepper（React Bits Stepper 的 Vue 版）：四步问卷的进度步进器。
 *
 * 节点用方框代替圆点，连线的进度块从左边一路长到当前步；
 * 当前节点有一道细高光扫过，和骨架屏的斜光同一个语汇。
 * 窄屏自动改成竖排，连线走左侧。
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    steps: { key: string; title: string; summary?: string }[]
    current: number
    ariaLabel?: string
  }>(),
  { ariaLabel: '填写进度' },
)

const emit = defineEmits<{ select: [step: number] }>()

const total = computed(() => Math.max(props.steps.length, 1))
const fill = computed(() => {
  const index = Math.min(Math.max(props.current, 1), total.value)
  if (total.value === 1) return 100
  return ((index - 1) / (total.value - 1)) * 100
})

function stateOf(index: number) {
  const step = index + 1
  if (step === props.current) return 'is-current'
  if (step < props.current) return 'is-done'
  return 'is-todo'
}
</script>

<template>
  <div class="stepper" :aria-label="props.ariaLabel" role="group">
    <span class="stepper-rail" aria-hidden="true">
      <span class="stepper-rail-fill" :style="{ '--fill': `${fill}%` }" />
    </span>
    <ol class="stepper-list">
      <li v-for="(item, index) in props.steps" :key="item.key" class="stepper-item" :class="stateOf(index)">
        <button
          type="button"
          class="stepper-node"
          :aria-current="index + 1 === props.current ? 'step' : undefined"
          @click="emit('select', index + 1)"
        >
          <span class="stepper-index">{{ index + 1 }}</span>
        </button>
        <span class="stepper-text">
          <strong>{{ item.title }}</strong>
          <span v-if="item.summary" class="stepper-summary">{{ item.summary }}</span>
        </span>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.stepper {
  position: relative;
  margin: 0 0 20px;
}

.stepper-rail {
  position: absolute;
  top: 15px;
  right: 6px;
  left: 6px;
  height: 2px;
  background: var(--line-strong, #cdb28c);
}

.stepper-rail-fill {
  display: block;
  width: var(--fill, 0%);
  height: 100%;
  background: var(--coral, #ff8a00);
  transition: width 420ms cubic-bezier(0.22, 1, 0.36, 1);
}

.stepper-list {
  position: relative;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.stepper-item {
  display: grid;
  gap: 8px;
  justify-items: start;
}

.stepper-node {
  position: relative;
  display: grid;
  width: 30px;
  height: 30px;
  padding: 0;
  place-items: center;
  overflow: hidden;
  border: 1.5px solid var(--ink, #363636);
  border-radius: 4px;
  background: var(--paper-raised, #fffaf1);
  color: var(--ink, #363636);
  font: inherit;
  font-size: 13px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}

.stepper-item.is-done .stepper-node {
  background: var(--coral, #ff8a00);
  color: #2a1a05;
}

.stepper-item.is-current .stepper-node {
  background: var(--ink, #363636);
  color: var(--paper, #fffaf1);
  box-shadow: 3px 3px 0 var(--coral, #ff8a00);
}

.stepper-item.is-current .stepper-node::after {
  content: '';
  position: absolute;
  inset: -40% -120%;
  background: linear-gradient(100deg, transparent 40%, rgb(255 255 255 / 42%) 50%, transparent 60%);
  animation: step-sweep 2.6s ease-in-out infinite;
}

.stepper-index {
  position: relative;
  z-index: 1;
}

.stepper-text {
  display: grid;
  gap: 2px;
}

.stepper-text strong {
  font-size: 13px;
  font-weight: 650;
  line-height: 1.3;
}

.stepper-summary {
  color: var(--muted, #6f6252);
  font-size: 11.5px;
  line-height: 1.45;
}

.stepper-item.is-todo .stepper-text strong {
  color: var(--muted, #6f6252);
}

.stepper-node:focus-visible {
  outline: 2px solid var(--coral, #ff8a00);
  outline-offset: 2px;
}

@keyframes step-sweep {
  0%,
  55% {
    transform: translateX(-60%);
  }
  85%,
  100% {
    transform: translateX(60%);
  }
}

@media (max-width: 719px) {
  .stepper-rail {
    top: 6px;
    bottom: 6px;
    left: 15px;
    width: 2px;
    height: auto;
  }

  .stepper-rail-fill {
    width: 100%;
    height: var(--fill, 0%);
    transition: height 420ms cubic-bezier(0.22, 1, 0.36, 1);
  }

  .stepper-list {
    grid-template-columns: 1fr;
    gap: 14px;
  }

  .stepper-item {
    grid-template-columns: 30px 1fr;
    align-items: center;
    justify-items: stretch;
    column-gap: 12px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .stepper-rail-fill {
    transition: none;
  }

  .stepper-item.is-current .stepper-node::after {
    animation: none;
    opacity: 0;
  }
}
</style>

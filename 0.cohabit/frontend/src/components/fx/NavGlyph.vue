<script setup lang="ts">
import { computed } from 'vue'
import { NAV_ICONS, iconKey } from './navIcons'

/** 导航图标：Dock 与胶囊导航共用，保证两处永远同一套形状。 */
const props = withDefaults(
  defineProps<{
    name: string
    /** 描边粗细，胶囊里用 1.6，Dock 里用 1.8 */
    strokeWidth?: number
  }>(),
  { strokeWidth: 1.8 },
)

const icon = computed(() => NAV_ICONS[iconKey(props.name)])
</script>

<template>
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    :stroke-width="strokeWidth"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <rect v-for="(r, i) in icon.rects" :key="'r' + i" :x="r[0]" :y="r[1]" :width="r[2]" :height="r[3]" :rx="r[4]" />
    <circle v-for="(c, i) in icon.circles" :key="'c' + i" :cx="c[0]" :cy="c[1]" :r="c[2]" />
    <ellipse v-for="(e, i) in icon.ellipses" :key="'e' + i" :cx="e[0]" :cy="e[1]" :rx="e[2]" :ry="e[3]" />
    <path v-for="(d, i) in icon.paths" :key="'p' + i" :d="d" />
  </svg>
</template>

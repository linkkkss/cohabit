<script setup lang="ts">
/**
 * 根组件：先把页面级骨架屏立起来，等首个路由（连同守卫里的登录态恢复）
 * 真正就绪，再换成真正的外壳，避免白屏空档。
 */
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import PageSkeleton from '@/components/fx/PageSkeleton.vue'
import AppShell from '@/layouts/AppShell.vue'

const router = useRouter()
const ready = ref(false)

onMounted(() => {
  void router.isReady().then(() => {
    ready.value = true
  })
})
</script>

<template>
  <PageSkeleton v-if="!ready" />
  <AppShell v-else />
</template>

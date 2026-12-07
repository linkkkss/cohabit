<script setup lang="ts">
import RoomSquare from '@/components/rooms/RoomSquare.vue'

/**
 * 寝室广场首页（docs/05 §7.2）：只列 `RECRUITING` 且有空位的寝室，
 * 卡片显示编号、标题、人数/容量、状态、标签；没有联系方式，也没有加入按钮。
 */
</script>

<template>
  <div class="plaza-view container">
    <header class="page-head">
      <div>
        <p class="eyebrow">Plaza</p>
        <h1>寝室广场</h1>
        <p>只展示同学院、同性别、仍在招募的寝室；点开一块看这间寝室的情况。</p>
      </div>
    </header>

    <RoomSquare />
  </div>
</template>

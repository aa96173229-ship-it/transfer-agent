<script setup>
import { userContext } from '../stores/userContext'

defineProps({
  targetDept: {
    type: String,
    required: true
  }
})
</script>

<template>
  <section class="card">
    <h2 class="card-title">備審資料檢查清單</h2>
    <p class="card-desc">整理 {{ targetDept }} 所需的歷年成績單、自傳、讀書計畫與面試重點。</p>
    <div class="placeholder-box">備審資料檢核清單區塊</div>
  </section>
</template>
<script setup>
defineProps({
  targetDept: {
    type: String,
    required: true
  }
})
</script>

<template>
  <section class="card">
    <h2 class="card-title">跨系資格分析結果</h2>
    <p class="card-desc">目前顯示預設情境（資管二年級 → {{ targetDept }}）的比對結果。</p>
    <div class="placeholder-box">
      分析卡片區塊（可接上後端規則引擎回傳的轉系／輔系／雙主修資格比較）
    </div>
  </section>
</template>
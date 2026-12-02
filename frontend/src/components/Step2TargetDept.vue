<script setup>
defineProps({
  modelValue: {
    type: String,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <section class="card">
    <h2 class="card-title">選擇目標科系</h2>
    <p class="card-desc">選擇你想申請轉系、輔系或雙主修的科系，系統將比對該系最新規定。</p>
    <select
      :value="modelValue"
      class="dark-select"
      @change="emit('update:modelValue', $event.target.value)"
    >
      <option value="資訊工程學系">資訊工程學系</option>
      <option value="電機工程學系">電機工程學系</option>
      <option value="企業管理學系">企業管理學系</option>
    </select>
  </section>
</template>
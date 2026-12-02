<script setup>
import { ref } from 'vue'

defineProps({
  modelValue: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:modelValue'])
const uploadedFileName = ref('')

const handleFileUpload = (e) => {
  const file = e.target.files?.[0]
  if (file) uploadedFileName.value = file.name
}
</script>

<template>
  <section class="card highlight-card">
    <span class="badge-purple">AI 辨識成績單</span>
    <h2 class="card-title">歷年成績單</h2>
    <p class="card-desc">
      上傳成績單圖片或貼上文字，AI 只負責把它讀成科目清單；不及格科數、微積分學期數等欄位由程式計算。
    </p>

    <div class="upload-area">
      <label class="upload-btn">
        選擇成績單圖片 / PDF
        <input type="file" accept="image/*,.pdf" hidden @change="handleFileUpload" />
      </label>
      <span v-if="uploadedFileName" class="file-name">已選擇：{{ uploadedFileName }}</span>
    </div>

    <textarea
      :value="modelValue"
      class="dark-textarea"
      rows="5"
      placeholder="或直接貼上歷年成績單文字內容（例如：微積分(一) 85分、程式設計 90分...）"
      @input="emit('update:modelValue', $event.target.value)"
    ></textarea>
  </section>
</template>

<style scoped>
.highlight-card {
  border-color: #6d4aff;
  box-shadow: 0 0 0 1px rgba(109, 74, 255, 0.2);
}

.badge-purple {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 6px;
  background-color: rgba(139, 92, 246, 0.2);
  color: #c4b5fd;
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 12px;
}

.upload-area {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.upload-btn {
  display: inline-block;
  padding: 8px 16px;
  border-radius: 8px;
  background-color: #1e293b;
  border: 1px solid #334155;
  color: #e2e8f0;
  font-size: 14px;
  cursor: pointer;
}

.upload-btn:hover {
  background-color: #334155;
}

.file-name {
  font-size: 13px;
  color: #60a5fa;
}
</style>
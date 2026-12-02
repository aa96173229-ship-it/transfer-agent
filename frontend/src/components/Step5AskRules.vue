<script setup>
import { ref } from 'vue'
import { userContext } from '../stores/userContext'

const props = defineProps({
  apiUrl: {
    type: String,
    required: true
  }
})

const userInput = ref('')
const isLoading = ref(false)
const messages = ref([
  { role: 'ai', text: '哈囉！我是校園規則導航助手，請問你想了解轉系、輔系、雙主修或相關條文規定嗎？' }
])

const sendMessage = async () => {
  const text = userInput.value.trim()
  if (!text || isLoading.value) return

  messages.value.push({ role: 'user', text })
  userInput.value = ''
  isLoading.value = true

  try {
    const res = await fetch(`${props.apiUrl}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 
        message: text,
        user_context: {
          profile: userContext.profile,
          stats: userContext.transcript.stats,
          courses: userContext.transcript.courses
        }
      })
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const data = await res.json()
    messages.value.push({ role: 'ai', text: data.reply })
  } catch (err) {
    messages.value.push({
      role: 'ai',
      text: `連線失敗：${err.message}。請確認後端伺服器已啟動。`
    })
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <section class="card">
    <h2 class="card-title">問規則・系辦（AI 助理）</h2>
    <p class="card-desc">直接詢問轉系門檻、修課規定或聯絡窗口，AI 會根據資料庫條文回答。</p>

    <div class="chat-box">
      <div
        v-for="(msg, idx) in messages"
        :key="idx"
        class="chat-msg"
        :class="msg.role"
      >
        <div class="bubble">{{ msg.text }}</div>
      </div>
      <div v-if="isLoading" class="chat-msg ai">
        <div class="bubble">查詢條文中...</div>
      </div>
    </div>

    <div class="chat-input-row">
      <input
        v-model="userInput"
        class="dark-input"
        placeholder="輸入你的問題，例如：資管轉資工需要什麼資格？"
        @keyup.enter="sendMessage"
      />
      <button class="send-btn" :disabled="isLoading" @click="sendMessage">送出</button>
    </div>
  </section>
</template>

<style scoped>
.chat-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 360px;
  overflow-y: auto;
  padding: 16px;
  background-color: #0b111b;
  border: 1px solid #1e293b;
  border-radius: 10px;
  margin-bottom: 14px;
}

.chat-msg {
  display: flex;
}

.chat-msg.user {
  justify-content: flex-end;
}

.chat-msg.ai {
  justify-content: flex-start;
}

.bubble {
  max-width: 75%;
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.5;
  white-space: pre-wrap;
}

.chat-msg.user .bubble {
  background-color: #2563eb;
  color: #ffffff;
}

.chat-msg.ai .bubble {
  background-color: #1e293b;
  color: #e2e8f0;
}

.chat-input-row {
  display: flex;
  gap: 10px;
  background-color: #1e293b;
  color: #e2e8f0;
}

.send-btn {
  padding: 0 20px;
  border: none;
  border-radius: 8px;
  background-color: #3b82f6;
  color: #ffffff;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}

.send-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
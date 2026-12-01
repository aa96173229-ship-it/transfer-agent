<script setup>
import { ref } from 'vue'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const userInput = ref('')
const isLoading = ref(false)
const messages = ref([
  { role: 'ai', text: '哈囉！我是轉系諮詢 AI 助理，請問你想了解哪個科系的轉系資格、書審或面試準備呢？' }
])

const sendMessage = async () => {
  const text = userInput.value.trim()
  if (!text || isLoading.value) return

  // 1. 先把使用者的訊息顯示在畫面上
  messages.value.push({ role: 'user', text })
  userInput.value = ''
  isLoading.value = true

  try {
    // 2. 呼叫後端 FastAPI 的 /api/chat
    const res = await fetch(`${API_URL}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text })
    })

    if (!res.ok) throw new Error(`伺服器錯誤 (${res.status})`)

    const data = await res.json()
    messages.value.push({ role: 'ai', text: data.reply })
  } catch (err) {
    messages.value.push({
      role: 'ai',
      text: `連線失敗：${err.message}。如果是第一次開啟，Render 伺服器可能正在喚醒中，請等 30 秒後再試一次！`
    })
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <div class="chat-container">
    <header class="chat-header">
      <h1>轉系諮詢 AI Agent</h1>
    </header>

    <main class="chat-box">
      <div
        v-for="(msg, index) in messages"
        :key="index"
        :class="['message', msg.role]"
      >
        <div class="bubble">{{ msg.text }}</div>
      </div>

      <div v-if="isLoading" class="message ai">
        <div class="bubble loading">AI 思考中...（若為首次喚醒約需 30 秒）</div>
      </div>
    </main>

    <form class="input-area" @submit.prevent="sendMessage">
      <input
        v-model="userInput"
        type="text"
        placeholder="輸入你的轉系問題..."
        :disabled="isLoading"
      />
      <button type="submit" :disabled="isLoading || !userInput.trim()">
        送出
      </button>
    </form>
  </div>
</template>

<style scoped>
.chat-container {
  max-width: 720px;
  margin: 2rem auto;
  height: 85vh;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  align-self: center;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  overflow: hidden;
  font-family: system-ui, -apple-system, sans-serif;
  background: #fff;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06);

  margin-bottom: 10rem;
}

.chat-header {
  background: #1e293b;
  color: white;
  padding: 1rem 1.5rem;
}

.chat-header h1 {
  margin: 0;
  font-size: 1.25rem;
}

.chat-box {
  flex: 1;
  padding: 1.5rem;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  background: #f8fafc;
}

.message {
  display: flex;
}

.message.user {
  justify-content: flex-end;
}

.message.ai {
  justify-content: flex-start;
}

.bubble {
  max-width: 80%;
  padding: 0.75rem 1rem;
  border-radius: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.message.user .bubble {
  background: #2563eb;
  color: white;
  border-bottom-right-radius: 2px;
}

.message.ai .bubble {
  background: white;
  color: #1e293b;
  border: 1px solid #e2e8f0;
  border-bottom-left-radius: 2px;
}

.loading {
  color: #64748b !important;
  font-style: italic;
}

.input-area {
  display: flex;
  padding: 1rem;
  gap: 0.5rem;
  border-top: 1px solid #e2e8f0;
  background: white;
}

.input-area input {
  flex: 1;
  padding: 0.75rem 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-size: 1rem;
  outline: none;
}

.input-area input:focus {
  border-color: #2563eb;
}

.input-area button {
  padding: 0.75rem 1.5rem;
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  cursor: pointer;
}

.input-area button:disabled {
  background: #94a3b8;
  cursor: not-allowed;
}
</style>

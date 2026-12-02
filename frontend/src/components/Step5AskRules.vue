<script setup>
import { ref, computed, nextTick } from 'vue'
import { userContext } from '../stores/userContext'

const props = defineProps({
  apiUrl: {
    type: String,
    required: true
  }
})

const emit = defineEmits(['prev'])

const MODE_TEXT_MAP = {
  transfer: '轉系',
  minor_double: '輔系／雙主修',
  interdisciplinary: '校學士／跨領域學分學程'
}

const currentContextSummary = computed(() => {
  const p = userContext.profile || {}
  const dept = p.currentDept || '未填原系'
  const grade = p.grade ? p.grade.split('（')[0] : '未填年級'
  const mode = MODE_TEXT_MAP[p.transferMode] || '轉系'
  const target = p.targetDept || '尚未選目標系'
  return `${dept} ${grade} ｜ ${mode} → ${target}`
})

// 依目前設定動態產生快捷提問
const quickPrompts = computed(() => {
  const p = userContext.profile || {}
  const target = p.targetDept || '目標學系'
  const mode = MODE_TEXT_MAP[p.transferMode] || '轉系'
  return [
    `請問${target}的${mode}申請門檻與審查標準是什麼？`,
    `依我目前的成績單，申請${target}有什麼缺口需要注意？`,
    `請給我${target}系辦與教務處註冊組的聯絡電話和信箱`
  ]
})

const userInput = ref('')
const isLoading = ref(false)
const chatBoxRef = ref(null)

const initialMessage = {
  role: 'ai',
  text: '哈囉！我是校園規則導航助手，已同步讀取你設定的年級、目標科系與成績單。\n請問你想了解轉系、輔系／雙主修門檻，還是系辦聯絡窗口呢？'
}

const messages = ref([{ ...initialMessage }])

const scrollToBottom = async () => {
  await nextTick()
  if (chatBoxRef.value) {
    chatBoxRef.value.scrollTop = chatBoxRef.value.scrollHeight
  }
}

// 安全轉換 **粗體** 與換行，避免畫面出現原始星號
const formatMessage = (raw) => {
  if (!raw) return ''
  const escaped = raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  return escaped
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(
      /(https?:\/\/[^\s<）)]+)/g,
      '<a href="$1" target="_blank" rel="noopener noreferrer" style="color: #7dd3fc; text-decoration: underline;">$1</a>'
    )
    .replace(/\n/g, '<br>')
}

const clearChat = () => {
  if (isLoading.value) return
  messages.value = [{ ...initialMessage }]
}

const sendMessage = async (presetText) => {
  const text = (typeof presetText === 'string' ? presetText : userInput.value).trim()
  if (!text || isLoading.value) return

  messages.value.push({ role: 'user', text })
  if (typeof presetText !== 'string') {
    userInput.value = ''
  }
  isLoading.value = true
  await scrollToBottom()

  try {
    const res = await fetch(`${props.apiUrl}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: text,
        user_context: {
          profile: userContext.profile,
          stats: userContext.transcript?.stats,
          courses: userContext.transcript?.courses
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
    await scrollToBottom()
  }
}

// 防止中文輸入法（注音/拼音）選字按 Enter 時提前送出
const handleEnterKey = (e) => {
  if (e.isComposing || e.keyCode === 229) return
  e.preventDefault()
  sendMessage()
}
</script>

<template>
  <div class="step5-wrapper">
    <section class="card">
      <!-- 頂部標題與目前帶入背景列 -->
      <div class="header-row">
        <div>
          <h2 class="card-title">問規則・系辦（AI 助理）</h2>
          <p class="card-desc">
            直接詢問轉系門檻、修課規定或聯絡窗口，AI 會嚴格根據資料庫條文與你的個人資料回答。
          </p>
        </div>

        <div class="header-tools">
          <span class="context-pill" :title="currentContextSummary">
            {{ currentContextSummary }}
          </span>
          <button
            type="button"
            class="clear-btn"
            :disabled="isLoading || messages.length <= 1"
            @click="clearChat"
          >
            清空對話
          </button>
        </div>
      </div>

      <!-- 對話紀錄視窗 -->
      <div ref="chatBoxRef" class="chat-box">
        <div
          v-for="(msg, idx) in messages"
          :key="idx"
          class="chat-msg"
          :class="msg.role"
        >
          <div class="msg-col">
            <span class="msg-sender">
              {{ msg.role === 'ai' ? 'AI 規則助理' : '你' }}
            </span>
            <div
              class="bubble"
              v-html="formatMessage(msg.text)"
            />
          </div>
        </div>

        <!-- AI 查詢中動態提示 -->
        <div v-if="isLoading" class="chat-msg ai">
          <div class="msg-col">
            <span class="msg-sender">AI 規則助理</span>
            <div class="bubble typing-bubble">
              <span class="dot" />
              <span class="dot" />
              <span class="dot" />
              <span class="typing-text">檢索資料庫條文中...</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 快捷提問膠囊 -->
      <div class="quick-prompts">
        <span class="quick-label">試試這樣問：</span>
        <button
          v-for="(q, qIdx) in quickPrompts"
          :key="qIdx"
          type="button"
          class="quick-chip"
          :disabled="isLoading"
          @click="sendMessage(q)"
        >
          {{ q }}
        </button>
      </div>

      <!-- 底部輸入列 -->
      <div class="chat-input-row">
        <input
          v-model="userInput"
          type="text"
          class="chat-input"
          placeholder="輸入你的問題，例如：資管轉資工需要什麼資格？（按 Enter 送出）"
          :disabled="isLoading"
          @keydown.enter="handleEnterKey"
        />
        <button
          type="button"
          class="send-btn"
          :disabled="isLoading || !userInput.trim()"
          @click="sendMessage()"
        >
          {{ isLoading ? '查詢中...' : '送出' }}
        </button>
      </div>
    </section>

    <!-- 底部導覽按鈕 -->
    <div class="step-actions">
      <button type="button" class="btn-prev" @click="emit('prev')">
        上一步
      </button>
    </div>
  </div>
</template>

<style scoped>
.step5-wrapper {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.card {
  background: #131824;
  border: 1px solid #222b3d;
  border-radius: 16px;
  padding: 28px 32px;
}

.header-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}

.card-title {
  margin: 0 0 8px;
  font-size: 1.25rem;
  font-weight: 700;
  color: #f1f5f9;
}

.card-desc {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.6;
  color: #94a3b8;
}

.header-tools {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.context-pill {
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.12);
  border: 1px solid rgba(56, 189, 248, 0.28);
  color: #7dd3fc;
  font-size: 0.8rem;
  font-weight: 600;
  max-width: 340px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.clear-btn {
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid #2a3447;
  background: #1a2233;
  color: #cbd5e1;
  font-size: 0.8rem;
  cursor: pointer;
  transition: background 0.15s ease;
}

.clear-btn:hover:not(:disabled) {
  background: #243047;
}

.clear-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* 對話框與自訂深色捲軸 */
.chat-box {
  display: flex;
  flex-direction: column;
  gap: 16px;
  height: 400px;
  overflow-y: auto;
  padding: 20px;
  background-color: #0b101b;
  border: 1px solid #1e293b;
  border-radius: 12px;
  margin-bottom: 14px;
}

.chat-box::-webkit-scrollbar {
  width: 6px;
}

.chat-box::-webkit-scrollbar-track {
  background: transparent;
}

.chat-box::-webkit-scrollbar-thumb {
  background: #283548;
  border-radius: 999px;
}

.chat-box::-webkit-scrollbar-thumb:hover {
  background: #3b4d68;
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

.msg-col {
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-width: 78%;
}

.chat-msg.user .msg-col {
  align-items: flex-end;
}

.chat-msg.ai .msg-col {
  align-items: flex-start;
}

.msg-sender {
  font-size: 0.75rem;
  color: #64748b;
  padding: 0 4px;
}

.bubble {
  padding: 12px 16px;
  border-radius: 14px;
  font-size: 0.92rem;
  line-height: 1.65;
  word-break: break-word;
}

.chat-msg.user .bubble {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #ffffff;
  border-bottom-right-radius: 4px;
}

.chat-msg.ai .bubble {
  background-color: #172033;
  border: 1px solid #243047;
  color: #e2e8f0;
  border-bottom-left-radius: 4px;
}

.chat-msg.ai .bubble :deep(strong) {
  color: #7dd3fc;
  font-weight: 700;
}

/* 載入動畫 */
.typing-bubble {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #94a3b8;
}

.typing-text {
  margin-left: 4px;
  font-size: 0.85rem;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: #60a5fa;
  animation: bounce 1.2s infinite ease-in-out;
}

.dot:nth-child(2) {
  animation-delay: 0.2s;
}

.dot:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes bounce {
  0%, 80%, 100% {
    transform: scale(0.6);
    opacity: 0.4;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}

/* 快捷提問列 */
.quick-prompts {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}

.quick-label {
  font-size: 0.8rem;
  color: #64748b;
}

.quick-chip {
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid #283548;
  background: #161e2e;
  color: #cbd5e1;
  font-size: 0.8rem;
  cursor: pointer;
  transition: all 0.15s ease;
}

.quick-chip:hover:not(:disabled) {
  border-color: #38bdf8;
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.1);
}

.quick-chip:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 底部輸入列（修正原本白框與留白問題） */
.chat-input-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.chat-input {
  flex: 1;
  height: 46px;
  padding: 0 16px;
  border-radius: 10px;
  border: 1px solid #2a3447;
  background-color: #0b101b;
  color: #f1f5f9;
  font-size: 0.92rem;
  outline: none;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.chat-input::placeholder {
  color: #64748b;
}

.chat-input:focus {
  border-color: #38bdf8;
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.15);
}

.chat-input:disabled {
  opacity: 0.6;
}

.send-btn {
  height: 46px;
  padding: 0 24px;
  border: none;
  border-radius: 10px;
  background: #38bdf8;
  color: #0f172a;
  font-size: 0.92rem;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
  transition: opacity 0.15s ease;
}

.send-btn:hover:not(:disabled) {
  opacity: 0.9;
}

.send-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* 底部導覽按鈕 */
.step-actions {
  display: flex;
  justify-content: flex-start;
}

.btn-prev {
  padding: 12px 22px;
  border-radius: 10px;
  border: 1px solid #2a3447;
  background: #1a2233;
  color: #e2e8f0;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
}

.btn-prev:hover {
  background: #232d42;
}

@media (max-width: 768px) {
  .card {
    padding: 20px;
  }
  .msg-col {
    max-width: 90%;
  }
}
</style>
<script setup>
import { ref, computed, nextTick } from 'vue'
import { userContext } from '../stores/userContext'

const props = defineProps({
  apiUrl: {
    type: String,
    required: true
  }
})

const isOpen = ref(false)
const userInput = ref('')
const isLoading = ref(false)
const chatBoxRef = ref(null)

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
    `${target}的${mode}門檻與審查標準？`,
    `依我的成績單，申請${target}有什麼缺口？`,
    `${target}系辦與註冊組聯絡方式`
  ]
})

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

const toggleWidget = async () => {
  isOpen.value = !isOpen.value
  if (isOpen.value) {
    await scrollToBottom()
  }
}

// 安全轉換 **粗體**、網址超連結與換行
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
      '<a href="$1" target="_blank" rel="noopener noreferrer" style="color: #7dd3fc; text-decoration: underline; word-break: break-all;">$1</a>'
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

// 防止中文輸入法選字按 Enter 時提前送出
const handleEnterKey = (e) => {
  if (e.isComposing || e.keyCode === 229) return
  e.preventDefault()
  sendMessage()
}
</script>

<template>
  <div class="floating-chat-root">
    <!-- 展開的浮動對話視窗 -->
    <Transition name="chat-pop">
      <section
        v-if="isOpen"
        class="chat-window"
        aria-label="問規則・系辦 AI 助理"
      >
        <!-- 頂部標題列 -->
        <header class="window-header">
          <div class="header-title-group">
            <h3 class="window-title">規則 AI 助理</h3>
            <span class="context-pill" :title="currentContextSummary">
              {{ currentContextSummary }}
            </span>
          </div>

          <div class="header-actions">
            <button
              type="button"
              class="icon-text-btn"
              title="清空對話紀錄"
              :disabled="isLoading || messages.length <= 1"
              @click="clearChat"
            >
              清空
            </button>
            <button
              type="button"
              class="close-btn"
              title="縮小視窗"
              aria-label="關閉對話視窗"
              @click="isOpen = false"
            >
              ✕
            </button>
          </div>
        </header>

        <!-- 對話紀錄捲動區 -->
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

        <!-- 快捷提問列 -->
        <div class="quick-prompts">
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
            placeholder="輸入問題（按 Enter 送出）..."
            :disabled="isLoading"
            @keydown.enter="handleEnterKey"
          />
          <button
            type="button"
            class="send-btn"
            :disabled="isLoading || !userInput.trim()"
            @click="sendMessage()"
          >
            {{ isLoading ? '...' : '送出' }}
          </button>
        </div>
      </section>
    </Transition>

    <!-- 右下角浮動開啟／收合按鈕 -->
    <button
      type="button"
      class="fab-trigger"
      :class="{ 'is-open': isOpen }"
      @click="toggleWidget"
    >
      <!-- <span class="fab-icon">{{ isOpen ? '✕' : '' }}</span> -->
      <span class="fab-label">{{ isOpen ? '收合助理' : 'AI 助理' }}</span>
    </button>
  </div>
</template>

<style scoped>
.floating-chat-root {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 9999;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  pointer-events: none;
}

/* 右下角浮動按鈕 */
.fab-trigger {
  pointer-events: auto;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 50px;
  padding: 0 20px;
  border-radius: 999px;
  border: 1px solid rgba(125, 211, 252, 0.35);
  background: linear-gradient(135deg, #0284c7, #2563eb);
  color: #ffffff;
  font-size: 0.92rem;
  font-weight: 700;
  box-shadow: 0 10px 28px rgba(2, 132, 199, 0.38);
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
}

.fab-trigger:hover {
  transform: translateY(-2px);
  box-shadow: 0 14px 32px rgba(2, 132, 199, 0.5);
}

.fab-trigger.is-open {
  background: #1e293b;
  border-color: #334155;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.4);
}

.fab-icon {
  font-size: 1rem;
  line-height: 1;
}

/* 浮動小視窗本體 */
.chat-window {
  pointer-events: auto;
  width: 420px;
  max-width: calc(100vw - 32px);
  height: 560px;
  max-height: calc(100vh - 104px);
  margin-bottom: 14px;
  display: flex;
  flex-direction: column;
  background: #131824;
  border: 1px solid #283548;
  border-radius: 18px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.65);
  overflow: hidden;
}

/* 頂部標題列 */
.window-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  padding: 14px 16px;
  background: #171e2e;
  border-bottom: 1px solid #222b3d;
  flex-shrink: 0;
}

.header-title-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.window-title {
  margin: 0;
  font-size: 1rem;
  font-weight: 700;
  color: #f1f5f9;
}

.context-pill {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.12);
  border: 1px solid rgba(56, 189, 248, 0.25);
  color: #7dd3fc;
  font-size: 0.74rem;
  font-weight: 600;
  max-width: 270px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.icon-text-btn {
  padding: 5px 10px;
  border-radius: 8px;
  border: 1px solid #2a3447;
  background: #1e2738;
  color: #cbd5e1;
  font-size: 0.75rem;
  cursor: pointer;
}

.icon-text-btn:hover:not(:disabled) {
  background: #28354c;
}

.icon-text-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.close-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: #94a3b8;
  font-size: 0.9rem;
  cursor: pointer;
}

.close-btn:hover {
  background: #243047;
  color: #f1f5f9;
}

/* 對話區 */
.chat-box {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  overflow-y: auto;
  padding: 16px;
  background-color: #0b101b;
}

.chat-box::-webkit-scrollbar {
  width: 5px;
}

.chat-box::-webkit-scrollbar-track {
  background: transparent;
}

.chat-box::-webkit-scrollbar-thumb {
  background: #283548;
  border-radius: 999px;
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
  gap: 4px;
  max-width: 85%;
}

.chat-msg.user .msg-col {
  align-items: flex-end;
}

.chat-msg.ai .msg-col {
  align-items: flex-start;
}

.msg-sender {
  font-size: 0.72rem;
  color: #64748b;
  padding: 0 4px;
}

.bubble {
  padding: 10px 14px;
  border-radius: 14px;
  font-size: 0.88rem;
  line-height: 1.6;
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
  gap: 5px;
  color: #94a3b8;
}

.typing-text {
  margin-left: 4px;
  font-size: 0.8rem;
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

/* 快捷提問膠囊 */
.quick-prompts {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 14px 6px;
  background: #131824;
  border-top: 1px solid #1e293b;
  overflow-x: auto;
  flex-shrink: 0;
}

.quick-prompts::-webkit-scrollbar {
  height: 4px;
}

.quick-prompts::-webkit-scrollbar-thumb {
  background: #283548;
  border-radius: 999px;
}

.quick-chip {
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid #283548;
  background: #161e2e;
  color: #cbd5e1;
  font-size: 0.76rem;
  white-space: nowrap;
  cursor: pointer;
  flex-shrink: 0;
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

/* 底部輸入列 */
.chat-input-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px 14px;
  background: #131824;
  flex-shrink: 0;
}

.chat-input {
  flex: 1;
  min-width: 0;
  height: 40px;
  padding: 0 12px;
  border-radius: 10px;
  border: 1px solid #2a3447;
  background-color: #0b101b;
  color: #f1f5f9;
  font-size: 0.88rem;
  outline: none;
  transition: border-color 0.15s ease;
}

.chat-input::placeholder {
  color: #64748b;
}

.chat-input:focus {
  border-color: #38bdf8;
}

.send-btn {
  height: 40px;
  padding: 0 16px;
  border: none;
  border-radius: 10px;
  background: #38bdf8;
  color: #0f172a;
  font-size: 0.86rem;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
}

.send-btn:hover:not(:disabled) {
  opacity: 0.9;
}

.send-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

/* 展開／收合動畫 */
.chat-pop-enter-active,
.chat-pop-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
  transform-origin: bottom right;
}

.chat-pop-enter-from,
.chat-pop-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.95);
}

@media (max-width: 480px) {
  .floating-chat-root {
    right: 16px;
    bottom: 16px;
  }
  .chat-window {
    height: 72vh;
  }
}
</style>
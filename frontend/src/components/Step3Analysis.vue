<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { userContext } from '../stores/userContext'

const props = defineProps({
  targetDept: {
    type: String,
    default: ''
  },
  apiUrl: {
    type: String,
    required: true
  }
})

const emit = defineEmits(['prev', 'next'])

const selectedDeptList = computed(() => {
  const list = userContext.profile.targetDepts
  if (Array.isArray(list) && list.length > 0) return list
  if (props.targetDept) return props.targetDept.split('、').filter(Boolean)
  return ['資訊工程學系']
})

const isAiLoading = ref(false)
const aiStatus = ref('idle') // 'idle' | 'loading' | 'success' | 'error'
const aiErrorMsg = ref('')
const comparisonRows = ref([])
const historyByDept = ref({})
const activeHistoryDept = ref('')
const aiPlainExplanation = ref('')
const aiActionBullets = ref([])
const aiRoadmapSteps = ref([])

const historyTabKeys = computed(() => {
  const aiKeys = Object.keys(historyByDept.value)
  if (aiKeys.length > 0) return aiKeys
  return selectedDeptList.value
})

watch(
  historyTabKeys,
  (newKeys) => {
    if (newKeys.length > 0 && !newKeys.includes(activeHistoryDept.value)) {
      activeHistoryDept.value = newKeys[0]
    }
  },
  { immediate: true }
)

const currentHistoryData = computed(() => {
  return historyByDept.value[activeHistoryDept.value] || null
})

const fetchAiAnalysis = async () => {
  if (!props.apiUrl || isAiLoading.value) return

  isAiLoading.value = true
  aiStatus.value = 'loading'
  aiErrorMsg.value = ''

  try {
    const res = await fetch(`${props.apiUrl}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_context: {
          profile: userContext.profile,
          stats: userContext.transcript?.stats,
          courses: userContext.transcript?.courses
        }
      })
    })

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}))
      throw new Error(errData.detail || `HTTP ${res.status}`)
    }

    const data = await res.json()
    comparisonRows.value = Array.isArray(data.comparison_rows) ? data.comparison_rows : []
    historyByDept.value =
      data.history_by_dept && typeof data.history_by_dept === 'object'
        ? data.history_by_dept
        : {}
    aiPlainExplanation.value = data.plain_explanation || ''
    aiActionBullets.value = Array.isArray(data.action_bullets) ? data.action_bullets : []
    aiRoadmapSteps.value = Array.isArray(data.roadmap_steps) ? data.roadmap_steps : []
    aiStatus.value = 'success'
  } catch (err) {
    console.error('AI 分析請求失敗：', err)
    aiStatus.value = 'error'
    aiErrorMsg.value = err.message
  } finally {
    isAiLoading.value = false
  }
}

onMounted(() => {
  fetchAiAnalysis()
})

const linkifyText = (raw) => {
  if (!raw) return ''
  const escaped = String(raw)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  return escaped.replace(
    /(https?:\/\/[^\s<）)]+)/g,
    '<a href="$1" target="_blank" rel="noopener noreferrer" class="source-anchor">$1</a>'
  )
}

// 當第 1、2 頁的關鍵設定改變時，自動重新向 AI 取得最新判斷
watch(
  () => [
    userContext.profile.currentDept,
    userContext.profile.targetDept,
    JSON.stringify(userContext.profile.targetDepts || []),
    userContext.profile.transferMode,
    userContext.profile.grade,
    userContext.profile.completedCredits,
    JSON.stringify(userContext.transcript?.stats || {})
  ],
  () => {
    fetchAiAnalysis()
  }
)
</script>

<template>
  <div class="step3-wrapper">
    <!-- 區塊一：路徑比較與資格判斷（全 AI + RAG 驅動） -->
    <section class="card">
      <div class="section-header-row">
        <div>
          <h2 class="card-title">路徑比較與資格判斷</h2>
          <p class="card-desc">
            由 AI 檢索資料庫條文並比對你的個人成績與申請管道即時生成。判斷與條文出處並列，標「依公告摘要」者為公告內容整理。
          </p>
        </div>

        <div class="status-controls">
          <span v-if="aiStatus === 'success'" class="status-tag is-ok">
            ● 已由 Gemini + 資料庫條文即時分析
          </span>
          <span v-else-if="aiStatus === 'loading'" class="status-tag is-loading">
            ● AI 檢索條文與比對成績中...
          </span>
          <span v-else-if="aiStatus === 'error'" class="status-tag is-err">
            ● AI 連線失敗（{{ aiErrorMsg }}）
          </span>

          <button
            type="button"
            class="refresh-btn"
            :disabled="isAiLoading"
            @click="fetchAiAnalysis"
          >
            {{ isAiLoading ? '分析中...' : '重新整理 AI 分析' }}
          </button>
        </div>
      </div>

      <!-- 載入中提示 -->
      <div v-if="isAiLoading && comparisonRows.length === 0" class="state-box">
        正在根據你設定的「{{ userContext.profile.targetDept }}」與成績單檢索 Neon 資料庫條文，請稍候...
      </div>

      <!-- 錯誤提示 -->
      <div v-else-if="aiStatus === 'error' && comparisonRows.length === 0" class="state-box is-error">
        無法取得 AI 分析結果（{{ aiErrorMsg }}）。請確認後端已更新並重新啟動 Docker 容器，再點右上角「重新整理 AI 分析」。
      </div>

      <!-- AI 生成的判斷表格 -->
      <div v-else class="judge-table">
        <div class="judge-header">
          <div>路徑</div>
          <div>初步判斷</div>
          <div>條件與提醒</div>
          <div>條文出處</div>
        </div>

        <div
          v-for="(row, rIdx) in comparisonRows"
          :key="row.id || rIdx"
          class="judge-row"
        >
          <!-- 欄 1：路徑 -->
          <div class="col-path">
            <div class="path-title">{{ row.pathTitle }}</div>
            <div class="path-sub">{{ row.pathSub }}</div>
          </div>

          <!-- 欄 2：初步判斷 -->
          <div class="col-status">
            <span class="status-pill" :class="`is-${row.statusType || 'amber'}`">
              {{ row.statusBadge }}
            </span>
            <div class="status-sub">{{ row.statusSub }}</div>
          </div>

          <!-- 欄 3：條件與提醒 -->
          <div class="col-conditions">
            <ul class="condition-list">
              <li
                v-for="(item, idx) in row.items"
                :key="idx"
                class="condition-item"
              >
                <span v-if="item.type === 'bullet'" class="icon-bullet">•</span>
                <span v-else-if="item.type === 'warn'" class="icon-warn">!</span>
                <span v-else-if="item.type === 'check'" class="icon-check">✓</span>
                <span v-else-if="item.type === 'cross'" class="icon-cross">✕</span>
                <span class="condition-text">{{ item.text }}</span>
              </li>
            </ul>
          </div>

          <!-- 欄 4：條文出處 -->
          <div class="col-citations">
            <div
              v-for="(cite, cIdx) in row.citations"
              :key="cIdx"
              class="citation-item"
            >
              <a
              v-if="cite.url"
              :href="cite.url"
              target="_blank"
              rel="noopener noreferrer"
              class="cite-title"
            >
              {{ cite.title }}
            </a>
            <span v-else class="cite-title">{{ cite.title }}</span>
              <span class="cite-meta">{{ cite.meta }}</span>
              <span v-if="cite.summary" class="cite-badge">依公告摘要</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 區塊二：歷年規定 -->
    <section class="card">
      <div class="history-header-row">
        <h2 class="card-title">
          歷年規定・{{ currentHistoryData?.shortName || activeHistoryDept || '查詢中' }}
        </h2>
        <div v-if="historyTabKeys.length > 1" class="dept-tabs">
          <button
            v-for="deptKey in historyTabKeys"
            :key="deptKey"
            type="button"
            class="dept-tab-btn"
            :class="{ 'is-active': activeHistoryDept === deptKey }"
            @click="activeHistoryDept = deptKey"
          >
            {{ historyByDept[deptKey]?.shortName || deptKey }}
          </button>
        </div>
      </div>

      <div v-if="isAiLoading && !currentHistoryData" class="state-box" style="margin-top: 12px;">
        AI 正在從 Neon 資料庫檢索「{{ activeHistoryDept }}」的歷年規定與公告條文...
      </div>

      <template v-else-if="currentHistoryData">
        <p class="card-desc">
          {{ currentHistoryData.intro }}
        </p>

        <div
          v-for="(block, bIdx) in currentHistoryData.blocks"
          :key="bIdx"
          class="history-block"
        >
          <h3 class="history-year">{{ block.yearTitle }}</h3>
          <p
            v-for="(line, lIdx) in block.lines"
            :key="lIdx"
            class="history-line"
          >
            {{ line }}
          </p>
          <div
            v-if="block.source"
            class="history-source"
            v-html="linkifyText(block.source)"
          />
        </div>
      </template>

      <div v-else class="state-box" style="margin-top: 12px;">
        尚無該科系的資料庫歷年規定，請確認後端連線後點擊上方「重新整理 AI 分析」。
      </div>
    </section>

    <!-- 區塊三：努力方向與建議路線 -->
    <section class="card">
      <div class="top-tag">建議・非官方規定</div>
      <h2 class="card-title">努力方向與建議路線</h2>
      <p class="card-desc">
        依你的目標與上面的規則推導出的建議，只供參考，每一步都附理由與對應條文。
      </p>

      <!-- AI 白話說明紫框 -->
      <div class="ai-box">
        <div class="ai-box-header">
          <span class="ai-badge">AI 白話說明</span>
        </div>
        <p class="ai-paragraph">
          {{ isAiLoading && !aiPlainExplanation ? 'AI 正在整理你的成績與條文白話說明...' : aiPlainExplanation }}
        </p>
        <div class="ai-disclaimer">這段只是把上方已算好的結果改寫成白話，沒有新增任何規定。</div>
      </div>

      <!-- AI 努力方向建議紫框 -->
      <div class="ai-box">
        <div class="ai-box-header">
          <span class="ai-badge">AI 努力方向建議</span>
        </div>
        <ul v-if="aiActionBullets.length" class="ai-bullet-list">
          <li v-for="(bullet, bIdx) in aiActionBullets" :key="bIdx">
            {{ bullet }}
          </li>
        </ul>
        <p v-else class="ai-paragraph">
          {{ isAiLoading ? '正在生成個人化努力方向...' : '尚無建議資料' }}
        </p>
        <div class="ai-disclaimer">AI 只依上方已算出的缺口與條件整理，沒有新增規定或門檻。</div>
      </div>

      <!-- 編號步驟建議 -->
      <!-- 編號步驟建議（由 AI 依申請管道與條文動態生成） -->
      <div v-if="aiRoadmapSteps.length" class="roadmap-list">
        <div
          v-for="(step, sIdx) in aiRoadmapSteps"
          :key="sIdx"
          class="roadmap-item"
        >
          <div class="roadmap-title">
            {{ sIdx + 1 }}. {{ step.title }}
          </div>
          <div v-if="step.reason" class="roadmap-reason">
            {{ step.reason }}
          </div>
        </div>
      </div>
      <p v-else class="card-desc" style="margin-top: 16px;">
        {{ isAiLoading ? 'AI 正在規劃建議步驟...' : '尚無步驟建議資料' }}
      </p>
    </section>

    <!-- 底部導覽按鈕 -->
    <div class="step-actions">
      <button type="button" class="btn-prev" @click="emit('prev')">
        上一步
      </button>
      <button type="button" class="btn-next" @click="emit('next')">
        下一步
      </button>
    </div>
  </div>
</template>

<style scoped>

a.cite-title {
  text-decoration: underline;
}

.history-source :deep(.source-anchor) {
  color: #60a5fa;
  text-decoration: underline;
  word-break: break-all;
}
.step3-wrapper {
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

.section-header-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.status-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.status-tag {
  font-size: 0.8rem;
  font-weight: 600;
}

.status-tag.is-ok {
  color: #34d399;
}

.status-tag.is-loading {
  color: #60a5fa;
}

.status-tag.is-err {
  color: #f87171;
}

.refresh-btn {
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid #2f3b52;
  background: #1a2233;
  color: #e2e8f0;
  font-size: 0.8rem;
  cursor: pointer;
}

.refresh-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.state-box {
  padding: 24px;
  border-radius: 12px;
  background: #0f141f;
  border: 1px dashed #2a3447;
  color: #94a3b8;
  font-size: 0.9rem;
  text-align: center;
}

.state-box.is-error {
  border-color: rgba(239, 68, 68, 0.4);
  color: #fca5a5;
}

.card-title {
  margin: 0 0 8px;
  font-size: 1.25rem;
  font-weight: 700;
  color: #f1f5f9;
}

.card-desc {
  margin: 0 0 12px;
  font-size: 0.9rem;
  line-height: 1.6;
  color: #94a3b8;
}

/* 區塊一：路徑比較表格 */
.judge-table {
  width: 100%;
}

.judge-header {
  display: grid;
  grid-template-columns: 170px 115px 1fr 270px;
  gap: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid #222b3d;
  font-size: 0.85rem;
  font-weight: 600;
  color: #94a3b8;
}

.judge-row {
  display: grid;
  grid-template-columns: 170px 115px 1fr 270px;
  gap: 16px;
  padding: 20px 0;
  border-bottom: 1px solid #1c2434;
}

.judge-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.path-title {
  font-size: 1rem;
  font-weight: 700;
  color: #f1f5f9;
  margin-bottom: 6px;
}

.path-sub {
  font-size: 0.82rem;
  line-height: 1.5;
  color: #94a3b8;
}

.col-status {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
}

.status-pill {
  display: inline-block;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  text-align: center;
  line-height: 1.35;
}

.status-pill.is-amber {
  background: rgba(245, 158, 11, 0.16);
  color: #fbbf24;
  border: 1px solid rgba(245, 158, 11, 0.35);
}

.status-pill.is-green {
  background: rgba(16, 185, 129, 0.16);
  color: #34d399;
  border: 1px solid rgba(16, 185, 129, 0.35);
}

.status-pill.is-red {
  background: rgba(239, 68, 68, 0.16);
  color: #f87171;
  border: 1px solid rgba(239, 68, 68, 0.35);
}

.status-sub {
  font-size: 0.8rem;
  color: #94a3b8;
  line-height: 1.4;
}

.condition-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.condition-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 0.88rem;
  line-height: 1.6;
  color: #e2e8f0;
}

.icon-bullet {
  color: #94a3b8;
  font-weight: 700;
  flex-shrink: 0;
}

.icon-warn {
  color: #f59e0b;
  font-weight: 800;
  flex-shrink: 0;
}

.icon-check {
  color: #34d399;
  font-weight: 800;
  flex-shrink: 0;
}

.icon-cross {
  color: #f87171;
  font-weight: 800;
  flex-shrink: 0;
}

.col-citations {
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 0.82rem;
  line-height: 1.45;
}

.citation-item {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px;
}

.cite-title {
  color: #60a5fa;
  font-weight: 600;
}

.cite-meta {
  color: #94a3b8;
}

.cite-badge {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(217, 119, 6, 0.25);
  color: #fbbf24;
  font-size: 0.72rem;
  font-weight: 600;
}

/* 區塊二：歷年規定 */
.history-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.dept-tabs {
  display: flex;
  gap: 8px;
}

.dept-tab-btn {
  padding: 6px 14px;
  border-radius: 999px;
  border: 1px solid #2b364d;
  background: #171e2e;
  color: #94a3b8;
  font-size: 0.82rem;
  cursor: pointer;
}

.dept-tab-btn.is-active {
  border-color: #60a5fa;
  background: rgba(59, 130, 246, 0.16);
  color: #93c5fd;
  font-weight: 600;
}

.history-block {
  padding: 18px 0;
  border-top: 1px solid #222b3d;
}

.history-block:last-child {
  padding-bottom: 0;
}

.history-year {
  margin: 0 0 10px;
  font-size: 1rem;
  font-weight: 700;
  color: #f1f5f9;
}

.history-line {
  margin: 0 0 6px;
  font-size: 0.9rem;
  line-height: 1.65;
  color: #e2e8f0;
}

.history-source {
  margin-top: 10px;
  font-size: 0.82rem;
  color: #94a3b8;
  text-decoration: underline;
}

/* 區塊三：努力方向與建議路線 */
.top-tag {
  display: inline-block;
  padding: 4px 10px;
  margin-bottom: 12px;
  border-radius: 6px;
  background: rgba(139, 92, 246, 0.18);
  border: 1px solid rgba(139, 92, 246, 0.35);
  color: #c4b5fd;
  font-size: 0.78rem;
  font-weight: 600;
}

.ai-box {
  background: rgba(88, 28, 135, 0.16);
  border: 1px solid rgba(139, 92, 246, 0.3);
  border-radius: 12px;
  padding: 18px 20px;
  margin-bottom: 16px;
}

.ai-box-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.ai-badge {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 6px;
  background: rgba(139, 92, 246, 0.28);
  color: #ddd6fe;
  font-size: 0.8rem;
  font-weight: 700;
}

.ai-paragraph {
  margin: 0 0 12px;
  font-size: 0.92rem;
  line-height: 1.7;
  color: #f1f5f9;
}

.ai-bullet-list {
  margin: 0 0 12px;
  padding-left: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 0.9rem;
  line-height: 1.6;
  color: #f1f5f9;
}

.ai-disclaimer {
  font-size: 0.8rem;
  color: #94a3b8;
}

.roadmap-list {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.roadmap-title {
  font-size: 0.95rem;
  font-weight: 700;
  color: #f1f5f9;
  margin-bottom: 4px;
}

.roadmap-reason {
  padding-left: 16px;
  font-size: 0.85rem;
  line-height: 1.6;
  color: #94a3b8;
}

/* 底部導覽按鈕 */
.step-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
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

.btn-next {
  padding: 12px 26px;
  border-radius: 10px;
  border: none;
  background: #7dd3fc;
  color: #0f172a;
  font-size: 0.95rem;
  font-weight: 700;
  cursor: pointer;
}

.btn-next:hover {
  opacity: 0.9;
}

@media (max-width: 960px) {
  .card {
    padding: 20px;
  }
  .judge-header {
    display: none;
  }
  .judge-row {
    grid-template-columns: 1fr;
    gap: 14px;
  }
}
</style>
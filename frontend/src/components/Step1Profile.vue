<script setup>
import { ref, computed, watch } from 'vue'
import { userContext } from '../stores/userContext' // 若路徑不同請微調

const emit = defineEmits(['next'])

const props = defineProps({
  apiUrl: { type: String, required: true },
  isBackendConnected: { type: Boolean, default: false }
})

const isMultiTargetSelected = computed(() => {
  return (userContext.profile.targetDepts || []).length > 1
})

// 個人資料設定（支援 App.vue 用 v-model:profile 同步，未傳入時會自動使用預設值）
const profile = userContext.profile

const gradeOptions = [
  '大一 (準備升大二)',
  '大二 (準備升大三)',
  '大三 (準備升大四)'
]

const deptOptions = [
  '資訊管理學系',
  '資訊工程學系',
  '電機工程學系',
  '財務金融學系',
  '企業管理學系',
  '經濟學系',
  '數學系',
]

const selectedFile = ref(null)
const isParsing = ref(false)
const parseSource = ref('') // 'manual' 或 'ai'
const errorMsg = ref('')
const showStats = ref(false)

// 表格資料（預設給一列空白方便直接輸入）
const rows = ref([
  { semester: '114-1', name: '', credits: 3, score: '' }
])

// 範例成績單（資管二年級）
const SAMPLE_COURSES = [
  { semester: '113-1', name: '微積分(一)', credits: 3, score: 78 },
  { semester: '113-1', name: '計算機概論', credits: 3, score: 88 },
  { semester: '113-1', name: '程式設計(一)', credits: 3, score: 92 },
  { semester: '113-2', name: '微積分(二)', credits: 3, score: 72 },
  { semester: '113-2', name: '程式設計(二)', credits: 3, score: 85 },
  { semester: '113-2', name: '管理學', credits: 3, score: 81 },
  { semester: '114-1', name: '資料結構', credits: 3, score: 84 },
  { semester: '114-1', name: '統計學', credits: 3, score: 55 }
]

const addRow = () => {
  const lastSemester = rows.value.length ? rows.value[rows.value.length - 1].semester : '114-1'
  rows.value.push({ semester: lastSemester, name: '', credits: 3, score: '' })
}

const removeRow = (index) => {
  rows.value.splice(index, 1)
  if (rows.value.length === 0) {
    addRow()
  }
}

const useSample = () => {
  selectedFile.value = null
  rows.value = SAMPLE_COURSES.map(item => ({ ...item }))
  parseSource.value = 'manual'
  showStats.value = true
  errorMsg.value = ''
}

const handleFileUpload = (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  if (file.size > 4 * 1024 * 1024) {
    errorMsg.value = '圖片大小不能超過 4MB'
    return
  }
  selectedFile.value = file
  errorMsg.value = ''
}

// 呼叫後端 Gemini 辨識圖片
const parseImageWithAI = async (file) => {
  const formData = new FormData()
  formData.append('file', file)

  const res = await fetch(`${props.apiUrl}/api/parse-transcript`, {
    method: 'POST',
    body: formData
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  const data = await res.json()
  return data.courses || []
}

// 過濾出表格內填寫完整的有效科目
const validCourses = computed(() => {
  return rows.value
    .filter(r => r.name.trim() !== '' && r.credits !== '' && r.score !== '')
    .map(r => ({
      semester: r.semester.trim() || '-',
      name: r.name.trim(),
      credits: Number(r.credits),
      score: Number(r.score)
    }))
    .filter(r => !Number.isNaN(r.credits) && !Number.isNaN(r.score))
})

// 點擊「辨識／計算成績單」
const handleParse = async () => {
  errorMsg.value = ''
  isParsing.value = true

  try {
    if (selectedFile.value && props.isBackendConnected) {
      const result = await parseImageWithAI(selectedFile.value)
      if (!Array.isArray(result) || result.length === 0) {
        errorMsg.value = 'AI 辨識完成，但沒有讀到任何科目資料，請確認圖片清晰度或直接手動填寫表格。'
      } else {
        rows.value = result
        parseSource.value = 'ai'
        showStats.value = true
      }
    } else if (validCourses.value.length > 0) {
      parseSource.value = 'manual'
      showStats.value = true
    } else {
      errorMsg.value = '請先上傳成績單圖片，或在右側表格至少填寫一筆完整科目（科目、學分、成績）'
    }
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    isParsing.value = false
  }
}

// 統一由程式計算統計欄位（即時連動表格修改）
const stats = computed(() => {
  const list = validCourses.value
  if (!list.length) return null

  const totalCredits = list.reduce((sum, c) => sum + c.credits, 0)
  const weightedSum = list.reduce((sum, c) => sum + c.score * c.credits, 0)
  const avgScore = totalCredits ? (weightedSum / totalCredits).toFixed(2) : '0.00'
  const failedCount = list.filter(c => c.score < 60).length
  const calculusSemesters = list.filter(c => c.name.includes('微積分') && c.score >= 60).length

  return { totalCredits, avgScore, failedCount, calculusSemesters }
})

watch(
  [stats, validCourses],
  ([newStats, newCourses]) => {
    userContext.transcript.stats = newStats
    userContext.transcript.courses = newCourses
  },
  { immediate: true, deep: true }
)
</script>

<template>
  <!-- 個人資料設定卡片 -->
  <section class="card profile-card">
    <h2 class="card-title">個人資料設定</h2>
    <p class="card-desc">
      先選擇你的就讀條件，後面幾個頁面會根據這些條件計算轉系資格與學分。
    </p>

    <div class="profile-grid">
      <div class="profile-field">
        <label class="profile-label">目前年級</label>
        <select v-model="profile.grade" class="dark-control">
          <option v-for="g in gradeOptions" :key="g" :value="g">{{ g }}</option>
        </select>
      </div>

      <div class="profile-field">
        <label class="profile-label">目前就讀科系</label>
        <select v-model="profile.currentDept" class="dark-control">
          <option v-for="d in deptOptions" :key="d" :value="d">{{ d }}</option>
        </select>
      </div>

      <div class="profile-field">
        <label class="profile-label">目標科系</label>
        <select v-model="profile.targetDept" class="dark-control">
          <option value="">請選擇目標科系</option>

          <!-- 若在第 2 頁複選了多個科系，動態顯示彙整選項，切回單選則自動覆蓋 -->
          <option
            v-if="isMultiTargetSelected"
            :value="profile.targetDept"
          >
            {{ profile.targetDept }}（已於第 2 頁複選）
          </option>

          <option
            v-for="dept in deptOptions"
            :key="dept"
            :value="dept"
            :disabled="dept === profile.currentDept"
          >
            {{ dept }}{{ dept === profile.currentDept ? '（目前就讀，不可選）' : '' }}
          </option>
        </select>
      </div>

      <div class="profile-field">
        <label class="profile-label">目前累積學分（不含本學期）</label>
        <input
          v-model.number="profile.completedCredits"
          type="number"
          min="0"
          max="200"
          class="dark-control"
          placeholder="18"
        />
      </div>
    </div>
  </section>

  <!-- 歷年成績單卡片 -->
  <section class="card highlight-card">
    <span class="badge-purple">AI 辨識成績單</span>
    <h2 class="card-title">歷年成績單</h2>
    <p class="card-desc">
      上傳成績單圖片或直接在表格填寫，AI 只負責把圖片讀成科目清單；不及格科數、微積分學期數等欄位由程式計算。
    </p>

    <!-- 綠色隱私保證區塊 -->
    <div class="privacy-box">
      <div class="privacy-title">隱私保證：你的成績資料不會被儲存，也不會外流到其他地方</div>
      <ul>
        <li>成績單只在這次辨識時於記憶體中處理，<strong>不會存進資料庫、不會存成檔案、不會寫入紀錄</strong>，關掉頁面或重新整理就消失。</li>
        <li>本系統不會把你的成績提供給任何第三方，也不會公開到交流區。</li>
        <li>手動填寫的表格資料只在本機瀏覽器由程式計算，<strong>完全不呼叫任何 AI 服務</strong>。</li>
        <li>請先遮住姓名與學號再上傳圖片；系統也會要求 AI 不要輸出個人識別資訊。</li>
      </ul>
    </div>

    <!-- 左右雙欄：左側上傳圖片 + 右側可編輯表格 -->
    <div class="input-grid">
      <div class="input-col">
        <label class="field-label">上傳圖片（PNG／JPG，4MB 內）</label>
        <div class="file-box">
          <label class="file-btn" :class="{ disabled: !isBackendConnected }">
            選擇檔案
            <input
              type="file"
              accept="image/png,image/jpeg"
              hidden
              :disabled="!isBackendConnected"
              @change="handleFileUpload"
            />
          </label>
          <span class="file-status">
            {{ selectedFile ? selectedFile.name : '未選擇任何檔案' }}
          </span>
        </div>
        <p v-if="!isBackendConnected" class="hint-text">
          後端未連線，目前僅可使用右側表格手動輸入或範例成績單。
        </p>
      </div>

      <div class="input-col">
        <div class="table-header-row">
          <label class="field-label" style="margin-bottom: 0;">或直接填寫成績表格</label>
          <button type="button" class="add-row-btn" @click="addRow">+ 新增科目</button>
        </div>

        <div class="table-wrapper">
          <table class="edit-table">
            <thead>
              <tr>
                <th style="width: 22%;">學期</th>
                <th style="width: 40%;">科目名稱</th>
                <th style="width: 15%;">學分</th>
                <th style="width: 15%;">成績</th>
                <th style="width: 8%;"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, idx) in rows" :key="idx">
                <td>
                  <input v-model="row.semester" type="text" class="cell-input" placeholder="114-1" />
                </td>
                <td>
                  <input v-model="row.name" type="text" class="cell-input" placeholder="計算機概論" />
                </td>
                <td>
                  <input v-model.number="row.credits" type="number" min="0" max="10" class="cell-input" placeholder="3" />
                </td>
                <td>
                  <input v-model.number="row.score" type="number" min="0" max="100" class="cell-input" placeholder="85" />
                </td>
                <td class="del-cell">
                  <button type="button" class="del-btn" title="刪除此列" @click="removeRow(idx)">✕</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- 錯誤提示 -->
    <p v-if="errorMsg" class="error-text">{{ errorMsg }}</p>

    <!-- 底部操作按鈕 -->
    <div class="action-row">
      <button type="button" class="sample-btn" @click="useSample">使用範例成績單（資管二年級）</button>
      <button type="button" class="primary-btn" :disabled="isParsing" @click="handleParse">
        {{ isParsing ? '辨識中...' : (selectedFile && isBackendConnected ? 'AI 辨識圖片' : '計算成績統計') }}
      </button>
    </div>

    <!-- 程式統計區 -->
    <div v-if="showStats && stats" class="result-section">
      <div class="result-header">
        <span>統計完成（來源：{{ parseSource === 'ai' ? 'Gemini 圖片辨識（可直接在上方表格微調）' : '本機表格計算（免 AI）' }}）</span>
      </div>

      <div class="stats-grid">
        <div class="stat-item">
          <span class="stat-label">加權平均</span>
          <span class="stat-value">{{ stats.avgScore }}</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">總學分數</span>
          <span class="stat-value">{{ stats.totalCredits }}</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">不及格科數</span>
          <span class="stat-value" :class="{ danger: stats.failedCount > 0 }">{{ stats.failedCount }}</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">微積分通過學期數</span>
          <span class="stat-value">{{ stats.calculusSemesters }}</span>
        </div>
      </div>
    </div>

    <!-- 底部導覽按鈕 -->
    <div class="step-actions">
      <button type="button" class="btn-next" @click="emit('next')">
        下一步
      </button>
    </div>
  </section>
</template>

<style scoped>
/* 個人資料設定卡片樣式 */

.card{
  padding: 1rem;
}

.profile-card {
  margin-bottom: 20px;
}

.profile-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px 20px;
  margin-top: 16px;
}

.profile-field {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.profile-label {
  font-size: 13px;
  color: #94a3b8;
  font-weight: 500;
}

.dark-control {
  width: 100%;
  padding: 10px 12px;
  background-color: #0b111b;
  border: 1px solid #1e293b;
  border-radius: 8px;
  color: #f8fafc;
  font-size: 14px;
  outline: none;
  box-sizing: border-box;
}

.dark-control:focus {
  border-color: #3b82f6;
}

@media (max-width: 640px) {
  .profile-grid {
    grid-template-columns: 1fr;
  }
}

/* 歷年成績單卡片樣式 */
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

.privacy-box {
  background-color: #0f291e;
  /* border: 1px solid #166534; */
  /* border-radius: 10px; */
  padding: 16px 20px;
  margin-bottom: 24px;
  font-size: 13.5px;
  color: #cbd5e1;
}

.privacy-title {
  color: #ffffff;
  font-weight: 700;
  margin-bottom: 10px;
}

.privacy-box ul {
  margin: 0;
  padding-left: 18px;
  line-height: 1.75;
}

.input-grid {
  display: grid;
  grid-template-columns: 1fr 1.8fr;
  gap: 20px;
  margin-bottom: 16px;
}

@media (max-width: 820px) {
  .input-grid {
    grid-template-columns: 1fr;
  }
}

.field-label {
  display: block;
  font-size: 13.5px;
  font-weight: 600;
  color: #e2e8f0;
  margin-bottom: 10px;
}

.file-box {
  display: flex;
  align-items: center;
  gap: 10px;
}

.file-btn {
  padding: 6px 12px;
  border-radius: 6px;
  background-color: #334155;
  color: #f8fafc;
  font-size: 13px;
  cursor: pointer;
}

.file-btn.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.file-status {
  font-size: 13px;
  color: #94a3b8;
}

.hint-text {
  margin: 10px 0 0;
  font-size: 12.5px;
  color: #94a3b8;
}

.table-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.add-row-btn {
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid #334155;
  background-color: #1e293b;
  color: #93c5fd;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.add-row-btn:hover {
  background-color: #334155;
}

.table-wrapper {
  max-height: 260px;
  overflow-y: auto;
  border: 1px solid #1e293b;
  border-radius: 10px;
  background-color: #0b111b;
}

.edit-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.edit-table th {
  position: sticky;
  top: 0;
  background-color: #111827;
  color: #94a3b8;
  font-weight: 600;
  text-align: left;
  padding: 8px 10px;
  border-bottom: 1px solid #1e293b;
}

.edit-table td {
  padding: 6px;
  border-bottom: 1px solid #1e293b;
}

.cell-input {
  width: 100%;
  box-sizing: border-box;
  padding: 6px 8px;
  border-radius: 6px;
  border: 1px solid #1e293b;
  background-color: #131c2b;
  color: #f8fafc;
  font-size: 13px;
}

.cell-input:focus {
  outline: none;
  border-color: #3b82f6;
}

.del-cell {
  text-align: center;
}

.del-btn {
  background: transparent;
  border: none;
  color: #64748b;
  cursor: pointer;
  font-size: 14px;
  padding: 4px 6px;
}

.del-btn:hover {
  color: #f87171;
}

.error-text {
  color: #f87171;
  font-size: 13.5px;
  margin: 0 0 14px;
}

.action-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.sample-btn {
  padding: 10px 16px;
  border-radius: 999px;
  border: 1px solid #1e3a5f;
  background-color: #132238;
  color: #60a5fa;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
}

.sample-btn:hover {
  background-color: #1e3a5f;
}

.primary-btn {
  padding: 10px 22px;
  border-radius: 10px;
  border: none;
  background-color: #3b82f6;
  color: #ffffff;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.result-section {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid #1e293b;
}

.result-header {
  font-size: 13px;
  color: #60a5fa;
  margin-bottom: 14px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}

@media (max-width: 640px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

.stat-item {
  background-color: #0b111b;
  border: 1px solid #1e293b;
  border-radius: 10px;
  padding: 12px;
  text-align: center;
}

.stat-label {
  display: block;
  font-size: 12px;
  color: #94a3b8;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 20px;
  font-weight: 700;
  color: #f8fafc;
}

.danger {
  color: #f87171 !important;
}

.step-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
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
  transition: opacity 0.15s ease;
}

.btn-next:hover {
  opacity: 0.9;
}
</style>
<script setup>
import { ref, computed, watch } from 'vue'
import { userContext } from '../stores/userContext'

const props = defineProps({
  apiUrl: {
    type: String,
    required: true
  },
  targetDept: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['prev', 'update:targetDept'])

const PATH_OPTIONS = [
  {
    id: 'transfer',
    label: '轉系',
    selectLabel: '選擇科系',
    placeholder: '請選擇科系',
    desc: '轉入後，仍需修習該系的系訂必修科目。'
  },
  {
    id: 'double',
    label: '雙主修',
    selectLabel: '選擇科系',
    placeholder: '請選擇科系',
    desc: '雙主修除本系必修外，須修畢加修學系全部專業（門）必修科目學分。'
  },
  {
    id: 'minor',
    label: '輔系',
    selectLabel: '選擇科系',
    placeholder: '請選擇科系',
    desc: '輔系須修畢該學系規定之輔系專業必修科目。'
  },
  {
    id: 'program',
    label: '學分學程',
    selectLabel: '選擇學分學程',
    placeholder: '請選擇學分學程',
    desc: '修畢跨領域學分學程規定之核心與選修課程，畢業證書可加註學程名稱。'
  },
  {
    id: 'bachelor',
    label: '校學士',
    selectLabel: '選擇跨域主修方向',
    placeholder: '請選擇校學士主修方向',
    desc: '由學生自主設計跨領域課程模組，達規定總學分並經審查核准後授予校學士學位。'
  }
]

const DEPT_LIST = [
  '資訊管理學系',
  '資訊工程學系',
  '電機工程學系',
  '財務金融學系',
  '企業管理學系',
  '經濟學系',
  '數學系'
]

const PROGRAM_LIST = [
  '人工智慧與大數據跨領域學分學程',
  '金融科技（FinTech）跨領域學分學程',
  '量子技術與半導體跨領域學分學程',
  '數位人文與資訊應用學分學程'
]

const BACHELOR_TRACKS = [
  '校學士自訂模組：AI 系統與商業決策',
  '校學士自訂模組：金融科技與數據分析',
  '校學士自訂模組：智慧製造與電機資訊'
]

const activePath = ref('transfer')
const selectedTarget = ref('')
const syncSourceBadge = ref('')

// 後端 AI 檢索狀態與結果
const isLoading = ref(false)
const fetchError = ref('')
const aiPlan = ref(null)
const manualOverrides = ref({})
let abortController = null
let fetchTimer = null

const currentPathObj = computed(() => {
  return PATH_OPTIONS.find(p => p.id === activePath.value) || PATH_OPTIONS[0]
})

const selectOptions = computed(() => {
  if (activePath.value === 'program') return PROGRAM_LIST
  if (activePath.value === 'bachelor') return BACHELOR_TRACKS

  const list = [...DEPT_LIST]
  const extraDepts = userContext.profile?.targetDepts || []
  for (const d of extraDepts) {
    if (d && !list.includes(d)) list.unshift(d)
  }
  return list
})

const syncModeFromProfile = (mode) => {
  if (!mode) return
  if (mode === 'transfer') activePath.value = 'transfer'
  else if (mode === 'minor_double') activePath.value = 'double'
  else if (mode === 'interdisciplinary') activePath.value = 'program'
}

const applySyncedDept = (deptName, sourceText) => {
  if (!deptName) return
  if (activePath.value === 'program' || activePath.value === 'bachelor') {
    activePath.value = 'transfer'
  }
  const candidates = deptName.split(/[、,，]/).map(s => s.trim()).filter(Boolean)
  const matched = candidates.find(c => DEPT_LIST.includes(c)) || candidates[0] || ''
  if (matched) {
    selectedTarget.value = matched
    syncSourceBadge.value = sourceText
  }
}

watch(
  () => props.targetDept,
  (val) => {
    if (val) applySyncedDept(val, '已同步第 2 頁目標科系')
  },
  { immediate: true }
)

watch(
  () => userContext.profile?.targetDept,
  (val) => {
    if (val && val !== selectedTarget.value) {
      applySyncedDept(val, '已同步個人資料目標科系')
    }
  },
  { immediate: true }
)

watch(
  () => userContext.profile?.targetDepts,
  (list) => {
    if (Array.isArray(list) && list.length > 0) {
      const firstValid = list.find(d => d !== userContext.profile?.currentDept) || list[0]
      if (firstValid && firstValid !== selectedTarget.value) {
        applySyncedDept(firstValid, `已同步第 2 頁選取科系（共選 ${list.length} 系）`)
      }
    }
  },
  { deep: true, immediate: true }
)

watch(
  () => userContext.profile?.transferMode,
  (mode) => syncModeFromProfile(mode),
  { immediate: true }
)

watch(
  () => userContext.profile?.lastAiMentionedDept,
  (aiDept) => {
    if (aiDept) applySyncedDept(aiDept, '已同步 AI 對話討論科系')
  },
  { immediate: true }
)

const handleSelectPath = (pathId) => {
  activePath.value = pathId
  if (pathId === 'program') {
    if (!PROGRAM_LIST.includes(selectedTarget.value)) {
      selectedTarget.value = PROGRAM_LIST[0]
      syncSourceBadge.value = ''
    }
  } else if (pathId === 'bachelor') {
    if (!BACHELOR_TRACKS.includes(selectedTarget.value)) {
      selectedTarget.value = BACHELOR_TRACKS[0]
      syncSourceBadge.value = ''
    }
  } else {
    const synced =
      userContext.profile?.lastAiMentionedDept ||
      props.targetDept ||
      userContext.profile?.targetDept ||
      ''
    if (synced) {
      applySyncedDept(synced, syncSourceBadge.value || '已同步目標科系')
    } else if (!DEPT_LIST.includes(selectedTarget.value)) {
      selectedTarget.value = ''
    }
  }
}

const handleDropdownChange = () => {
  syncSourceBadge.value = ''
  if (['transfer', 'double', 'minor'].includes(activePath.value) && selectedTarget.value) {
    if (userContext.profile) {
      userContext.profile.targetDept = selectedTarget.value
    }
    emit('update:targetDept', selectedTarget.value)
  }
}

// 整理第 1 頁成績單中已及格（>= 60 分）的科目送交 AI 比對
const passedCoursesPayload = computed(() => {
  const list = userContext.transcript?.courses || []
  return list
    .filter(c => Number(c.score) >= 60 && c.name && c.name.trim() !== '')
    .map(c => ({
      name: c.name.trim(),
      credits: Number(c.credits) || 0
    }))
})

// 呼叫後端 AI 檢索課表並語意比對已修科目
const fetchCoursePlanFromDB = async () => {
  if (!selectedTarget.value) {
    aiPlan.value = null
    fetchError.value = ''
    return
  }

  if (abortController) abortController.abort()
  abortController = new AbortController()

  isLoading.value = true
  fetchError.value = ''

  try {
    const res = await fetch(`${props.apiUrl}/api/course-plan`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: abortController.signal,
      body: JSON.stringify({
        path: activePath.value,
        path_label: currentPathObj.value.label,
        target: selectedTarget.value,
        current_dept: userContext.profile?.currentDept || '',
        passed_courses: passedCoursesPayload.value
      })
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    aiPlan.value = await res.json()
  } catch (err) {
    if (err.name !== 'AbortError') {
      fetchError.value = `資料庫檢索失敗：${err.message}。請確認後端伺服器已啟動。`
      aiPlan.value = null
    }
  } finally {
    isLoading.value = false
  }
}

// 當路徑、目標科系或第 1 頁成績單變動時，重新請 AI 檢索與比對
watch(
  [activePath, selectedTarget, passedCoursesPayload, () => userContext.profile?.currentDept],
  () => {
    clearTimeout(fetchTimer)
    fetchTimer = setTimeout(() => {
      fetchCoursePlanFromDB()
    }, 250)
  },
  { immediate: true, deep: true }
)

// 直接採用 AI 判斷的 match_status，並保留使用者手動勾選覆蓋
const courseChecklist = computed(() => {
  const rawList = aiPlan.value?.courses || []
  return rawList.map((course, idx) => {
    const key = `${activePath.value}:${selectedTarget.value}:${course.name}:${idx}`
    const defaultChecked = course.match_status === 'matched'
    const checked = key in manualOverrides.value ? manualOverrides.value[key] : defaultChecked

    const fallbackNote =
      course.match_status === 'matched'
        ? `AI 判定已修「${course.matched_course_name}」（自動打勾）`
        : course.match_status === 'verify'
          ? `曾修「${course.matched_course_name}」，請確認是否可抵免`
          : ''

    return {
      ...course,
      key,
      displayNote: course.match_reason || fallbackNote,
      checked
    }
  })
})

const toggleCourseCheck = (item) => {
  manualOverrides.value[item.key] = !item.checked
}

const creditSummary = computed(() => {
  const listTotal = courseChecklist.value.reduce((s, c) => s + (Number(c.credits) || 0), 0)
  const total = listTotal > 0 ? listTotal : (Number(aiPlan.value?.required_total_credits) || 0)
  const completed = courseChecklist.value
    .filter(c => c.checked)
    .reduce((s, c) => s + (Number(c.credits) || 0), 0)
  const remaining = Math.max(0, total - completed)
  const percent = total > 0 ? Math.round((completed / total) * 100) : 0
  return { total, completed, remaining, percent }
})

const isUrl = (str) => /^https?:\/\//i.test(str.trim())
</script>

<template>
  <div class="step5-wrapper">
    <section class="card">
      <div class="title-row">
        <div>
          <h2 class="card-title">轉至該路徑需要的課程與學分</h2>
          <p class="card-desc">
            選擇跨域方式與目標，AI 會即時檢索規則資料庫並語意比對你的成績單；同義課名會自動識別，跨系或學分不足則會標註提醒。
          </p>
        </div>

        <span v-if="syncSourceBadge" class="sync-badge">
          {{ syncSourceBadge }}
        </span>
      </div>

      <!-- 五顆路徑膠囊按鈕 -->
      <div class="path-pills" role="tablist">
        <button
          v-for="item in PATH_OPTIONS"
          :key="item.id"
          type="button"
          class="path-pill"
          :class="{ active: activePath === item.id }"
          @click="handleSelectPath(item.id)"
        >
          {{ item.label }}
        </button>
      </div>

      <p class="path-desc">{{ currentPathObj.desc }}</p>

      <!-- 選擇科系／學程下拉選單 -->
      <div class="select-block">
        <label class="select-label" for="step5-target-select">
          {{ currentPathObj.selectLabel }}
        </label>
        <select
          id="step5-target-select"
          v-model="selectedTarget"
          class="dark-select"
          @change="handleDropdownChange"
        >
          <option value="">{{ currentPathObj.placeholder }}</option>
          <option
            v-for="opt in selectOptions"
            :key="opt"
            :value="opt"
            :disabled="opt === userContext.profile?.currentDept"
          >
            {{ opt }}{{ opt === userContext.profile?.currentDept ? '（目前就讀本系）' : '' }}
          </option>
        </select>
      </div>

      <!-- 載入中狀態 -->
      <div v-if="isLoading" class="loading-box">
        <span class="spinner" />
        <span>AI 正在檢索資料庫條文並比對你的修課紀錄...</span>
      </div>

      <!-- 錯誤提示 -->
      <div v-else-if="fetchError" class="error-box">
        <span>{{ fetchError }}</span>
        <button type="button" class="retry-btn" @click="fetchCoursePlanFromDB">重新檢索</button>
      </div>

      <!-- 資料庫檢索結果區 -->
      <div v-else-if="selectedTarget && aiPlan" class="curriculum-section">
        <div class="rule-summary-box">
          <div class="rule-summary-header">
            <span class="ai-tag">資料庫條文與 AI 課程比對結果</span>
            <span v-if="aiPlan.required_total_credits > 0" class="credit-req-pill">
              條文規定學分：{{ aiPlan.required_total_credits }} 學分
            </span>
          </div>
          <p class="rule-summary-text">{{ aiPlan.summary }}</p>

          <div v-if="aiPlan.sources && aiPlan.sources.length > 0" class="source-list">
            <span class="source-label">條文出處：</span>
            <template v-for="(src, sIdx) in aiPlan.sources" :key="sIdx">
              <a
                v-if="isUrl(src)"
                :href="src"
                target="_blank"
                rel="noopener noreferrer"
                class="source-link"
              >
                {{ src }}
              </a>
              <span v-else class="source-text">{{ src }}</span>
            </template>
          </div>
        </div>

        <template v-if="courseChecklist.length > 0">
          <div class="summary-bar">
            <div class="summary-metrics">
              <div class="metric-item">
                <span class="metric-label">清單合計學分</span>
                <span class="metric-val">{{ creditSummary.total }} 學分</span>
              </div>
              <div class="metric-item">
                <span class="metric-label">已修過／抵免</span>
                <span class="metric-val done">{{ creditSummary.completed }} 學分</span>
              </div>
              <div class="metric-item">
                <span class="metric-label">尚需修習</span>
                <span class="metric-val remain">{{ creditSummary.remaining }} 學分</span>
              </div>
            </div>

            <div class="progress-wrap">
              <div class="progress-meta">
                <span>修課完成度</span>
                <span>{{ creditSummary.percent }}%</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill" :style="{ width: `${creditSummary.percent}%` }" />
              </div>
            </div>
          </div>

          <div class="course-list">
            <label
              v-for="course in courseChecklist"
              :key="course.key"
              class="course-item"
              :class="{
                checked: course.checked,
                'needs-verify': !course.checked && course.match_status === 'verify'
              }"
            >
              <input
                type="checkbox"
                class="course-checkbox"
                :checked="course.checked"
                @change="toggleCourseCheck(course)"
              />

              <div class="course-info">
                <span class="course-name">{{ course.name }}</span>
                <span v-if="course.category" class="course-cat">{{ course.category }}</span>
                <span v-if="course.match_status === 'matched'" class="auto-tag">
                  {{ course.displayNote }}
                </span>
                <span v-else-if="course.match_status === 'verify'" class="verify-tag">
                  {{ course.displayNote }}
                </span>
              </div>

              <span v-if="course.credits > 0" class="course-credits">
                {{ course.credits }} 學分
              </span>
            </label>
          </div>
        </template>
      </div>
    </section>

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

.title-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  flex-wrap: wrap;
}

.card-title {
  margin: 0 0 10px;
  font-size: 1.35rem;
  font-weight: 700;
  color: #f8fafc;
}

.card-desc {
  margin: 0;
  font-size: 0.92rem;
  line-height: 1.6;
  color: #94a3b8;
}

.sync-badge {
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.12);
  border: 1px solid rgba(56, 189, 248, 0.28);
  color: #7dd3fc;
  font-size: 0.8rem;
  font-weight: 600;
  white-space: nowrap;
}

.path-pills {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 22px;
}

.path-pill {
  padding: 9px 20px;
  border-radius: 999px;
  border: 1px solid #1e293b;
  background-color: #172033;
  color: #60a5fa;
  font-size: 0.92rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.15s ease;
}

.path-pill:hover:not(.active) {
  background-color: #1e2a42;
  border-color: #334155;
}

.path-pill.active {
  background-color: #60a5fa;
  border-color: #60a5fa;
  color: #0b111b;
}

.path-desc {
  margin: 18px 0 22px;
  font-size: 0.92rem;
  line-height: 1.6;
  color: #cbd5e1;
}

.select-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.select-label {
  font-size: 0.92rem;
  font-weight: 700;
  color: #f1f5f9;
}

.dark-select {
  width: 100%;
  height: 46px;
  padding: 0 16px;
  border-radius: 10px;
  border: 1px solid #263145;
  background-color: #0d131f;
  color: #f8fafc;
  font-size: 0.95rem;
  outline: none;
  box-sizing: border-box;
  color-scheme: dark;
  cursor: pointer;
}

.dark-select:focus {
  border-color: #60a5fa;
  box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.15);
}

.loading-box {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 22px;
  padding: 16px 20px;
  border-radius: 12px;
  background-color: #0d131f;
  border: 1px solid #1e293b;
  color: #7dd3fc;
  font-size: 0.9rem;
}

.spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(125, 211, 252, 0.25);
  border-top-color: #38bdf8;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  flex-shrink: 0;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.error-box {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-top: 22px;
  padding: 14px 18px;
  border-radius: 12px;
  background-color: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(248, 113, 113, 0.35);
  color: #fca5a5;
  font-size: 0.88rem;
}

.retry-btn {
  padding: 6px 12px;
  border-radius: 8px;
  border: 1px solid rgba(248, 113, 113, 0.45);
  background: transparent;
  color: #fecaca;
  font-size: 0.82rem;
  cursor: pointer;
  white-space: nowrap;
}

.curriculum-section {
  margin-top: 24px;
  padding-top: 22px;
  border-top: 1px solid #1e293b;
}

.rule-summary-box {
  padding: 16px 20px;
  border-radius: 12px;
  background-color: #0d131f;
  border: 1px solid #243047;
  margin-bottom: 18px;
}

.rule-summary-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 10px;
}

.ai-tag {
  padding: 3px 10px;
  border-radius: 6px;
  background: rgba(139, 92, 246, 0.2);
  color: #c4b5fd;
  font-size: 0.78rem;
  font-weight: 700;
}

.credit-req-pill {
  padding: 3px 10px;
  border-radius: 6px;
  background: rgba(56, 189, 248, 0.15);
  color: #7dd3fc;
  font-size: 0.78rem;
  font-weight: 700;
}

.rule-summary-text {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.65;
  color: #e2e8f0;
  white-space: pre-line;
}

.source-list {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed #1e293b;
  font-size: 0.8rem;
}

.source-label {
  color: #94a3b8;
}

.source-link {
  color: #7dd3fc;
  text-decoration: underline;
  word-break: break-all;
}

.source-text {
  color: #cbd5e1;
  background: #172033;
  padding: 2px 8px;
  border-radius: 6px;
}

.summary-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 18px;
  padding: 16px 20px;
  border-radius: 12px;
  background-color: #0d131f;
  border: 1px solid #1e293b;
  margin-bottom: 16px;
}

.summary-metrics {
  display: flex;
  align-items: center;
  gap: 24px;
  flex-wrap: wrap;
}

.metric-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-label {
  font-size: 0.78rem;
  color: #94a3b8;
}

.metric-val {
  font-size: 1.05rem;
  font-weight: 700;
  color: #f1f5f9;
}

.metric-val.done {
  color: #4ade80;
}

.metric-val.remain {
  color: #fbbf24;
}

.progress-wrap {
  min-width: 200px;
  flex: 1;
  max-width: 280px;
}

.progress-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.78rem;
  color: #94a3b8;
  margin-bottom: 6px;
}

.progress-track {
  height: 8px;
  border-radius: 999px;
  background-color: #1e293b;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #38bdf8, #4ade80);
  transition: width 0.25s ease;
}

.course-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.course-item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 13px 16px;
  border-radius: 10px;
  border: 1px solid #1e293b;
  background-color: #0d131f;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.course-item:hover {
  border-color: #334155;
  background-color: #111927;
}

.course-item.checked {
  border-color: rgba(74, 222, 128, 0.32);
  background-color: rgba(22, 101, 52, 0.14);
}

.course-item.needs-verify {
  border-color: rgba(251, 191, 36, 0.35);
  background-color: rgba(120, 53, 15, 0.14);
}

.course-checkbox {
  width: 18px;
  height: 18px;
  accent-color: #4ade80;
  cursor: pointer;
  flex-shrink: 0;
}

.course-info {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  flex: 1;
}

.course-name {
  font-size: 0.94rem;
  font-weight: 600;
  color: #f1f5f9;
}

.course-item.checked .course-name {
  color: #bbf7d0;
}

.course-cat {
  padding: 2px 8px;
  border-radius: 6px;
  background-color: #1e293b;
  color: #94a3b8;
  font-size: 0.75rem;
}

.auto-tag {
  padding: 2px 8px;
  border-radius: 6px;
  background-color: rgba(74, 222, 128, 0.16);
  color: #4ade80;
  font-size: 0.75rem;
  font-weight: 600;
}

.verify-tag {
  padding: 2px 8px;
  border-radius: 6px;
  background-color: rgba(251, 191, 36, 0.16);
  color: #fbbf24;
  font-size: 0.75rem;
  font-weight: 600;
}

.course-credits {
  font-size: 0.88rem;
  font-weight: 700;
  color: #cbd5e1;
  white-space: nowrap;
}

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

@media (max-width: 640px) {
  .card {
    padding: 20px 16px;
  }
  .progress-wrap {
    max-width: 100%;
  }
}
</style>
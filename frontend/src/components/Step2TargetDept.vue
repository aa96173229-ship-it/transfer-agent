<script setup>
import { computed, watch, onMounted } from 'vue'
import { userContext } from '../stores/userContext'

const props = defineProps({
  modelValue: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:modelValue', 'prev', 'next'])

// Demo 開放可選的三個科系
const OPEN_DEPTS = ['數學系', '電機工程學系', '資訊工程學系']

// 簡稱對照（用於「已選：資工系」顯示）
const SHORT_NAMES = {
  '數學系': '數學系',
  '電機工程學系': '電機系',
  '資訊工程學系': '資工系'
}

const colleges = [
  {
    name: '文學院',
    depts: ['中國文學系', '英美語文學系', '法國語文學系', '文學院學士班']
  },
  {
    name: '理學院',
    depts: ['數學系', '物理學系', '化學學系', '光電科學與工程學系', '理學院學士班']
  },
  {
    name: '工學院',
    depts: ['土木工程學系', '機械工程學系', '化學工程與材料工程學系', '工學院學士班']
  },
  {
    name: '管理學院',
    depts: ['企業管理學系', '資訊管理學系', '經濟學系', '財務金融學系']
  },
  {
    name: '資訊電機學院',
    depts: ['電機工程學系', '資訊工程學系', '通訊工程學系', '資電學院學士班']
  },
  {
    name: '地球科學學院',
    depts: ['大氣科學系', '地球科學系', '太空科學與工程學系', '地球科學學院學士班']
  },
  {
    name: '客家學院',
    depts: ['客家語文暨社會科學學系']
  },
  {
    name: '生醫理工學院',
    depts: ['生命科學系', '生醫科學與工程學系']
  }
]

const modeOptions = [
  {
    id: 'minor_double',
    title: '保留本系，同時修目標系',
    subtitle: '輔系或雙主修'
  },
  {
    id: 'transfer',
    title: '完全轉到目標系',
    subtitle: '轉系'
  },
  {
    id: 'interdisciplinary',
    title: '自己設計跨領域課程',
    subtitle: '校學士／學分學程'
  }
]

const currentDept = computed(() => userContext.profile.currentDept || '資訊管理學系')
const selectedDepts = computed(() => userContext.profile.targetDepts || [])

const isCurrentDept = (dept) => dept === currentDept.value
const isOpenDept = (dept) => OPEN_DEPTS.includes(dept) && !isCurrentDept(dept)
const isSelected = (dept) => selectedDepts.value.includes(dept)

const syncTargetDeptString = () => {
  userContext.profile.targetDept = (userContext.profile.targetDepts || []).join('、')
}

onMounted(() => {
  if (!Array.isArray(userContext.profile.targetDepts)) {
    userContext.profile.targetDepts = userContext.profile.targetDept
      ? [userContext.profile.targetDept]
      : []
  }
  if (!userContext.profile.transferMode) {
    userContext.profile.transferMode = 'minor_double'
  }
  syncTargetDeptString()
})

const toggleDept = (dept) => {
  if (!isOpenDept(dept)) return

  const list = [...(userContext.profile.targetDepts || [])]
  const idx = list.indexOf(dept)
  if (idx > -1) {
    list.splice(idx, 1)
  } else {
    list.push(dept)
  }
  userContext.profile.targetDepts = list
  syncTargetDeptString()
}

const selectMode = (modeId) => {
  userContext.profile.transferMode = modeId
}

const selectedSummary = computed(() => {
  if (!selectedDepts.value.length) return '尚未選擇'
  return selectedDepts.value.map((d) => SHORT_NAMES[d] || d).join('、')
})

const canProceed = computed(() => selectedDepts.value.length > 0)

watch(
  () => userContext.profile.targetDept,
  (val) => {
    if (val !== props.modelValue) {
      emit('update:modelValue', val)
    }
  },
  { immediate: true }
)
</script>
<template>
  <div class="step2-wrapper">
    <section class="card">
      <h2 class="card-title">選擇目標科系（可複選）</h2>
      <p class="card-desc">
        列出全校各系；Demo 只開放<strong>資工、電機、數學</strong>三系（藍色可選），其餘灰色按鈕只是示意，未來擴充時才會收錄資料。你的本系：{{ currentDept }}。
      </p>

      <!-- 學院與科系列表 -->
      <div class="college-list">
        <div
          v-for="college in colleges"
          :key="college.name"
          class="college-group"
        >
          <div class="college-name">{{ college.name }}</div>
          <div class="dept-pills">
            <button
              v-for="dept in college.depts"
              :key="dept"
              type="button"
              class="dept-pill"
              :class="{
                'is-current': isCurrentDept(dept),
                'is-open': isOpenDept(dept) && !isSelected(dept),
                'is-selected': isSelected(dept),
                'is-disabled': !isOpenDept(dept) && !isCurrentDept(dept)
              }"
              :disabled="!isOpenDept(dept)"
              @click="toggleDept(dept)"
            >
              <span v-if="isSelected(dept)" class="check-icon">✓</span>
              {{ dept }}
            </button>
          </div>
        </div>
      </div>

      <div class="selected-summary">
        已選：{{ selectedSummary }}
      </div>

      <!-- 管道選擇 -->
      <div class="mode-section">
        <h3 class="mode-heading">你想怎麼做？</h3>
        <div class="mode-grid">
          <button
            v-for="mode in modeOptions"
            :key="mode.id"
            type="button"
            class="mode-card"
            :class="{ 'is-active': userContext.profile.transferMode === mode.id }"
            @click="selectMode(mode.id)"
          >
            <div class="mode-title">{{ mode.title }}</div>
            <div class="mode-subtitle">{{ mode.subtitle }}</div>
          </button>
        </div>
      </div>
    </section>

    <!-- 底部導覽按鈕 -->
    <div class="step-actions">
      <button type="button" class="btn-prev" @click="emit('prev')">
        上一步
      </button>
      <button
        type="button"
        class="btn-next"
        :disabled="!canProceed"
        @click="emit('next')"
      >
        下一步
      </button>
    </div>
  </div>
</template>

<style scoped>
.step2-wrapper {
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

.card-title {
  margin: 0 0 8px;
  font-size: 1.25rem;
  font-weight: 700;
  color: #f1f5f9;
}

.card-desc {
  margin: 0 0 24px;
  font-size: 0.9rem;
  line-height: 1.6;
  color: #94a3b8;
}

.card-desc strong {
  color: #e2e8f0;
  font-weight: 600;
}

.college-list {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.college-name {
  font-size: 0.85rem;
  font-weight: 600;
  color: #cbd5e1;
  margin-bottom: 10px;
}

.dept-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.dept-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 18px;
  border-radius: 999px;
  font-size: 0.88rem;
  transition: all 0.15s ease;
  background: transparent;
}

/* 不可選的示意科系 */
.dept-pill.is-disabled {
  border: 1px solid #263042;
  color: #64748b;
  cursor: not-allowed;
}

/* 使用者本系（虛線框提示） */
.dept-pill.is-current {
  border: 1px dashed #334155;
  color: #475569;
  cursor: not-allowed;
}

/* Demo 開放可選（藍色外框） */
.dept-pill.is-open {
  border: 1px solid #2563eb;
  color: #60a5fa;
  background: rgba(37, 99, 235, 0.08);
  cursor: pointer;
}

.dept-pill.is-open:hover {
  background: rgba(59, 130, 246, 0.18);
  border-color: #60a5fa;
}

/* 已選取（實心淺藍底） */
.dept-pill.is-selected {
  border: 1px solid #7dd3fc;
  background: #7dd3fc;
  color: #0f172a;
  font-weight: 600;
  cursor: pointer;
}

.check-icon {
  font-weight: 700;
}

.selected-summary {
  margin-top: 22px;
  font-size: 0.88rem;
  color: #94a3b8;
}

/* 你想怎麼做？ */
.mode-section {
  margin-top: 22px;
}

.mode-heading {
  margin: 0 0 12px;
  font-size: 1rem;
  font-weight: 700;
  color: #f1f5f9;
}

.mode-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}

.mode-card {
  text-align: left;
  padding: 18px 20px;
  border-radius: 12px;
  border: 1px solid #263042;
  background: #161c2a;
  cursor: pointer;
  transition: all 0.15s ease;
}

.mode-card:hover {
  border-color: #3b4a66;
}

.mode-card.is-active {
  border-color: #60a5fa;
  background: rgba(59, 130, 246, 0.12);
}

.mode-title {
  font-size: 1rem;
  font-weight: 700;
  color: #f1f5f9;
  margin-bottom: 6px;
}

.mode-subtitle {
  font-size: 0.85rem;
  color: #94a3b8;
}

/* 底部按鈕列 */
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
  transition: background 0.15s ease;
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
  transition: opacity 0.15s ease;
}

.btn-next:hover:not(:disabled) {
  opacity: 0.9;
}

.btn-next:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

@media (max-width: 768px) {
  .card {
    padding: 20px;
  }
  .mode-grid {
    grid-template-columns: 1fr;
  }
}
</style>
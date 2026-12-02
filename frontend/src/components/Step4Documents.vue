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

// 狀態宣告（確保所有 ref 都在 watch 之前初始化）
const isAiLoading = ref(false)
const aiStatus = ref('idle') // 'idle' | 'loading' | 'success' | 'error'
const aiErrorMsg = ref('')
const departmentsData = ref({})
const registrarContact = ref(null)
const activeDeptTab = ref('')
const checkedMap = ref({}) // 勾選狀態（存在此頁面記憶體中，重新整理即清空）

const deptTabKeys = computed(() => {
  const aiKeys = Object.keys(departmentsData.value)
  if (aiKeys.length > 0) return aiKeys
  return selectedDeptList.value
})

watch(
  deptTabKeys,
  (newKeys) => {
    if (newKeys.length > 0 && !newKeys.includes(activeDeptTab.value)) {
      activeDeptTab.value = newKeys[0]
    }
  },
  { immediate: true }
)

const currentDeptInfo = computed(() => {
  return departmentsData.value[activeDeptTab.value] || null
})

// 計算目前科系的勾選完成進度
const checkProgress = computed(() => {
  const sections = currentDeptInfo.value?.sections || []
  let total = 0
  let checked = 0
  sections.forEach((sec, sIdx) => {
    ;(sec.items || []).forEach((item, iIdx) => {
      total += 1
      const key = item.id || `${activeDeptTab.value}-${sIdx}-${iIdx}`
      if (checkedMap.value[key]) checked += 1
    })
  })
  return { total, checked }
})

const toggleItem = (key) => {
  checkedMap.value[key] = !checkedMap.value[key]
}

const fetchDocuments = async () => {
  if (!props.apiUrl || isAiLoading.value) return

  isAiLoading.value = true
  aiStatus.value = 'loading'
  aiErrorMsg.value = ''

  try {
    const res = await fetch(`${props.apiUrl}/api/documents`, {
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
    departmentsData.value =
      data.departments_data && typeof data.departments_data === 'object'
        ? data.departments_data
        : {}
    registrarContact.value = data.registrar_contact || null
    aiStatus.value = 'success'
  } catch (err) {
    console.error('備審資料清單取得失敗：', err)
    aiStatus.value = 'error'
    aiErrorMsg.value = err.message
  } finally {
    isAiLoading.value = false
  }
}

onMounted(() => {
  fetchDocuments()
})

watch(
  () => [
    userContext.profile.currentDept,
    userContext.profile.targetDept,
    JSON.stringify(userContext.profile.targetDepts || []),
    userContext.profile.transferMode
  ],
  () => {
    fetchDocuments()
  }
)
</script>

<template>
  <div class="step4-wrapper">
    <!-- 區塊一：需要準備的備審資料 -->
    <section class="card">
      <div class="section-header-row">
        <div>
          <h2 class="card-title">
            需要準備的備審資料（{{ currentDeptInfo?.shortName || activeDeptTab || '查詢中' }}）
          </h2>
          <p class="card-desc">
            整理自教務處公告與各系辦法，可勾選追蹤準備進度（只存在這個頁面，重新整理就清空）。標「依公告摘要」的是整理自公告內容；詳細以官方全文為準，並以教務處與系辦當年度公告為準。
          </p>
        </div>

        <div class="header-actions">
          <span v-if="checkProgress.total > 0" class="progress-pill">
            已勾選 {{ checkProgress.checked }} / {{ checkProgress.total }} 項
          </span>

          <div v-if="deptTabKeys.length > 1" class="dept-tabs">
            <button
              v-for="deptKey in deptTabKeys"
              :key="deptKey"
              type="button"
              class="dept-tab-btn"
              :class="{ 'is-active': activeDeptTab === deptKey }"
              @click="activeDeptTab = deptKey"
            >
              {{ departmentsData[deptKey]?.shortName || deptKey }}
            </button>
          </div>

          <button
            type="button"
            class="refresh-btn"
            :disabled="isAiLoading"
            @click="fetchDocuments"
          >
            {{ isAiLoading ? '整理中...' : '重新整理清單' }}
          </button>
        </div>
      </div>

      <!-- 載入中 -->
      <div v-if="isAiLoading && !currentDeptInfo" class="state-box">
        AI 正在根據你設定的「{{ userContext.profile.currentDept || '原學系' }} → {{ activeDeptTab }}」檢索資料庫公告並整理應備文件清單...
      </div>

      <!-- 錯誤提示 -->
      <div v-else-if="aiStatus === 'error' && !currentDeptInfo" class="state-box is-error">
        無法取得備審資料清單（{{ aiErrorMsg }}）。請確認後端已更新並啟動，再點右上角「重新整理清單」。
      </div>

      <!-- 動態生成的備審資料分區列表 -->
      <template v-else-if="currentDeptInfo">
        <div
          v-for="(sec, sIdx) in currentDeptInfo.sections"
          :key="sIdx"
          class="doc-section"
        >
          <h3 class="doc-section-title">{{ sec.sectionTitle }}</h3>

          <div class="doc-list">
            <label
              v-for="(item, iIdx) in sec.items"
              :key="item.id || `${sIdx}-${iIdx}`"
              class="doc-item"
              :class="{ 'is-checked': checkedMap[item.id || `${activeDeptTab}-${sIdx}-${iIdx}`] }"
            >
              <input
                type="checkbox"
                class="doc-checkbox"
                :checked="!!checkedMap[item.id || `${activeDeptTab}-${sIdx}-${iIdx}`]"
                @change="toggleItem(item.id || `${activeDeptTab}-${sIdx}-${iIdx}`)"
              />

              <div class="doc-body">
                <div class="doc-title-row">
                  <span class="doc-title">{{ item.title }}</span>
                  <span
                    v-if="item.badgeType === 'summary'"
                    class="badge is-summary"
                  >
                    {{ item.badgeText || '依公告摘要' }}
                  </span>
                  <span
                    v-else-if="item.badgeType === 'suggestion'"
                    class="badge is-suggestion"
                  >
                    {{ item.badgeText || '建議（非官方要求）' }}
                  </span>
                </div>

                <div class="doc-desc-row">
                  <span>{{ item.description }}</span>
                  <template v-if="item.sourceTitle">
                    <span> 出處：</span>
                    <a
                      v-if="item.sourceUrl"
                      :href="item.sourceUrl"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="doc-source-link"
                      @click.stop
                    >
                      {{ item.sourceTitle }}
                    </a>
                    <span v-else class="doc-source-link">{{ item.sourceTitle }}</span>

                    <span v-if="item.sourceMeta" class="doc-source-meta">
                      {{ item.sourceMeta }}
                    </span>
                  </template>
                </div>
              </div>
            </label>
          </div>
        </div>
      </template>
    </section>
    <!-- 區塊二：查不到或不確定？直接問系辦 -->
    <section class="card">
      <h2 class="card-title">查不到或不確定？直接問系辦</h2>
      <p class="card-desc">
        資料庫查不到的資訊我們不猜測，請直接洽詢。聯絡方式取自官方網站，可能異動，撥打前可先到系網站確認。
      </p>

      <div class="contact-grid">
        <!-- 左卡：目標學系系辦 -->
        <div class="contact-subcard">
          <div class="contact-title">
            {{ currentDeptInfo?.contact?.officeTitle || `${activeDeptTab}系辦` }}
          </div>
          <div class="contact-line">
            電話：{{ currentDeptInfo?.contact?.phone || '請至該系官網查詢最新分機' }}
          </div>
          <div class="contact-line">
            信箱：
            <a
              v-if="currentDeptInfo?.contact?.email && currentDeptInfo.contact.email.includes('@')"
              :href="`mailto:${currentDeptInfo.contact.email}`"
              class="contact-link"
            >
              {{ currentDeptInfo.contact.email }}
            </a>
            <span v-else>{{ currentDeptInfo?.contact?.email || '請至該系官網查詢' }}</span>
          </div>

          <div class="contact-note">
            <span>{{ currentDeptInfo?.contact?.sourceNote || '取自系網站頁尾與官方系所資料' }}</span>
            <a
              v-if="currentDeptInfo?.contact?.websiteUrl"
              :href="currentDeptInfo.contact.websiteUrl"
              target="_blank"
              rel="noopener noreferrer"
              class="contact-link"
              style="margin-left: 8px;"
            >
              系網站
            </a>
          </div>
        </div>

        <!-- 右卡：教務處註冊組 -->
        <div class="contact-subcard">
          <div class="contact-title">
            {{ registrarContact?.officeTitle || '教務處註冊組（轉系／輔雙申請）' }}
          </div>
          <div class="contact-line">
            電話：{{ registrarContact?.phone || '請至教務處網站查詢承辦分機' }}
          </div>
          <div class="contact-line">
            信箱：
            <a
              v-if="registrarContact?.email && registrarContact.email.includes('@')"
              :href="`mailto:${registrarContact.email}`"
              class="contact-link"
            >
              {{ registrarContact.email }}
            </a>
            <span v-else>{{ registrarContact?.email || '請至教務處網站查詢' }}</span>
          </div>
          <div class="contact-note">
            {{ registrarContact?.sourceNote || '取自教務處公告承辦人資訊，承辦人可能異動，請以教務處網站為準' }}
          </div>
        </div>
      </div>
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
.step4-wrapper {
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
  margin-bottom: 8px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.progress-pill {
  padding: 5px 12px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.14);
  border: 1px solid rgba(56, 189, 248, 0.3);
  color: #7dd3fc;
  font-size: 0.8rem;
  font-weight: 600;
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

.card-title {
  margin: 0 0 8px;
  font-size: 1.25rem;
  font-weight: 700;
  color: #f1f5f9;
}

.card-desc {
  margin: 0 0 18px;
  font-size: 0.9rem;
  line-height: 1.6;
  color: #94a3b8;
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

/* 備審文件區塊 */
.doc-section {
  padding-top: 18px;
  border-top: 1px solid #222b3d;
}

.doc-section + .doc-section {
  margin-top: 24px;
}

.doc-section-title {
  margin: 0 0 16px;
  font-size: 1.05rem;
  font-weight: 700;
  color: #f1f5f9;
}

.doc-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.doc-item {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  cursor: pointer;
  transition: opacity 0.15s ease;
}

.doc-item.is-checked {
  opacity: 0.6;
}

.doc-item.is-checked .doc-title {
  text-decoration: line-through;
  color: #94a3b8;
}

.doc-checkbox {
  appearance: none;
  -webkit-appearance: none;
  width: 17px;
  height: 17px;
  margin-top: 3px;
  border-radius: 3px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  cursor: pointer;
  flex-shrink: 0;
  position: relative;
}

.doc-checkbox:checked {
  background: #38bdf8;
  border-color: #38bdf8;
}

.doc-checkbox:checked::after {
  content: '✓';
  position: absolute;
  top: -2px;
  left: 2px;
  font-size: 13px;
  font-weight: 900;
  color: #0f172a;
}

.doc-body {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.doc-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.doc-title {
  font-size: 0.96rem;
  font-weight: 700;
  color: #f1f5f9;
}

.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 0.74rem;
  font-weight: 600;
}

.badge.is-summary {
  background: rgba(217, 119, 6, 0.25);
  color: #fbbf24;
}

.badge.is-suggestion {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.doc-desc-row {
  font-size: 0.85rem;
  line-height: 1.6;
  color: #94a3b8;
}

.doc-source-link {
  color: #60a5fa;
  text-decoration: underline;
}

.doc-source-meta {
  color: #94a3b8;
  margin-left: 4px;
}

/* 區塊二：聯絡資訊雙欄卡片 */
.contact-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.contact-subcard {
  background: #0e131d;
  border: 1px solid #1e2638;
  border-radius: 12px;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.contact-title {
  font-size: 1rem;
  font-weight: 700;
  color: #f1f5f9;
  margin-bottom: 2px;
}

.contact-line {
  font-size: 0.9rem;
  color: #e2e8f0;
  line-height: 1.5;
}

.contact-link {
  color: #60a5fa;
  text-decoration: underline;
}

.contact-note {
  margin-top: 4px;
  font-size: 0.82rem;
  line-height: 1.55;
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

@media (max-width: 820px) {
  .card {
    padding: 20px;
  }
  .contact-grid {
    grid-template-columns: 1fr;
  }
}
</style>
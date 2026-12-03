<script setup>
import { ref, onMounted } from 'vue'
import Step1Profile from './components/Step1Profile.vue'
import Step2TargetDept from './components/Step2TargetDept.vue'
import Step3Analysis from './components/Step3Analysis.vue'
import Step4Documents from './components/Step4Documents.vue'
import Step5CoursePlan from './components/Step5CoursePlan.vue'
import ForumSection from './components/ForumSection.vue'
import FloatingAskWidget from './components/FloatingAskWidget.vue'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const activeTab = ref(1)
const isBackendConnected = ref(false)
const targetDept = ref('資訊工程學系')

const steps = [
  { id: 1, label: '個人資料' },
  { id: 2, label: '目標科系' },
  { id: 3, label: '分析結果' },
  { id: 4, label: '備審資料' },
  { id: 5, label: '問規則・系辦' },
]

onMounted(async () => {
  try {
    const res = await fetch(`${API_URL}/`)
    if (res.ok) isBackendConnected.value = true
  } catch {
    isBackendConnected.value = false
  }
})
</script>

<template>
  <div class="page-wrapper">
    <div class="container">
      <!-- 頂部標題區 -->
      <header class="hero-header">
        <p class="eyebrow">Microsoft × NCU AI Innovation Demo Day</p>
        <h1 class="main-title">校園規則導航助手</h1>
        <p class="subtitle">
          想跨出本系？輸入你的狀況，一次比較轉系、輔系、雙主修、學分學程、校學士。每個判斷都附官方條文出處，查不到就明說查不到。
        </p>
      </header>

      <!-- 後端連線狀態列 -->
      <div class="status-bar">
        <span class="status-dot" :class="{ online: isBackendConnected }"></span>
        <span v-if="!isBackendConnected">
          後端未連線：顯示預先算好的預設情境（資管二年級；可切換目標系），其他欄位修改不會更新結果
        </span>
        <span v-else>
          後端已連線：即時串接 Neon 規則資料庫與 AI 助理
        </span>
      </div>

      <!-- 收錄範圍提示框 -->
      <div class="notice-box">
        收錄範圍：資訊管理學系學生 → {{ targetDept }}（Demo 範圍）。規則資料更新於 2026-12-01，條文來源皆附官方文件連結；標示「依公告摘要」者為公告內容整理，詳細以官方全文為準。
      </div>

      <!-- 步驟導覽列 + 交流區 -->
      <nav class="nav-row">
        <div class="step-pills">
          <button
            v-for="step in steps"
            :key="step.id"
            class="pill-btn"
            :class="{ active: activeTab === step.id }"
            @click="activeTab = step.id"
          >
            <span class="step-num">{{ step.id }}</span>
            <span>{{ step.label }}</span>
          </button>
        </div>

        <div class="nav-divider"></div>

        <button
          class="forum-btn"
          :class="{ active: activeTab === 'forum' }"
          @click="activeTab = 'forum'"
        >
          交流區
        </button>
      </nav>

      <!-- 主要內容區（切換五個元件） -->
      <main class="content-area">
        <KeepAlive>
          <Step1Profile
            v-if="activeTab === 1"
            :api-url="API_URL"
            :is-backend-connected="isBackendConnected"
            @next="activeTab = 2"
          />
          <Step2TargetDept
            v-else-if="activeTab === 2"
            v-model="targetDept"
            @prev="activeTab = 1"
            @next="activeTab = 3"
          />
          <Step3Analysis
            v-else-if="activeTab === 3"
            :target-dept="targetDept"
            :api-url="API_URL"
            @prev="activeTab = 2"
            @next="activeTab = 4"
          />
          <Step4Documents
            v-else-if="activeTab === 4"
            :target-dept="targetDept"
            :api-url="API_URL"
            @prev="activeTab = 3"
            @next="activeTab = 5"
          />
          <Step5CoursePlan
            v-else-if="activeTab === 5"
            v-model:target-dept="targetDept"
            :api-url="API_URL"
            @prev="activeTab = 4"
          />
          <ForumSection
            v-else-if="activeTab === 'forum'"
            :api-url="API_URL"
          />
        </KeepAlive>
      </main>
    </div>

    <!-- 全域浮動 AI 問答視窗 -->
    <FloatingAskWidget :api-url="API_URL" />
  </div>
</template>

<style scoped>
.page-wrapper {
  min-height: 100vh;
  width: 100%;
  background-color: #0b111b;
  color: #e2e8f0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans TC", sans-serif;
  padding: 28px 28px 200px;
  box-sizing: border-box;
}

.container {
  max-width: 90vw;
  margin: 0 auto;
}

.hero-header {
  padding-bottom: 20px;
  border-bottom: 1px solid #1e293b;
}

.eyebrow {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: #60a5fa;
}

.main-title {
  margin: 0 0 12px;
  font-size: 30px;
  font-weight: 700;
  color: #f8fafc;
}

.subtitle {
  margin: 0;
  font-size: 15px;
  line-height: 1.6;
  color: #94a3b8;
}

.status-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 18px 0;
  font-size: 14px;
  color: #cbd5e1;
}

.status-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background-color: #f87171;
  flex-shrink: 0;
}

.status-dot.online {
  background-color: #4ade80;
}

.notice-box {
  background-color: #36250b;
  border: 1px solid #6b4914;
  border-radius: 10px;
  padding: 14px 18px;
  margin-bottom: 24px;
  font-size: 14px;
  line-height: 1.65;
  color: #fbbf24;
}

.nav-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding-bottom: 20px;
  border-bottom: 1px solid #1e293b;
  margin-bottom: 22px;
}

.step-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  flex: 1;
}

.pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  border-radius: 999px;
  border: 1px solid #293548;
  background-color: #131c2b;
  color: #cbd5e1;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
}

.pill-btn:hover {
  border-color: #475569;
  color: #f8fafc;
}

.pill-btn .step-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background-color: #1e293b;
  color: #94a3b8;
  font-size: 12px;
  font-weight: 700;
}

.pill-btn.active {
  background-color: #5ea5f9;
  border-color: #5ea5f9;
  color: #0b111b;
  font-weight: 700;
}

.pill-btn.active .step-num {
  background-color: #ffffff;
  color: #3b82f6;
}

.nav-divider {
  width: 1px;
  height: 24px;
  background-color: #334155;
  margin: 0 4px;
}

.forum-btn {
  padding: 8px 18px;
  border-radius: 999px;
  border: 1px solid #8b5cf6;
  background-color: rgba(139, 92, 246, 0.12);
  color: #ddd6fe;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}

.forum-btn:hover,
.forum-btn.active {
  background-color: #7c3aed;
  color: #ffffff;
}
</style>
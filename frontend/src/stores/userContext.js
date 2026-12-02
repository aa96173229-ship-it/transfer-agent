import { reactive } from 'vue'

export const userContext = reactive({
  profile: {
    grade: '大一 (準備升大二)',
    currentDept: '資訊管理學系',
    targetDept: '資訊工程學系',
    transferMode: 'minor_double',
    completedCredits: 18
  },
  transcript: {
    stats: null,     // { totalCredits, avgScore, failedCount, calculusSemesters }
    courses: []      // [{ semester, name, credits, score }, ...]
  }
})
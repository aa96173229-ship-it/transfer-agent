import { reactive, watch } from 'vue'

export const userContext = reactive({
  profile: {
    grade: '大一（準備升大二）',
    currentDept: '資訊管理學系',
    targetDept: '',      // 第 1 頁單選／彙整字串（例如：'資訊工程學系' 或 '資訊工程學系、數學系'）
    targetDepts: [],     // 第 2 頁複選陣列（例如：['資訊工程學系']）
    transferMode: 'transfer',
    completedCredits: 0
  },
  transcript: {
    stats: {},
    courses: []
  }
})

// 規則 2：不可自己系轉自己系 — 當「目前科系」改變時，自動從目標科系中移除
watch(
  () => userContext.profile.currentDept,
  (newCurrent) => {
    if (!newCurrent) return
    const filtered = (userContext.profile.targetDepts || []).filter(
      (d) => d !== newCurrent
    )
    userContext.profile.targetDepts = filtered
    if (userContext.profile.targetDept === newCurrent) {
      userContext.profile.targetDept = filtered.join('、')
    }
  }
)

// 規則 1：第 1 頁選了目標系 -> 第 2 頁自動勾選
watch(
  () => userContext.profile.targetDept,
  (newStr) => {
    const current = userContext.profile.currentDept
    const parsed = newStr
      ? newStr
          .split('、')
          .map((s) => s.trim())
          .filter((s) => s && s !== current)
      : []

    if (parsed.join('、') !== (userContext.profile.targetDepts || []).join('、')) {
      userContext.profile.targetDepts = parsed
    }
  }
)

// 規則 3：第 2 頁有勾選的系 -> 第 1 頁自動選取
watch(
  () => [...(userContext.profile.targetDepts || [])],
  (newArr) => {
    const current = userContext.profile.currentDept
    const cleanArr = newArr.filter((d) => d && d !== current)

    if (cleanArr.length !== newArr.length) {
      userContext.profile.targetDepts = cleanArr
      return
    }

    const joined = cleanArr.join('、')
    if (userContext.profile.targetDept !== joined) {
      userContext.profile.targetDept = joined
    }
  }
)
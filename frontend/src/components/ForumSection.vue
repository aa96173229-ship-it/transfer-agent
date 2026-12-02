<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { userContext } from '../stores/userContext'

const props = defineProps({
  apiUrl: {
    type: String,
    required: true
  }
})

const ROLE_OPTIONS = [
  '提問中',
  '已轉系成功',
  '輔系／雙主修修讀中',
  '跨領域／校學士',
  '其他經驗分享'
]

const TOPIC_OPTIONS = [
  '轉系經驗',
  '輔系／雙主修',
  '跨領域／校學士',
  '面試／書審心得',
  '課程與學分'
]

const DEPT_OPTIONS = [
  '資工系',
  '資管系',
  '電機系',
  '數學系',
  '不限系'
]

const FULL_TO_SHORT_DEPT = {
  '資訊工程學系': '資工系',
  '資訊管理學系': '資管系',
  '電機工程學系': '電機系',
  '數學系': '數學系'
}

// 取得第 2 頁設定的目標科系（轉為簡稱以對齊文章標籤）
const preferredDeptShort = computed(() => {
  const list = userContext.profile?.targetDepts
  const raw = Array.isArray(list) && list.length > 0
    ? list[0]
    : (userContext.profile?.targetDept || '').split('、')[0]
  if (!raw) return '資工系'
  return FULL_TO_SHORT_DEPT[raw] || raw
})

const isFormOpen = ref(true)
const showAllDepts = ref(false)
const isLoading = ref(false)
const isSubmitting = ref(false)

const newPost = ref({
  author: '',
  role: '提問中',
  topic: '轉系經驗',
  department: '資工系',
  title: '',
  content: ''
})

// 當使用者在第 2 頁切換目標系時，發文預設科系同步更新
watch(
  preferredDeptShort,
  (val) => {
    if (DEPT_OPTIONS.includes(val)) {
      newPost.value.department = val
    }
  },
  { immediate: true }
)

const posts = ref([])
const replyDrafts = ref({}) // { [postId]: { role: '提問中', content: '' } }
const replyingMap = ref({})

const ensureReplyDraft = (postId) => {
  if (!replyDrafts.value[postId]) {
    replyDrafts.value[postId] = { role: '提問中', content: '' }
  }
  return replyDrafts.value[postId]
}

// 依勾選框篩選顯示文章（預設只顯示目標系與「不限系」）
const filteredPosts = computed(() => {
  if (showAllDepts.value) return posts.value
  const target = preferredDeptShort.value
  return posts.value.filter(
    (p) => p.department === target || p.department === '不限系'
  )
})

const fetchPosts = async () => {
  if (!props.apiUrl) return
  isLoading.value = true
  try {
    const res = await fetch(`${props.apiUrl}/api/forum/posts`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const data = await res.json()
    posts.value = Array.isArray(data.posts) ? data.posts : []
    posts.value.forEach((p) => ensureReplyDraft(p.id))
  } catch (err) {
    console.error('載入交流區文章失敗：', err)
  } finally {
    isLoading.value = false
  }
}

const submitPost = async () => {
  const title = newPost.value.title.trim()
  const content = newPost.value.content.trim()
  if (!title || !content || isSubmitting.value) return

  isSubmitting.value = true
  try {
    const res = await fetch(`${props.apiUrl}/api/forum/posts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        author: newPost.value.author.trim() || '匿名同學',
        role: newPost.value.role,
        topic: newPost.value.topic,
        department: newPost.value.department,
        title,
        content
      })
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const data = await res.json()
    if (data.post) {
      posts.value.unshift(data.post)
      ensureReplyDraft(data.post.id)
    }
    newPost.value.title = ''
    newPost.value.content = ''
  } catch (err) {
    alert(`發表失敗：${err.message}`)
  } finally {
    isSubmitting.value = false
  }
}

const submitReply = async (post) => {
  const draft = ensureReplyDraft(post.id)
  const content = draft.content.trim()
  if (!content || replyingMap.value[post.id]) return

  replyingMap.value[post.id] = true
  try {
    const res = await fetch(`${props.apiUrl}/api/forum/posts/${post.id}/replies`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        author: newPost.value.author.trim() || '匿名同學',
        role: draft.role,
        content
      })
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const data = await res.json()
    if (data.reply) {
      if (!Array.isArray(post.replies)) post.replies = []
      post.replies.push(data.reply)
    }
    draft.content = ''
  } catch (err) {
    alert(`回覆失敗：${err.message}`)
  } finally {
    replyingMap.value[post.id] = false
  }
}

const handleReplyEnter = (e, post) => {
  if (e.isComposing || e.keyCode === 229) return
  e.preventDefault()
  submitReply(post)
}

onMounted(() => {
  fetchPosts()
})
</script>

<template>
  <section class="card">
    <h2 class="card-title">用戶交流區</h2>
    <p class="card-desc">
      有轉系、輔系、雙主修經驗的同學可以在這裡回答問題、分享心得。身份標籤是自行選擇、<strong>尚未驗證</strong>；這裡的經驗不是官方規定，申請條件仍以條文與公告為準。請勿張貼 Email、電話、學號等個人資料。
    </p>

    <!-- 可收合的「發表新文章」區塊 -->
    <div class="compose-section">
      <button
        type="button"
        class="toggle-compose-btn"
        @click="isFormOpen = !isFormOpen"
      >
        <span>{{ isFormOpen ? '▼' : '▶' }}</span>
        <span>發表新文章</span>
      </button>

      <div v-if="isFormOpen" class="compose-form">
        <div class="form-grid-4">
          <div class="field-group">
            <label class="field-label">暱稱（選填）</label>
            <input
              v-model="newPost.author"
              type="text"
              class="dark-field"
              placeholder="匿名同學"
              maxlength="30"
            />
          </div>

          <div class="field-group">
            <label class="field-label">我的身份</label>
            <select v-model="newPost.role" class="dark-field">
              <option v-for="r in ROLE_OPTIONS" :key="r" :value="r">
                {{ r }}
              </option>
            </select>
          </div>

          <div class="field-group">
            <label class="field-label">主題</label>
            <select v-model="newPost.topic" class="dark-field">
              <option v-for="t in TOPIC_OPTIONS" :key="t" :value="t">
                {{ t }}
              </option>
            </select>
          </div>

          <div class="field-group">
            <label class="field-label">相關系</label>
            <select v-model="newPost.department" class="dark-field">
              <option v-for="d in DEPT_OPTIONS" :key="d" :value="d">
                {{ d }}
              </option>
            </select>
          </div>
        </div>

        <div class="field-group">
          <label class="field-label">標題</label>
          <input
            v-model="newPost.title"
            type="text"
            class="dark-field"
            placeholder="輸入問題或心得標題"
            maxlength="120"
          />
        </div>

        <div class="field-group">
          <label class="field-label">內容</label>
          <textarea
            v-model="newPost.content"
            class="dark-field dark-textarea"
            rows="3"
            placeholder="分享準備過程、修課建議，或描述你想詢問的細節..."
          />
        </div>

        <div>
          <button
            type="button"
            class="publish-btn"
            :disabled="isSubmitting || !newPost.title.trim() || !newPost.content.trim()"
            @click="submitPost"
          >
            {{ isSubmitting ? '發表中...' : '發表' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 篩選勾選列 -->
    <div class="filter-row">
      <label class="filter-label">
        <input
          v-model="showAllDepts"
          type="checkbox"
          class="filter-checkbox"
        />
        <span>
          顯示全部系（預設只顯示 {{ preferredDeptShort }} 與不限系的文章）
        </span>
      </label>
    </div>

    <!-- 文章列表 -->
    <div v-if="isLoading && posts.length === 0" class="empty-box">
      載入交流區文章中...
    </div>

    <div v-else-if="filteredPosts.length === 0" class="empty-box">
      目前「{{ preferredDeptShort }}」尚無相關文章，歡迎成為第一位發文分享或勾選上方「顯示全部系」查看其他系討論。
    </div>

    <div v-else class="post-list">
      <article
        v-for="post in filteredPosts"
        :key="post.id"
        class="post-card"
      >
        <!-- 標籤列 -->
        <div class="badge-row">
          <span v-if="post.isDemo" class="badge is-demo">示範內容</span>
          <span class="badge is-topic">{{ post.topic }}</span>
          <span class="badge is-dept">{{ post.department }}</span>
        </div>

        <!-- 文章標題與內文 -->
        <h3 class="post-title">{{ post.title }}</h3>
        <p class="post-content">{{ post.content }}</p>
        <div class="post-meta">
          {{ post.author }}・{{ post.role }}（自稱）・{{ post.date }}
        </div>

        <!-- 回覆列表 -->
        <div v-if="post.replies && post.replies.length" class="reply-list">
          <div
            v-for="rep in post.replies"
            :key="rep.id"
            class="reply-item"
          >
            <p class="reply-content">{{ rep.content }}</p>
            <div class="reply-meta">
              <span>{{ rep.author }}・{{ rep.role }}（自稱）・{{ rep.date }}</span>
              <span v-if="rep.isDemo" class="badge is-demo" style="margin-left: 8px;">
                示範內容
              </span>
            </div>
          </div>
        </div>

        <!-- 底部內嵌回覆列 -->
        <div class="reply-input-row">
          <select
            v-model="ensureReplyDraft(post.id).role"
            class="dark-field reply-role-select"
          >
            <option v-for="r in ROLE_OPTIONS" :key="r" :value="r">
              {{ r }}
            </option>
          </select>

          <input
            v-model="ensureReplyDraft(post.id).content"
            type="text"
            class="dark-field reply-text-input"
            placeholder="回覆或分享你的經驗"
            :disabled="replyingMap[post.id]"
            @keydown.enter="(e) => handleReplyEnter(e, post)"
          />

          <button
            type="button"
            class="reply-btn"
            :disabled="replyingMap[post.id] || !ensureReplyDraft(post.id).content.trim()"
            @click="submitReply(post)"
          >
            {{ replyingMap[post.id] ? '送出中...' : '回覆' }}
          </button>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.card {
  background: #131824;
  border: 1px solid #222b3d;
  border-radius: 16px;
  padding: 28px 32px;
}

.card-title {
  margin: 0 0 10px;
  font-size: 1.3rem;
  font-weight: 700;
  color: #f1f5f9;
}

.card-desc {
  margin: 0 0 20px;
  font-size: 0.9rem;
  line-height: 1.65;
  color: #94a3b8;
}

.card-desc strong {
  color: #e2e8f0;
  font-weight: 700;
}

/* 發表新文章摺疊區塊 */
.compose-section {
  margin-bottom: 18px;
}

.toggle-compose-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 0;
  margin-bottom: 14px;
  border: none;
  background: transparent;
  color: #f1f5f9;
  font-size: 0.95rem;
  font-weight: 700;
  cursor: pointer;
}

.compose-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-grid-4 {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-label {
  font-size: 0.85rem;
  font-weight: 700;
  color: #e2e8f0;
}

.dark-field {
  width: 100%;
  box-sizing: border-box;
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px solid #2a3447;
  background-color: #161c28;
  color: #f1f5f9;
  font-size: 0.9rem;
  outline: none;
  transition: border-color 0.15s ease;
}

.dark-field::placeholder {
  color: #64748b;
}

.dark-field:focus {
  border-color: #38bdf8;
}

.dark-textarea {
  resize: vertical;
  min-height: 82px;
  line-height: 1.55;
  font-family: inherit;
}

.publish-btn {
  padding: 10px 24px;
  border-radius: 8px;
  border: none;
  background: #38bdf8;
  color: #0f172a;
  font-size: 0.92rem;
  font-weight: 700;
  cursor: pointer;
  transition: opacity 0.15s ease;
}

.publish-btn:disabled {
  background: #335c7d;
  color: #0f172a;
  opacity: 0.65;
  cursor: not-allowed;
}

/* 篩選勾選列 */
.filter-row {
  padding: 12px 0 18px;
  border-bottom: 1px solid #1e2638;
  margin-bottom: 20px;
}

.filter-label {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 0.86rem;
  color: #94a3b8;
  cursor: pointer;
}

.filter-checkbox {
  width: 15px;
  height: 15px;
  accent-color: #38bdf8;
  cursor: pointer;
}

.empty-box {
  padding: 28px;
  border-radius: 12px;
  background: #0f141f;
  border: 1px dashed #2a3447;
  color: #94a3b8;
  font-size: 0.9rem;
  text-align: center;
}

/* 文章卡片列表 */
.post-list {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.post-card {
  padding-bottom: 22px;
  border-bottom: 1px solid #1e2638;
}

.post-card:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.badge-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}

.badge {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 700;
}

.badge.is-demo {
  background: rgba(217, 119, 6, 0.28);
  color: #fbbf24;
}

.badge.is-topic {
  background: rgba(56, 189, 248, 0.16);
  color: #7dd3fc;
}

.badge.is-dept {
  background: #222b3d;
  color: #cbd5e1;
}

.post-title {
  margin: 0 0 8px;
  font-size: 1.05rem;
  font-weight: 700;
  color: #f1f5f9;
}

.post-content {
  margin: 0 0 8px;
  font-size: 0.92rem;
  line-height: 1.65;
  color: #e2e8f0;
  white-space: pre-wrap;
}

.post-meta {
  font-size: 0.8rem;
  color: #64748b;
}

/* 回覆區塊 */
.reply-list {
  margin-top: 14px;
  padding-left: 16px;
  border-left: 2px solid #243047;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.reply-content {
  margin: 0 0 4px;
  font-size: 0.9rem;
  line-height: 1.6;
  color: #e2e8f0;
  white-space: pre-wrap;
}

.reply-meta {
  display: flex;
  align-items: center;
  font-size: 0.8rem;
  color: #64748b;
}

/* 內嵌回覆輸入列 */
.reply-input-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
}

.reply-role-select {
  width: 150px;
  flex-shrink: 0;
}

.reply-text-input {
  flex: 1;
}

.reply-btn {
  padding: 10px 20px;
  border-radius: 8px;
  border: none;
  background: #38bdf8;
  color: #0f172a;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}

.reply-btn:disabled {
  background: #335c7d;
  opacity: 0.65;
  cursor: not-allowed;
}

@media (max-width: 820px) {
  .card {
    padding: 20px;
  }
  .form-grid-4 {
    grid-template-columns: 1fr 1fr;
  }
  .reply-input-row {
    flex-wrap: wrap;
  }
  .reply-role-select {
    width: 100%;
  }
}
</style>
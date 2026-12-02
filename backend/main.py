import time
import os
import json
from typing import Optional, Dict, Any
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types
import psycopg2
from pgvector.psycopg2 import register_vector

load_dotenv()

app = FastAPI()

# 設定 CORS 白名單：允許你的 Vercel 正式網址與本地開發網址
origins = [
    "http://localhost:5173",
    "https://transfer-agent-steel.vercel.app/",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_origin_regex=r"https://.*\.vercel\.app|http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化 Gemini 客戶端（會自動讀取環境變數 GEMINI_API_KEY）
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# 設定 AI Agent 的角色與轉系基本規則
SYSTEM_INSTRUCTION = """
你是一位專業且親切的大學跨領域與轉系諮詢 AI 助理。
請根據提供的【使用者目前背景與成績】以及【參考資料】回答使用者的問題。
1. 請務必先確認【使用者目前背景】中的「申請管道」（例如：轉系、輔系或雙主修、校學士／學分學程），並針對該管道的規則回答，不要把「轉系」與「輔系／雙主修」混為一談。
2. 關於使用者的科系、年級、學分與成績，直接依據【使用者目前背景與成績】判斷。
3. 關於各系規定與門檻，請「嚴格」根據【參考資料】回答；如果參考資料中沒有該管道的相關資訊，請直接回覆「目前的資料庫中尚未收錄該管道的詳細規定，建議直接洽詢該系系辦或參考教務處最新簡章」，絕對不要自行編造。
"""

class ChatRequest(BaseModel):
    message: str
    user_context: Optional[Dict[str, Any]] = None

MODE_LABELS = {
    "minor_double": "保留本系，同時修目標系（輔系或雙主修）",
    "transfer": "完全轉到目標系（轉系）",
    "interdisciplinary": "自己設計跨領域課程（校學士／學分學程）",
}

def format_user_context(ctx: Optional[Dict[str, Any]]) -> str:
    if not ctx:
        return "（使用者尚未提供個人資料與成績）"

    p = ctx.get("profile") or {}
    s = ctx.get("stats") or {}
    courses = ctx.get("courses") or []

    mode_text = MODE_LABELS.get(p.get("transferMode", ""), "未選擇")

    lines = [
        "【使用者目前背景】",
        f"- 目前年級：{p.get('grade', '未填寫')}",
        f"- 目前科系：{p.get('currentDept', '未填寫')}",
        f"- 目標學系：{p.get('targetDept') or '未填寫'}",
        f"- 申請管道：{mode_text}",
        f"- 目前累積學分（不含本學期）：{p.get('completedCredits', '未填寫')}",
    ]

    if s:
        lines.extend([
            "【歷年成績統計】",
            f"- 加權平均：{s.get('avgScore', '-')}",
            f"- 總學分數：{s.get('totalCredits', '-')}",
            f"- 不及格科數：{s.get('failedCount', '-')}",
            f"- 微積分通過學期數：{s.get('calculusSemesters', '-')}",
        ])

    if courses:
        course_list = "、".join([f"{c['name']}({c['score']}分)" for c in courses])
        lines.append(f"【修課明細】{course_list}")

    return "\n".join(lines)

def search_knowledge(query: str, top_k: int = 5) -> str:
    # 1. 把使用者的問題轉成 768 維向量
    embed_res = client.models.embed_content(
        model="gemini-embedding-001",
        contents=query,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    query_vector = embed_res.embeddings[0].values

    # 2. 連線到 Neon 用餘弦距離 (<=>) 找出最相近的前 top_k 筆資料
    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    register_vector(conn)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT department, content
        FROM transfer_docs
        ORDER BY embedding <=> %s::vector
        LIMIT %s
        """,
        (query_vector, top_k)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()

    if not rows:
        return "（目前資料庫中沒有任何參考資料）"
    return "\n".join([f"[{dept}] {content}" for dept, content in rows])

@app.get("/")
def read_root():
    return {"status": "ok"}

@app.post("/api/chat")
def chat(req: ChatRequest):
    print("收到 user_context:", req.user_context, flush=True)
    user_context_text = format_user_context(req.user_context)

    p = (req.user_context or {}).get("profile") or {}
    target_dept = p.get("targetDept", "")
    mode_text = MODE_LABELS.get(p.get("transferMode", ""), "")
    rag_query = f"{target_dept} {mode_text} {req.message}".strip()

    for attempt in range(2):  # 最多嘗試 2 次
        try:
            context = search_knowledge(rag_query, top_k=5)
            prompt = f"""
【使用者目前背景與成績】
{user_context_text}

【參考資料】
{context}

【使用者問題】
{req.message}
"""
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                ),
            )
            return {"reply": response.text}
        except Exception as e:
            error_msg = str(e)
            print(f"第 {attempt + 1} 次嘗試失敗：", error_msg, flush=True)

            if ("503" in error_msg or "UNAVAILABLE" in error_msg) and attempt == 0:
                time.sleep(2)
                continue

            if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg:
                raise HTTPException(status_code=429, detail="請求太頻繁，請等 1 分鐘後再試。")
            if "503" in error_msg or "UNAVAILABLE" in error_msg:
                raise HTTPException(status_code=503, detail="AI 伺服器目前尖峰壅塞，請稍後再試一次。")
            raise HTTPException(status_code=500, detail=error_msg)

@app.post("/api/parse-transcript")
async def parse_transcript(file: UploadFile = File(...)):
    # 檢查檔案大小（限制 4MB）
    contents = await file.read()
    if len(contents) > 4 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="檔案超過 4MB 上限")

    prompt = """
        請辨識這張大學歷年成績單圖片，將所有修課紀錄整理成 JSON 陣列。
        嚴格遵守以下規則：
1. 不要輸出任何個人識別資訊（姓名、學號、身分證字號）。
2. 只回傳純 JSON 陣列，格式如下：
            [{"semester": "114-1", "name": "計算機概論", "credits": 3, "score": 85}]
3. credits 與 score 必須為數字；若為通過/停修等無分數科目可略過。
    """

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[
                types.Part.from_bytes(
                    data=contents,
                    mime_type=file.content_type or "image/jpeg"
                ),
                prompt
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )
        courses = json.loads(response.text)
        return {"courses": courses}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"辨識失敗：{str(e)}")
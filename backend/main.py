import time
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types
import psycopg2
from pgvector.psycopg2 import register_vector
import json
from fastapi import FastAPI, HTTPException, UploadFile, File
from typing import Optional, Dict, Any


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
你是一位專業且親切的大學轉系諮詢 AI 助理。
請根據提供的【使用者目前背景與成績】以及【參考資料】回答使用者的問題。
- 關於使用者的科系、年級、學分與成績，請直接依據【使用者目前背景與成績】回答。
- 關於各系轉系規定與門檻，請「嚴格」根據【參考資料】回答；如果參考資料中沒有提到相關資訊，請直接回覆「目前的轉系資料中沒有這項資訊，建議直接洽詢該系系辦或參考教務處最新簡章」，絕對不要自行編造。
回答請保持條理清晰、簡潔易懂。
"""

class ChatRequest(BaseModel):
    message: str
    user_context: Optional[Dict[str, Any]] = None

def search_knowledge(query: str, top_k: int = 3) -> str:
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


def format_user_context(ctx: Optional[Dict[str, Any]]) -> str:
    if not ctx:
        return "（使用者尚未提供個人資料與成績）"

    p = ctx.get("profile") or {}
    s = ctx.get("stats") or {}
    courses = ctx.get("courses") or []

    lines = [
        "【使用者目前背景】",
        f"- 目前年級：{p.get('grade', '未填寫')}",
        f"- 目前科系：{p.get('currentDept', '未填寫')}",
        f"- 目標學系：{p.get('targetDept', '未填寫')}",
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

@app.get("/")
def read_root():
    return {"status": "ok", "message": "轉系 AI Agent 後端運作中"}

@app.post("/api/chat")
def chat(req: ChatRequest):
    print("收到 user_context:", req.user_context, flush=True)
    user_context_text = format_user_context(req.user_context)

    for attempt in range(2):  # 最多嘗試 2 次
        try:
            context = search_knowledge(req.message, top_k=3)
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
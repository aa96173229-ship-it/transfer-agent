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

class AnalyzeRequest(BaseModel):
    user_context: Optional[Dict[str, Any]] = None
    computed_rows: Optional[list] = None

@app.post("/api/analyze")
def analyze_pathway(req: AnalyzeRequest):
    ctx = req.user_context or {}
    p = ctx.get("profile") or {}
    user_context_text = format_user_context(ctx)

    # 取得第 2 頁選擇的科系清單與申請管道
    target_depts = p.get("targetDepts") or []
    if not target_depts and p.get("targetDept"):
        target_depts = [d.strip() for d in str(p.get("targetDept")).split("、") if d.strip()]
    if not target_depts:
        target_depts = ["資訊工程學系"]

    raw_mode = p.get("transferMode", "transfer")
    mode_text = MODE_LABELS.get(raw_mode, "完全轉到目標系（轉系）")

    # 同時檢索「申請管道規則」與「歷年公告／名額／標準」
    rag_chunks = []
    if raw_mode == "interdisciplinary":
        rag_chunks.append(search_knowledge(f"校學士 跨領域學分學程 {mode_text} 規定", top_k=5))
    for dept in target_depts:
        rag_chunks.append(search_knowledge(f"{dept} {mode_text} 資格 門檻 學分 審查標準", top_k=4))
        rag_chunks.append(search_knowledge(f"{dept} 115 114 歷年 轉系 輔系 名額 公告", top_k=4))

    retrieved_docs = "\n\n".join(dict.fromkeys(rag_chunks))

    # 指定 history_by_dept 必須包含的科系 Key，確保前端分頁能 100% 對應
    expected_history_keys = (
        ["校學士／跨領域學分學程"] + target_depts
        if raw_mode == "interdisciplinary"
        else target_depts
    )
    history_keys_json = json.dumps(expected_history_keys, ensure_ascii=False)

    print("=== [Analyze] 餵給 AI 的個人資料 ===\n", user_context_text, flush=True)
    print("=== [Analyze] 撈到的資料庫條文 ===\n", retrieved_docs[:500], flush=True)

    prompt = f"""
你是一位大學跨領域與轉系規則分析引擎。請嚴格根據【使用者目前背景與成績】以及【資料庫參考條文】，生成資格判斷表、歷年規定整理與建議，並只輸出合法的 JSON（不要加 markdown 標記）。

【嚴格遵守規則】
1. 只能依據【資料庫參考條文】中的規定、學年度與數字整理，嚴禁自行編造未出現的門檻、名額、日期或法規條號。
2. `comparison_rows`：
   - 逐一核對使用者的【修課明細】與【歷年成績統計】，在 items 中標記：
     - `"check"`：已明確符合該項條件
     - `"cross"`：明確未達標或缺修該科目
     - `"warn"`：需注意的審查標準、名額風險或尚缺當年公告細節的提醒
     - `"bullet"`：一般程序說明、申請時間或應修學分規定
   - `statusType` 只能填 `"green"`、`"amber"` 或 `"red"`。
   - `citations` 只能列出【資料庫參考條文】中實際出現的法規或公告來源；若屬於摘要整理，將 `"summary"` 設為 `true`。
   - 若選「轉系」或「輔系／雙主修」，為每個目標學系各自產生一筆；若選「校學士／學分學程」，則產生跨領域規劃的判斷列。
3. `history_by_dept`（歷年規定與資料庫條文整理）：
   - 必須包含以下所有 Key：{history_keys_json}。
   - 針對每個 Key，從【資料庫參考條文】找出該科系／管道的歷年公告或現行規定，依學年度或公告類別分組放進 `blocks`（例如 `115 學年度`、`114 學年度公告` 或 `資料庫收錄規定`）。
   - 若資料庫中沒有某學年度的資料，絕對不要編造；若該科系在資料庫完全查無相關規定，請在 `blocks` 放一筆說明「目前資料庫尚未收錄該科系的歷年公告條文」。
4. `roadmap_steps`：根據使用者選擇的「申請管道」與成績缺口，產生 3 到 4 個具體執行步驟（title 不要自己加「1. 2.」編號）。

【輸出 JSON 格式範例】
{{
  "comparison_rows": [
    {{
      "id": "math-transfer",
      "pathTitle": "轉系（數學系）",
      "pathSub": "轉到目標系，原系身分結束",
      "statusType": "amber",
      "statusBadge": "需進一步確認",
      "statusSub": "缺當年審查細節",
      "items": [
        {{ "type": "bullet", "text": "招收名額與申請時間說明..." }},
        {{ "type": "check", "text": "資格：微積分已修及格..." }}
      ],
      "citations": [
        {{ "title": "114學年度轉系公告", "meta": "教務處公告", "summary": true }}
      ]
    }}
  ],
  "history_by_dept": {{
    "數學系": {{
      "shortName": "數學系",
      "intro": "下列為資料庫收錄之往年與現行公告整理，名額與標準每年可能調整，申請前請以當年教務處公告為準。",
      "blocks": [
        {{
          "yearTitle": "114 學年度公告",
          "lines": [
            "招收名額：二年級 6 人、三年級 2 人。",
            "資格：微積分一學年（或一學期）成績達 75 分以上。",
            "審查：資料審查 50% + 口試 50%。"
          ],
          "source": "來源：資料庫收錄之教務處公告／系所文件"
        }}
      ]
    }}
  }},
  "plain_explanation": "一段約 80～120 字的白話總結，說明使用者目前的成績表現與該申請管道的注意事項。",
  "action_bullets": [
    "具體努力方向 1",
    "具體努力方向 2",
    "具體努力方向 3"
  ],
  "roadmap_steps": [
    {{
      "title": "待最新學年度公告發布後，核對目標學系的名額與審查標準",
      "reason": "理由：申請須符合當年度審查標準與名額。（對應：相關申請辦法）"
    }}
  ]
}}

【使用者目前背景與成績】
{user_context_text}

【資料庫參考條文】
{retrieved_docs}
"""

    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                ),
            )
            raw_text = response.text.strip()
            if raw_text.startswith("```"):
                raw_text = raw_text.strip("`").removeprefix("json").strip()
            return json.loads(raw_text)
        except Exception as e:
            error_msg = str(e)
            print(f"[Analyze] 第 {attempt + 1} 次嘗試失敗：", error_msg, flush=True)
            if ("503" in error_msg or "UNAVAILABLE" in error_msg) and attempt == 0:
                time.sleep(2)
                continue
            raise HTTPException(status_code=500, detail=f"AI 分析失敗：{error_msg}")
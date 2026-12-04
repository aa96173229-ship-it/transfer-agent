import time
import os
import json
from typing import Optional, Dict, Any, List, Literal
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from google import genai
from google.genai import types
import psycopg2
from pgvector.psycopg2 import register_vector
import re

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_origin_regex=r"https://.*\.vercel\.app|http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化 Gemini 客戶端
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

SYSTEM_INSTRUCTION = """
你是一位專業且親切的大學跨領域與轉系諮詢 AI 助理。
請根據提供的【使用者目前背景與成績】以及【參考資料】回答使用者的問題。
1. 請務必先確認【使用者目前背景】中的「申請管道」（例如：轉系、輔系或雙主修、校學士／學分學程），並針對該管道的規則回答，不要把「轉系」與「輔系／雙主修」混為一談。
2. 關於使用者的科系、年級、學分與成績，直接依據【使用者目前背景與成績】判斷。
3. 關於各系規定與門檻，請「嚴格」根據【參考資料】回答，並可附上參考資料中的官方 PDF 網址供使用者查閱；如果參考資料中沒有該管道的相關資訊，請直接回覆「目前的資料庫中尚未收錄該管道的詳細規定，建議直接洽詢該系系辦或參考教務處最新簡章」，絕對不要自行編造。
"""

class ChatRequest(BaseModel):
    message: str
    user_context: Optional[Dict[str, Any]] = None

MODE_LABELS = {
    "minor_double": "保留本系，同時修目標系（輔系或雙主修）",
    "transfer": "完全轉到目標系（轉系）",
    "interdisciplinary": "自己設計跨領域課程（校學士／學分學程）",
}

def get_db_conn():
    return psycopg2.connect(os.getenv("DATABASE_URL"))

def format_user_context(ctx: Optional[Dict[str, Any]]) -> str:
    if not ctx:
        return "（使用者尚未提供個人資料與成績）"

    p = ctx.get("profile") or {}
    s = ctx.get("stats") or {}
    courses = ctx.get("courses") or []

    mode_text = MODE_LABELS.get(p.get("transferMode", ""), "未選擇")
    target_display = p.get("targetDept") or "、".join(p.get("targetDepts") or []) or "未填寫"

    lines = [
        "【使用者目前背景】",
        f"- 目前年級：{p.get('grade', '未填寫')}",
        f"- 目前科系：{p.get('currentDept', '未填寫')}",
        f"- 目標學系：{target_display}",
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

def search_knowledge(query: str, top_k: int = 5, exclude_contacts: bool = False) -> str:
    embed_res = client.models.embed_content(
        model="gemini-embedding-001",
        contents=query,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    query_vector = embed_res.embeddings[0].values

    conn = get_db_conn()
    register_vector(conn)
    cur = conn.cursor()
    try:
        if exclude_contacts:
            cur.execute(
                """
                SELECT department, content
                FROM transfer_docs
                WHERE content NOT LIKE '【官方聯絡資訊】%%'
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (query_vector, top_k)
            )
        else:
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
    finally:
        cur.close()
        conn.close()

    if not rows:
        return "（目前資料庫中沒有任何參考資料）"
    return "\n".join([f"[{dept}] {content}" for dept, content in rows])

def get_official_contacts(target_depts: List[str]) -> str:
    """直接透過 SQL 精準撈取目標科系與教務處註冊組的官方聯絡資訊（免呼叫 Embedding API）"""
    conn = get_db_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT department, content
            FROM transfer_docs
            WHERE content LIKE '【官方聯絡資訊】%%'
              AND (department = '教務處註冊組' OR department = ANY(%s))
            """,
            (target_depts,)
        )
        rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    if not rows:
        return "（資料庫尚未收錄指定科系的聯絡資訊）"
    return "\n".join([f"[{dept}] {content}" for dept, content in rows])

def handle_gemini_error(e: Exception, prefix: str = ""):
    error_msg = str(e)
    tag = f"[{prefix}] " if prefix else ""
    if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg:
        raise HTTPException(status_code=429, detail="AI 請求太頻繁，請等 1 分鐘後再試。")
    if "503" in error_msg or "UNAVAILABLE" in error_msg:
        raise HTTPException(status_code=503, detail="AI 伺服器目前尖峰壅塞，請稍後再試一次。")
    raise HTTPException(status_code=500, detail=f"{tag}{error_msg}")

# ==========================================
# 交流區資料表初始化（伺服器啟動時執行一次）
# ==========================================

def init_forum_db():
    conn = get_db_conn()
    cur = conn.cursor()
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS forum_posts (
                id SERIAL PRIMARY KEY,
                author VARCHAR(50) NOT NULL DEFAULT '匿名同學',
                role VARCHAR(50) NOT NULL DEFAULT '提問中',
                topic VARCHAR(50) NOT NULL DEFAULT '轉系經驗',
                department VARCHAR(50) NOT NULL DEFAULT '不限系',
                title VARCHAR(200) NOT NULL,
                content TEXT NOT NULL,
                is_demo BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS forum_replies (
                id SERIAL PRIMARY KEY,
                post_id INTEGER REFERENCES forum_posts(id) ON DELETE CASCADE,
                author VARCHAR(50) NOT NULL DEFAULT '匿名同學',
                role VARCHAR(50) NOT NULL DEFAULT '提問中',
                content TEXT NOT NULL,
                is_demo BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        cur.execute("SELECT COUNT(*) FROM forum_posts;")
        if cur.fetchone()[0] == 0:
            cur.execute(
                """
                INSERT INTO forum_posts (author, role, topic, department, title, content, is_demo, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, TRUE, '2026-11-30 12:00:00')
                RETURNING id;
                """,
                (
                    "示範資料",
                    "提問中",
                    "轉系經驗",
                    "資工系",
                    "(示範) 資管轉資工，申請前要準備什麼？",
                    "想問轉系申請要先找系上簽章嗎？審查資料大概要附哪些？",
                ),
            )
            demo_post_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO forum_replies (post_id, author, role, content, is_demo, created_at)
                VALUES (%s, %s, %s, %s, TRUE, '2026-11-30 14:00:00');
                """,
                (
                    demo_post_id,
                    "示範資料",
                    "已轉系成功",
                    "(示範回覆) 申請表需轉入、轉出系所核章，系所規定文件送轉入系所；實際流程請以當年教務處公告為準。",
                ),
            )
        conn.commit()
        print("交流區資料表檢查／初始化完成", flush=True)
    except Exception as e:
        print(f"啟動時初始化交流區資料表失敗：{e}", flush=True)
    finally:
        cur.close()
        conn.close()

@app.on_event("startup")
def on_startup():
    init_forum_db()

# ==========================================
# 核心 AI 與資料分析 API
# ==========================================

@app.get("/")
def read_root():
    return {"status": "ok"}

@app.post("/api/chat")
def chat(req: ChatRequest):
    user_context_text = format_user_context(req.user_context)

    p = (req.user_context or {}).get("profile") or {}
    target_dept = p.get("targetDept", "")
    mode_text = MODE_LABELS.get(p.get("transferMode", ""), "")
    rag_query = f"{target_dept} {mode_text} {req.message}".strip()

    for attempt in range(2):
        try:
            context = search_knowledge(rag_query, top_k=6, exclude_contacts=False)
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
            print(f"[Chat] 第 {attempt + 1} 次嘗試失敗：{error_msg}", flush=True)
            if ("503" in error_msg or "UNAVAILABLE" in error_msg) and attempt == 0:
                time.sleep(2)
                continue
            handle_gemini_error(e, "對話失敗")

@app.post("/api/parse-transcript")
async def parse_transcript(file: UploadFile = File(...)):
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

    for attempt in range(2):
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
            error_msg = str(e)
            if ("503" in error_msg or "UNAVAILABLE" in error_msg) and attempt == 0:
                time.sleep(2)
                continue
            handle_gemini_error(e, "成績單辨識失敗")

class AnalyzeRequest(BaseModel):
    user_context: Optional[Dict[str, Any]] = None

def sanitize_urls_against_docs(data: Any, allowed_context: str) -> Any:
    """確保 AI 回傳的所有網址都一字不差存在於資料庫條文中，防止拼錯或幻覺導致 404"""
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            if k in ("url", "sourceUrl", "websiteUrl") and isinstance(v, str):
                cleaned[k] = v if (v.startswith("http") and v in allowed_context) else ""
            elif k == "source" and isinstance(v, str):
                cleaned[k] = re.sub(
                    r"https?://[^\s）)」，、\"']+",
                    lambda m: m.group(0) if m.group(0) in allowed_context else "",
                    v,
                )
            elif k == "sources" and isinstance(v, list):
                cleaned[k] = [
                    item for item in v
                    if isinstance(item, str) and (not item.startswith("http") or item in allowed_context)
                ]
            else:
                cleaned[k] = sanitize_urls_against_docs(v, allowed_context)
        return cleaned
    if isinstance(data, list):
        return [sanitize_urls_against_docs(item, allowed_context) for item in data]
    return data


@app.post("/api/analyze")
def analyze_pathway(req: AnalyzeRequest):
    ctx = req.user_context or {}
    p = ctx.get("profile") or {}
    user_context_text = format_user_context(ctx)

    target_depts = p.get("targetDepts") or []
    if not target_depts and p.get("targetDept"):
        target_depts = [d.strip() for d in str(p.get("targetDept")).split("、") if d.strip()]
    if not target_depts:
        target_depts = ["資訊工程學系"]

    raw_mode = p.get("transferMode", "transfer")
    mode_text = MODE_LABELS.get(raw_mode, "完全轉到目標系（轉系）")

    # 排除聯絡資訊，讓向量檢索專心抓出法規、門檻與歷年公告
    rag_chunks = []
    if raw_mode == "interdisciplinary":
        rag_chunks.append(search_knowledge(f"校學士 跨領域學分學程 {mode_text} 規定", top_k=5, exclude_contacts=True))
    for dept in target_depts:
        rag_chunks.append(search_knowledge(f"{dept} {mode_text} 資格 門檻 學分 審查標準", top_k=5, exclude_contacts=True))
        rag_chunks.append(search_knowledge(f"{dept} 115 114 歷年 轉系 輔系 名額 公告", top_k=4, exclude_contacts=True))

    retrieved_docs = "\n\n".join(dict.fromkeys(rag_chunks))

    expected_history_keys = (
        ["校學士／跨領域學分學程"] + target_depts
        if raw_mode == "interdisciplinary"
        else target_depts
    )
    history_keys_json = json.dumps(expected_history_keys, ensure_ascii=False)

    prompt = f"""
你是一位大學跨領域與轉系規則分析引擎。請嚴格根據【使用者目前背景與成績】以及【資料庫參考條文】，生成資格判斷表、歷年規定整理與建議，並只輸出合法的 JSON（不要加 markdown 標記）。

【嚴格遵守規則】
1. 只能依據【資料庫參考條文】中的規定、學年度與數字整理，嚴禁自行編造未出現的門檻、名額、日期、法規條號或網址。
2. `comparison_rows`：
  - 逐一核對使用者的【修課明細】與【歷年成績統計】，在 items 中標記：
    - `"check"`：已明確符合該項條件
    - `"cross"`：明確未達標或缺修該科目
    - `"warn"`：需注意的審查標準、名額風險或尚缺當年公告細節的提醒
    - `"bullet"`：一般程序說明、申請時間或應修學分規定
  - `statusType` 只能填 `"green"`、`"amber"` 或 `"red"`。
  - `citations` 只能列出【資料庫參考條文】中實際出現的法規或公告來源；`url` 請直接複製參考條文中的原始網址（若無則填 `""`）；若屬於摘要整理，將 `"summary"` 設為 `true`。
  - 若選「轉系」或「輔系／雙主修」，為每個目標學系各自產生一筆；若選「校學士／學分學程」，則產生跨領域規劃的判斷列。
3. `history_by_dept`（歷年規定與資料庫條文整理）：
  - 必須包含以下所有 Key：{history_keys_json}。
  - 針對每個 Key，從【資料庫參考條文】找出該科系／管道的歷年公告或現行規定，依學年度或公告類別分組放進 `blocks`。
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
        {{
          "title": "114學年度轉系公告",
          "meta": "教務處公告",
          "url": " https://w2.math.ncu.edu.tw/",
          "summary": true
        }}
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
            "招收名額：二年級 7 人、三年級 0 人。",
            "資格（外系轉二年級）：修習微積分上下學期，且上學期須及格。"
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
            parsed = json.loads(raw_text)
            return sanitize_urls_against_docs(parsed, retrieved_docs)
        except Exception as e:
            error_msg = str(e)
            print(f"[Analyze] 第 {attempt + 1} 次嘗試失敗：{error_msg}", flush=True)
            if ("503" in error_msg or "UNAVAILABLE" in error_msg) and attempt == 0:
                time.sleep(2)
                continue
            handle_gemini_error(e, "AI 分析失敗")


class DocumentsRequest(BaseModel):
    user_context: Optional[Dict[str, Any]] = None


@app.post("/api/documents")
def get_required_documents(req: DocumentsRequest):
    ctx = req.user_context or {}
    p = ctx.get("profile") or {}
    user_context_text = format_user_context(ctx)

    current_dept = p.get("currentDept") or "原學系"
    target_depts = p.get("targetDepts") or []
    if not target_depts and p.get("targetDept"):
        target_depts = [d.strip() for d in str(p.get("targetDept")).split("、") if d.strip()]
    if not target_depts:
        target_depts = ["資訊工程學系"]

    raw_mode = p.get("transferMode", "transfer")
    mode_text = MODE_LABELS.get(raw_mode, "完全轉到目標系（轉系）")

    # 1. 檢索備審文件規定（排除聯絡卡）
    rag_chunks = []
    if raw_mode == "interdisciplinary":
        rag_chunks.append(search_knowledge("校學士 跨領域學分學程 申請表 學習計畫書 審查資料", top_k=5, exclude_contacts=True))
    for dept in target_depts:
        rag_chunks.append(search_knowledge(f"{dept} {mode_text} 備審資料 申請表 成績單 審查資料 核章", top_k=5, exclude_contacts=True))

    # 2. 直接用 SQL 精準撈取系辦與註冊組聯絡方式（不耗費 Embedding 額度）
    contacts_docs = get_official_contacts(target_depts)
    retrieved_docs = "\n\n".join(dict.fromkeys(rag_chunks)) + "\n\n【官方聯絡資訊資料】\n" + contacts_docs

    expected_keys = (
        ["校學士／跨領域學分學程"] + target_depts
        if raw_mode == "interdisciplinary"
        else target_depts
    )
    keys_json = json.dumps(expected_keys, ensure_ascii=False)

    prompt = f"""
你是一位大學轉系與跨領域申請文件整理助手。請嚴格根據【使用者目前背景】與【資料庫參考條文】，為使用者整理「需要準備的備審資料清單」與「系辦聯絡方式」，並只輸出合法的 JSON（不要加 markdown 標記）。

【嚴格遵守規則】
1. `departments_data` 必須包含以下所有 Key：{keys_json}。
2. 每個 Key 底下的 `sections` 代表申請管道分類（例如 `"轉系"`、`"輔系／雙主修"` 或 `"校學士／跨領域學分學程"`），請優先列出使用者選擇的管道（目前為：{mode_text}）。
3. 每一項 `items` 必須包含：
  - `id`：唯一字串（如 `"doc-1"`）
  - `title`：文件名稱。若涉及原學系核章，請直接帶入使用者的目前科系「{current_dept}」（例如：`轉入系、轉出系（{current_dept}）核章`）。
  - `badgeType`：只能填 `"summary"`（條文摘要整理）、`"suggestion"`（非官方強制，但有助審查的建議文件）或 `"none"`（一般官方規定文件）。
  - `badgeText`：若 `badgeType` 為 `"summary"` 填 `"依公告摘要"`；為 `"suggestion"` 填 `"建議（非官方要求）"`；為 `"none"` 填 `""`。
  - `description`：說明內容、繳交方式、頁數限制或成績門檻提醒。
  - `sourceTitle`：出處法規或公告名稱（嚴格依據【資料庫參考條文】；若為非官方建議可填 `""`）。
  - `sourceMeta`：文號或版本日期（如 `"(114.03.26 中大教註字第1141100155號)"`，若無則填 `""`）。
  - `sourceUrl`：直接複製該條文在資料庫中的原始網址（若無則填 `""`，嚴禁編造）。
4. `contact`（系辦聯絡卡片）：只能填寫【官方聯絡資訊資料】中明確出現的電話、分機、信箱與網站；**若資料庫中查無該系分機或信箱，請直接填 `"資料庫未收錄，請至該系官網確認"`，嚴禁自行猜測或編造**。
5. `registrar_contact`（教務處註冊組卡片）：整理【官方聯絡資訊資料】中的註冊組聯絡資訊。

【輸出 JSON 格式範例】
{{
  "departments_data": {{
    "資訊工程學系": {{
      "shortName": "資工系",
      "sections": [
        {{
          "sectionTitle": "轉系",
          "items": [
            {{
              "id": "cs-1",
              "title": "轉系所申請表（需家長或監護人簽章）",
              "badgeType": "none",
              "badgeText": "",
              "description": "向註冊組洽取，或到教務處網站下載。",
              "sourceTitle": "114學年度轉系公告・公告 說明二(2)",
              "sourceMeta": "(114.03.26 中大教註字第1141100155號)",
              "sourceUrl": "https://pdc.adm.ncu.edu.tw/"
            }},
            {{
              "id": "cs-2",
              "title": "轉入系、轉出系（{current_dept}）核章",
              "badgeType": "none",
              "badgeText": "",
              "description": "申請表須先送轉入、轉出系所核章，再於期限內繳回註冊組。",
              "sourceTitle": "114學年度轉系公告・公告 說明二(2)",
              "sourceMeta": "(114.03.26 中大教註字第1141100155號)",
              "sourceUrl": "https://pdc.adm.ncu.edu.tw/"
            }},
            {{
              "id": "cs-3",
              "title": "申請動機與修課規劃說明",
              "badgeType": "suggestion",
              "badgeText": "建議（非官方要求）",
              "description": "官方未強制要求，但有助於審查委員了解你的跨領域動機與修課規劃。",
              "sourceTitle": "",
              "sourceMeta": "",
              "sourceUrl": ""
            }}
          ]
        }}
      ],
      "contact": {{
        "officeTitle": "資工系：資訊工程學系系辦",
        "phone": "03-422-7151 轉 35200、35250–35252",
        "email": "ncu4500@ncu.edu.tw",
        "websiteUrl": "https://www.csie.ncu.edu.tw/"
        "sourceNote": "取自系網站頁尾與 ColleGo 系所資料"
      }}
    }}
  }},
  "registrar_contact": {{
    "officeTitle": "教務處註冊組（轉系申請）",
    "phone": "03-422-7151 轉 57124",
    "email": "chienhui@ncu.edu.tw",
    "sourceNote": "取自 114 學年度教務處公文承辦人資訊，承辦人可能異動，請以教務處網站為準"
  }}
}}

【使用者目前背景】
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
            parsed = json.loads(raw_text)
            return sanitize_urls_against_docs(parsed, retrieved_docs)
        except Exception as e:
            error_msg = str(e)
            print(f"[Documents] 第 {attempt + 1} 次嘗試失敗：{error_msg}", flush=True)
            if ("503" in error_msg or "UNAVAILABLE" in error_msg) and attempt == 0:
                time.sleep(2)
                continue
            handle_gemini_error(e, "備審清單生成失敗")


class CoursePlanRequest(BaseModel):
    path: str          # transfer / double / minor / program / bachelor
    path_label: str    # 轉系 / 雙主修 / 輔系 / 學分學程 / 校學士
    target: str        # 目標科系或學程名稱
    current_dept: str = ""

class ExtractedCourse(BaseModel):
    code: str = Field(description="課號，若條文未提供則填 '規定科目'")
    name: str = Field(description="科目名稱")
    credits: float = Field(description="學分數，若條文未註明則填 0")
    category: str = Field(description="修別，例如：系訂必修、院共同必修、核心課程")
    aliases: list[str] = Field(
        default_factory=list,
        description="常見同義課名，方便比對成績單，例如['微積分', '微積分(一)']"
    )

class CoursePlanResponse(BaseModel):
    has_course_list: bool = Field(description="資料庫條文中是否有列出具體必修科目清單")
    required_total_credits: float = Field(description="條文規定的總學分數（若無明確數字填 0）")
    summary: str = Field(description="依據資料庫條文整理的修課與學分規定說明；若查無具體課表請明說")
    courses: list[ExtractedCourse] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list, description="條文中出現的官方來源網址或法規名稱")


class PassedCourseItem(BaseModel):
    name: str
    credits: float = 0

class CoursePlanRequest(BaseModel):
    path: str          # transfer / double / minor / program / bachelor
    path_label: str    # 轉系 / 雙主修 / 輔系 / 學分學程 / 校學士
    target: str        # 目標科系或學程名稱
    current_dept: str = ""
    passed_courses: List[PassedCourseItem] = Field(default_factory=list)

class ExtractedCourse(BaseModel):
    code: str = Field(description="課號，若條文未提供則填 '規定科目'")
    name: str = Field(description="科目名稱")
    credits: float = Field(description="學分數，若條文未註明則填 0")
    category: str = Field(description="修別，例如：系訂必修、院共同必修、核心課程")
    match_status: Literal["matched", "verify", "none"] = Field(
        description="比對學生已及格課程後的狀態：matched=高度相符且學分足夠可直接抵免；verify=課名相近但屬跨學院、學分不足或僅修單學期，需向系辦確認；none=尚未修習"
    )
    matched_course_name: str = Field(
        default="",
        description="對應到學生已及格清單中的哪一門課（未匹配則填空字串）"
    )
    match_reason: str = Field(
        default="",
        description="簡短說明比對依據或抵免提醒（例如：已修「計算機程式設計」(3學分)，課名相近但跨系建議確認是否可抵免）"
    )

class CoursePlanResponse(BaseModel):
    has_course_list: bool = Field(description="資料庫條文中是否有列出具體必修科目清單")
    required_total_credits: float = Field(description="條文規定的總學分數（若無明確數字填 0）")
    summary: str = Field(description="依據資料庫條文整理的修課與學分規定說明；若查無具體課表請明說")
    courses: List[ExtractedCourse] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list, description="條文中出現的官方來源網址或法規名稱")


@app.post("/api/course-plan", response_model=CoursePlanResponse)
def generate_course_plan(req: CoursePlanRequest):
    if not req.target.strip():
        return CoursePlanResponse(
            has_course_list=False,
            required_total_credits=0,
            summary="請先選擇目標科系或學程。",
            courses=[],
            sources=[],
        )

    rag_query = f"{req.target} {req.path_label} 必修科目 應修學分 課程規定"
    retrieved_docs = search_knowledge(rag_query, top_k=8, exclude_contacts=True)

    if "沒有任何參考資料" in retrieved_docs:
        return CoursePlanResponse(
            has_course_list=False,
            required_total_credits=0,
            summary=f"資料庫目前尚無「{req.target}」的{req.path_label}相關條文。",
            courses=[],
            sources=[],
        )

    passed_lines = (
        "\n".join([f"- {c.name}（{c.credits} 學分）" for c in req.passed_courses])
        if req.passed_courses
        else "（學生尚未輸入或無已及格科目）"
    )

    prompt = f"""
你是大學「校園規則導航助手」的課表檢索與抵免比對模組。
請【嚴格依據】下方【資料庫檢索結果】整理「{req.target}」在「{req.path_label}」路徑下的必修科目與學分規定，並逐一比對【學生已及格科目清單】。

【條文萃取規則】
1. 只能根據【資料庫檢索結果】整理，絕對不可編造條文裡沒寫的科目或學分數。
2. 若條文只有寫總學分門檻（例如「須修畢專業必修至少 20 學分」），但資料庫未收錄具體科目明細表，請將 has_course_list 設為 false、courses 留空，並在 summary 中誠實說明。
3. sources 請列出條文中實際出現的法規名稱或官方網址（https://...）。

【AI 課程比對與抵免判斷規則（非常重要）】
- 學生目前就讀科系：{req.current_dept or '未填寫'}；目標科系／學程：{req.target}。
- 允許語意與同義課名判斷（例如「程式設計(一)」與「計算機程式設計」、「經濟學原理」與「經濟學」、「初級會計學」與「會計學」可視為相關課程）。
- **嚴格一對一核銷**：學生已及格清單中的每一門課，**最多只能匹配一門必修課**。例如學生只修過一門「計算機概論」，最多只能對應「計算機概論(一)」，「計算機概論(二)」必須標記為 `"none"`。
- `match_status` 分類標準：
  1. `"matched"`：課名語意相符、期別一致、學分數 >= 規定學分，且屬於同學院共同必修（如微積分）或無跨院抵免疑慮。
  2. `"verify"`：課名相近或可對應，但屬於**跨學院／跨系同名課程**（例如管院修的計算機概論對應資工系必修）、**學分數少於規定**，或學生只修過未分上下學期的單學期課程對應「(一)」。請在 `match_reason` 簡短說明原因（25 字內），提醒學生確認是否可抵免。
  3. `"none"`：學生清單中沒有對應課程，或該及格課程已被其他必修課配對使用。

【學生已及格科目清單】
{passed_lines}

【資料庫檢索結果】
{retrieved_docs}
"""

    for attempt in range(2):
        try:
            ai_res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CoursePlanResponse,
                    temperature=0.1,
                ),
            )
            parsed = json.loads(ai_res.text)
            cleaned = sanitize_urls_against_docs(parsed, retrieved_docs)
            return CoursePlanResponse.model_validate(cleaned)
        except Exception as e:
            error_msg = str(e)
            print(f"[CoursePlan] 第 {attempt + 1} 次嘗試失敗：{error_msg}", flush=True)
            if ("503" in error_msg or "UNAVAILABLE" in error_msg) and attempt == 0:
                time.sleep(2)
                continue
            handle_gemini_error(e, "課表檢索失敗")
# ==========================================
# 用戶交流區 API
# ==========================================

class ForumPostCreate(BaseModel):
    author: Optional[str] = "匿名同學"
    role: str = "提問中"
    topic: str = "轉系經驗"
    department: str = "不限系"
    title: str
    content: str

class ForumReplyCreate(BaseModel):
    author: Optional[str] = "匿名同學"
    role: str = "提問中"
    content: str

@app.get("/api/forum/posts")
def list_forum_posts():
    conn = get_db_conn()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT id, author, role, topic, department, title, content, is_demo, created_at
            FROM forum_posts
            ORDER BY is_demo ASC, created_at DESC, id DESC;
        """)
        post_rows = cur.fetchall()

        cur.execute("""
            SELECT id, post_id, author, role, content, is_demo, created_at
            FROM forum_replies
            ORDER BY created_at ASC, id ASC;
        """)
        reply_rows = cur.fetchall()

        replies_by_post = {}
        for r_id, p_id, r_author, r_role, r_content, r_demo, r_created in reply_rows:
            replies_by_post.setdefault(p_id, []).append({
                "id": r_id,
                "author": r_author,
                "role": r_role,
                "content": r_content,
                "isDemo": r_demo,
                "date": r_created.strftime("%Y/%m/%d") if r_created else "",
            })

        posts = []
        for p_id, author, role, topic, dept, title, content, is_demo, created_at in post_rows:
            posts.append({
                "id": p_id,
                "author": author,
                "role": role,
                "topic": topic,
                "department": dept,
                "title": title,
                "content": content,
                "isDemo": is_demo,
                "date": created_at.strftime("%Y/%m/%d") if created_at else "",
                "replies": replies_by_post.get(p_id, []),
            })
        return {"posts": posts}
    finally:
        cur.close()
        conn.close()

@app.post("/api/forum/posts")
def create_forum_post(req: ForumPostCreate):
    title = req.title.strip()
    content = req.content.strip()
    if not title or not content:
        raise HTTPException(status_code=400, detail="標題與內容不可為空")

    author = (req.author or "").strip() or "匿名同學"
    conn = get_db_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO forum_posts (author, role, topic, department, title, content, is_demo)
            VALUES (%s, %s, %s, %s, %s, %s, FALSE)
            RETURNING id, created_at;
            """,
            (author, req.role, req.topic, req.department, title, content),
        )
        new_id, created_at = cur.fetchone()
        conn.commit()
        return {
            "post": {
                "id": new_id,
                "author": author,
                "role": req.role,
                "topic": req.topic,
                "department": req.department,
                "title": title,
                "content": content,
                "isDemo": False,
                "date": created_at.strftime("%Y/%m/%d"),
                "replies": [],
            }
        }
    finally:
        cur.close()
        conn.close()

@app.post("/api/forum/posts/{post_id}/replies")
def create_forum_reply(post_id: int, req: ForumReplyCreate):
    content = req.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="回覆內容不可為空")

    author = (req.author or "").strip() or "匿名同學"
    conn = get_db_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO forum_replies (post_id, author, role, content, is_demo)
            VALUES (%s, %s, %s, %s, FALSE)
            RETURNING id, created_at;
            """,
            (post_id, author, req.role, content),
        )
        new_id, created_at = cur.fetchone()
        conn.commit()
        return {
            "reply": {
                "id": new_id,
                "author": author,
                "role": req.role,
                "content": content,
                "isDemo": False,
                "date": created_at.strftime("%Y/%m/%d"),
            }
        }
    except psycopg2.errors.ForeignKeyViolation:
        conn.rollback()
        raise HTTPException(status_code=404, detail="找不到該篇文章，可能已被刪除")
    finally:
        cur.close()
        conn.close()

#block wrong link

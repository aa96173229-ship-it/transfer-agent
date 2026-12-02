import os
import psycopg2
from pgvector.psycopg2 import register_vector
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# 集中管理各處室與系辦聯絡資料（日後新增或修改只需改這裡）
CONTACTS_DATA = [
    {
        "department": "教務處註冊組",
        "office_title": "教務處註冊組（轉系／輔雙申請）",
        "phone": "03-422-7151 轉 57124",
        "email": "chienhui@ncu.edu.tw",
        "website": "https://pdc.adm.ncu.edu.tw/",
        "note": "取自 114 學年度教務處公文承辦人資訊，承辦人可能異動，請以教務處網站為準"
    },
    {
        "department": "資訊工程學系",
        "office_title": "資工系：資訊工程學系系辦",
        "phone": "03-422-7151 轉 35200、35250–35252",
        "email": "ncu4500@ncu.edu.tw",
        "website": "https://www.csie.ncu.edu.tw/",
        "note": "取自系網站頁尾與 ColleGo 系所資料"
    },
    {
        "department": "資訊管理學系",
        "office_title": "資管系：資訊管理學系系辦",
        "phone": "03-422-7151 轉 66500",
        "email": "ncu6500@ncu.edu.tw",
        "website": "https://im.mgt.ncu.edu.tw/",
        "note": "取自系網站頁尾與官方系所資料"
    },
    {
        "department": "電機工程學系",
        "office_title": "電機系：電機工程學系系辦",
        "phone": "03-422-7151 轉 34500",
        "email": "ncu4500@ee.ncu.edu.tw",
        "website": "https://www.ee.ncu.edu.tw/",
        "note": "取自系網站頁尾與官方系所資料"
    },
    {
        "department": "數學系",
        "office_title": "數學系：數學系系辦",
        "phone": "03-422-7151 轉 65100",
        "email": "math@math.ncu.edu.tw",
        "website": "https://www.math.ncu.edu.tw/",
        "note": "取自系網站頁尾與官方系所資料"
    },
]

def get_embedding(text: str):
    res = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    return res.embeddings[0].values

def seed_contacts():
    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    register_vector(conn)
    cur = conn.cursor()

    # 先清除舊的官方聯絡資訊，確保重複執行時不會產生重複資料
    cur.execute("DELETE FROM transfer_docs WHERE content LIKE '【官方聯絡資訊】%';")

    for item in CONTACTS_DATA:
        content = (
            f"【官方聯絡資訊】{item['office_title']}｜"
            f"科系單位：{item['department']}｜"
            f"電話：{item['phone']}｜"
            f"信箱：{item['email']}｜"
            f"網站：{item['website']}｜"
            f"備註：{item['note']}"
        )
        embedding = get_embedding(content)
        cur.execute(
            """
            INSERT INTO transfer_docs (department, content, embedding)
            VALUES (%s, %s, %s)
            """,
            (item["department"], content, embedding),
        )
        print(f"已寫入聯絡資訊：{item['office_title']}")

    conn.commit()
    cur.close()
    conn.close()
    print("所有處室與系辦聯絡資訊已成功寫入 Neon！")

if __name__ == "__main__":
    seed_contacts()
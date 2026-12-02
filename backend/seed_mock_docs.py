import os
import psycopg2
from pgvector.psycopg2 import register_vector
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MOCK_DOCS = [
    {
        "department": "資訊工程學系（輔系／雙主修）",
        "content": (
            "【測試資料】資訊工程學系「輔系與雙主修」申請規定（保留本系，同時修目標系）："
            "1. 申請資格：前一學年學業總平均成績達 78 分以上，且無任何科目不及格紀錄。"
            "2. 先修要求：微積分（一）及格，並修畢至少一門程式設計相關課程（如計算機概論或程式設計，成績達 75 分以上）。"
            "3. 應修學分：輔系需修滿資工系指定核心必修 20 學分（含資料結構、演算法）；雙主修需修滿資工系全部專業必修 48 學分。"
            "4. 審查方式：免筆試，採書面審查（歷年成績單、修課規劃書）。"
        ),
    },
    {
        "department": "電機工程學系（輔系／雙主修）",
        "content": (
            "【測試資料】電機工程學系「輔系與雙主修」申請規定（保留本系，同時修目標系）："
            "1. 申請資格：歷年學業平均成績達 80 分以上，或班排名前 30%。"
            "2. 先修要求：微積分（一）、（二）皆須及格，且普通物理成績達 70 分以上。"
            "3. 應修學分：輔系需修畢電路學、電子學（一）等指定科目共 22 學分；雙主修需修畢本系全部必修 52 學分。"
        ),
    },
    {
        "department": "數學系（輔系／雙主修）",
        "content": (
            "【測試資料】數學系「輔系與雙主修」申請規定（保留本系，同時修目標系）："
            "1. 申請資格：不限原就讀科系，微積分（一）成績達 75 分以上即可申請。"
            "2. 應修學分：輔系需修滿線性代數、高等微積分（一）等指定科目 20 學分；雙主修需修滿 45 學分。"
        ),
    },
    {
        "department": "校學士／跨領域學分學程（自己設計跨領域課程）",
        "content": (
            "【測試資料】「校學士」與「自己設計跨領域課程／微學程」申請規定："
            "1. 適用對象：希望保留原學系學籍，並自主組合兩個以上不同學院課程（例如：管理學院＋資訊電機學院）的大一至大三學生。"
            "2. 申請門檻：無硬性成績平均分數限制，只需累積滿 15 學分以上，並提出「自主跨領域學習計畫書」經指導教授與教務處跨領域委員會審查通過即可。"
            "3. 畢業條件：除完成原學系基礎必修外，需修滿自訂跨領域模組課程至少 24 學分（其中至少 12 學分須為外學院課程），畢業證書將加註跨領域專長或授予校學士學位。"
        ),
    },
]

def main():
    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    register_vector(conn)
    cur = conn.cursor()

    for doc in MOCK_DOCS:
        embed_res = client.models.embed_content(
            model="gemini-embedding-001",
            contents=f"{doc['department']} {doc['content']}",
            config=types.EmbedContentConfig(output_dimensionality=768),
        )
        vector = embed_res.embeddings[0].values

        cur.execute(
            """
            INSERT INTO transfer_docs (department, content, embedding)
            VALUES (%s, %s, %s::vector)
            """,
            (doc["department"], doc["content"], vector),
        )
        print(f"已寫入：{doc['department']}")

    conn.commit()
    cur.close()
    conn.close()
    print("測試資料全部寫入完成！")

if __name__ == "__main__":
    main()
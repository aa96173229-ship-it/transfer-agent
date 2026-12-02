import os
import psycopg2
from pgvector.psycopg2 import register_vector
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
conn = psycopg2.connect(os.getenv("DATABASE_URL"))
register_vector(conn)
cur = conn.cursor()

# 先用幾筆範例資料測試，之後可以改成讀取 txt / PDF / CSV
sample_docs = [
    ("資管系", "資管系轉系申請資格：大一上下學期學業總平均 75 分以上，無不及格科目。"),
    ("資管系", "資管系轉系審查方式：書面審查佔 50%（歷年成績單、自傳、讀書計畫），面試佔 50%。修過程式設計且達 80 分以上者優先。"),
    ("資工系", "資工系轉系申請資格：微積分與計算機概論成績皆需達 80 分以上，並需參加筆試（考 C/C++ 程式設計）。"),
]

def get_embedding(text: str):
    res = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    return res.embeddings[0].values

for dept, content in sample_docs:
    vector = get_embedding(content)
    cur.execute(
        "INSERT INTO transfer_docs (department, content, embedding) VALUES (%s, %s, %s)",
        (dept, content, vector)
    )

conn.commit()
cur.close()
conn.close()
print("資料已成功向量化並寫入 Neon！")
import os
import re
import ssl
import time
import urllib.parse
import urllib.request
import urllib.error
import psycopg2
from pgvector.psycopg2 import register_vector
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def check_url_alive(url: str) -> tuple[bool, str]:
    """
    檢測網址是否保留：
    - 結尾為 .pdf -> 直接移除（學校舊 PDF 易失效且常被 WAF 403 掩蓋）
    - HTTP 200~399 -> 保留
    - HTTP 401 / 403（非 PDF 網頁）-> 保留（學校防火牆阻擋爬蟲，但瀏覽器可開）
    - HTTP 404 / 410 或 DNS 無法解析 -> 移除
    """
    parsed_path = urllib.parse.urlparse(url).path.lower()
    if parsed_path.endswith(".pdf"):
        return False, "依設定移除 .pdf 連結"

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Referer": "https://pdc.adm.ncu.edu.tw/",
    }

    last_reason = "無法連線"
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=10, context=SSL_CTX) as resp:
                if method == "GET":
                    resp.read(256)
                code = resp.getcode()
                if 200 <= code < 400:
                    return True, f"HTTP {code}"
                last_reason = f"HTTP {code}"
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                return True, f"HTTP {e.code}（保留：防火牆阻擋程式請求）"
            last_reason = f"HTTP {e.code}"
            if method == "HEAD" and e.code in (404, 405, 501):
                continue
            return False, last_reason
        except Exception as e:
            return False, f"連線／DNS 錯誤（{e}）"

    return False, last_reason


def remove_dead_url(text: str, dead_url: str) -> str:
    """乾淨移除失效或 .pdf 網址及其前綴標籤，保留完整法規名稱與條號"""
    escaped = re.escape(dead_url)
    text = re.sub(rf"[，；]\s*(?:網址|來源網址|網站)：\s*{escaped}", "", text)
    text = re.sub(rf"網站：\s*{escaped}\s*｜", "", text)
    text = re.sub(rf"｜\s*網站：\s*{escaped}", "", text)
    text = re.sub(escaped, "", text)
    return text


def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    for attempt in range(3):
        try:
            res = client.models.embed_content(
                model="gemini-embedding-001",
                contents=texts,
                config=types.EmbedContentConfig(output_dimensionality=768),
            )
            return [e.values for e in res.embeddings]
        except Exception as e:
            print(f"Embedding 批次失敗（第 {attempt + 1} 次）：{e}", flush=True)
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
    return []


def main():
    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    register_vector(conn)
    cur = conn.cursor()

    cur.execute("SELECT id, content FROM transfer_docs ORDER BY id ASC;")
    rows = cur.fetchall()

    url_pattern = re.compile(r"https?://[^\s）)」，、\"'<>]+")
    all_urls = set()
    for _, content in rows:
        all_urls.update(url_pattern.findall(content))

    print(f"共掃描到 {len(all_urls)} 個不重複網址，開始過濾...\n", flush=True)

    valid_urls: dict[str, str] = {}
    removed_urls: dict[str, str] = {}

    for url in sorted(all_urls):
        alive, reason = check_url_alive(url)
        if alive:
            valid_urls[url] = reason
            print(f"[保留] {url} -> {reason}", flush=True)
        else:
            removed_urls[url] = reason
            print(f"[移除] {url} -> {reason}", flush=True)

    if removed_urls:
        to_update = []
        for row_id, content in rows:
            new_content = content
            for bad_url in removed_urls:
                if bad_url in new_content:
                    new_content = remove_dead_url(new_content, bad_url)
            if new_content != content:
                to_update.append((row_id, new_content))

        print(f"\n正在從 {len(to_update)} 筆資料庫條文中清除網址並更新向量...", flush=True)
        batch_size = 15
        for i in range(0, len(to_update), batch_size):
            batch = to_update[i : i + batch_size]
            vectors = get_embeddings_batch([item[1] for item in batch])
            for (row_id, new_content), vec in zip(batch, vectors):
                cur.execute(
                    "UPDATE transfer_docs SET content = %s, embedding = %s WHERE id = %s;",
                    (new_content, vec, row_id),
                )
            time.sleep(0.5)

        conn.commit()
        print(f"資料庫更新完成，共移除 {len(removed_urls)} 個網址。\n", flush=True)
    else:
        print("\n沒有發現 .pdf 或失效網址，資料庫無需變動。\n", flush=True)

    cur.close()
    conn.close()

    print("=" * 60, flush=True)
    print(f"目前資料庫內所有可用連結（共 {len(valid_urls)} 個）：", flush=True)
    print("=" * 60, flush=True)
    if not valid_urls:
        print("（目前資料庫內沒有任何網址）", flush=True)
    else:
        for idx, (url, reason) in enumerate(valid_urls.items(), start=1):
            print(f"{idx}. {url}  [{reason}]", flush=True)


if __name__ == "__main__":
    main()
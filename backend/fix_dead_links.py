import os
import re
import socket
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

# 放寬 TLS 限制，相容校內較舊的 HTTPS 伺服器
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE
try:
    SSL_CTX.set_ciphers("DEFAULT:@SECLEVEL=1")
    SSL_CTX.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
except Exception:
    pass


def normalize_and_encode_url(url: str) -> str:
    """還原 HTTP 標頭的 UTF-8 中文字元並進行標準 URL 編碼，避免轉址時觸發 ASCII 編碼錯誤"""
    try:
        url = url.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass

    parts = urllib.parse.urlsplit(url)
    netloc = parts.netloc.encode("idna").decode("ascii") if parts.netloc else ""
    raw_path = urllib.parse.unquote(parts.path)
    raw_query = urllib.parse.unquote(parts.query)

    encoded_path = urllib.parse.quote(raw_path, safe="/:@!$&'()*+,;=-._~")
    encoded_query = urllib.parse.quote(raw_query, safe="=&?:@!$'()*+,;-._~")
    return urllib.parse.urlunsplit(
        (parts.scheme, netloc, encoded_path, encoded_query, "")
    )


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """攔截轉址標頭並對含有中文的 Location 進行編碼"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        joined = urllib.parse.urljoin(req.full_url, newurl)
        safe_newurl = normalize_and_encode_url(joined)
        return super().redirect_request(req, fp, code, msg, headers, safe_newurl)


OPENER = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=SSL_CTX),
    SafeRedirectHandler(),
)


def check_url_alive(url: str) -> tuple[bool, str]:
    """
    只擋 HTTP 404 與 DNS 無法解析的網址；
    其餘狀態碼（200、401、403 等）或伺服器連線／TLS 異常皆保留。
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
        "Connection": "close",
    }

    safe_url = normalize_and_encode_url(url)

    try:
        req = urllib.request.Request(safe_url, headers=headers, method="GET")
        with OPENER.open(req, timeout=15) as resp:
            resp.read(256)
            code = resp.getcode()
            if code == 404:
                return False, "HTTP 404"
            return True, f"HTTP {code}"
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False, "HTTP 404"
        return True, f"HTTP {e.code}（非 404，保留）"
    except urllib.error.URLError as e:
        if isinstance(e.reason, socket.gaierror):
            return False, f"DNS 無法解析（{e.reason}）"
        return True, f"連線異常（{e.reason}），非 404 予以保留"
    except Exception as e:
        return True, f"連線異常（{e}），非 404 予以保留"


def remove_dead_url(text: str, dead_url: str) -> str:
    """乾淨移除失效網址及其前綴標籤，保留完整法規名稱與條號"""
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

    print(f"共掃描到 {len(all_urls)} 個不重複網址，開始檢測...\n", flush=True)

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

    updated_rows_count = 0
    if removed_urls:
        to_update = []
        for row_id, content in rows:
            new_content = content
            for bad_url in removed_urls:
                if bad_url in new_content:
                    new_content = remove_dead_url(new_content, bad_url)
            if new_content != content:
                to_update.append((row_id, new_content))

        updated_rows_count = len(to_update)
        print(f"\n正在從 {updated_rows_count} 筆資料庫條文中清除失效網址並更新向量...", flush=True)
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
        print("資料庫更新完成。\n", flush=True)
    else:
        print("\n沒有發現 HTTP 404 或無效網域，資料庫無需變動。\n", flush=True)

    cur.close()
    conn.close()

    print("=" * 70, flush=True)
    print(
        f"網址檢測統整報告（總計 {len(all_urls)} 個｜可用保留 {len(valid_urls)} 個｜已刪除 {len(removed_urls)} 個）",
        flush=True,
    )
    print("=" * 70, flush=True)

    print(f"\n【一、可用／保留網址（共 {len(valid_urls)} 個）】", flush=True)
    if not valid_urls:
        print("（無）", flush=True)
    else:
        for idx, (url, reason) in enumerate(valid_urls.items(), start=1):
            print(f"{idx:2d}. {url}\n    狀態：{reason}", flush=True)

    print(f"\n【二、被刪除網址（共 {len(removed_urls)} 個，影響 {updated_rows_count} 筆資料）】", flush=True)
    if not removed_urls:
        print("（無）", flush=True)
    else:
        for idx, (url, reason) in enumerate(removed_urls.items(), start=1):
            print(f"{idx:2d}. {url}\n    原因：{reason}", flush=True)

    print("\n" + "=" * 70, flush=True)


if __name__ == "__main__":
    main()
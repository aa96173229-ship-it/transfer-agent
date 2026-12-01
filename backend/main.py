import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

# 先允許本地開發與所有來源，之後部署完 Vercel 再改成正式網址
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str

@app.get("/")
def read_root():
    return {"status": "ok", "message": "轉系 AI Agent 後端運作中"}

@app.post("/api/chat")
def chat(req: ChatRequest):
    # 下一步會把這裡接上真正的 LLM 與資料庫
    return {"reply": f"已收到你的問題：{req.message}"}
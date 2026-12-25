"""接口层：相当于 Java Spring 里的 Controller。

FastAPI 的 @app.post("/chat") 就对应 Spring 的 @PostMapping("/chat")。
"""
import uuid

from fastapi import FastAPI
from pydantic import BaseModel

from app import config, llm
from app.extractor import extract_memories
from app.memory_store import MemoryStore, seed_if_empty

app = FastAPI(title="分层记忆与提示词安全防护系统")

_store: MemoryStore | None = None


def get_store() -> MemoryStore:
    """懒加载记忆存储，第一次用时才建库并写种子数据。"""
    global _store
    if _store is None:
        _store = MemoryStore(config.DATA_DIR)
        seed_if_empty(_store)
    return _store


class ChatRequest(BaseModel):
    message: str


@app.get("/health")
def health():
    return {"status": "ok", "llm_mode": config.LLM_MODE}


@app.post("/chat")
def chat(req: ChatRequest):
    # 第一步先直连大模型；下一步会在这里加入：注入检测 → 记忆检索 → 提示词组装
    reply = llm.chat([{"role": "user", "content": req.message}])
    store = get_store()
    store.add_episode(req.message, reply)
    extracted = extract_memories(req.message, reply)
    for memory in extracted:
        store.add_memory(str(uuid.uuid4()), memory["text"], memory["importance"], "extracted")
    return {"reply": reply, "extracted_memories": [memory["text"] for memory in extracted]}


@app.get("/memories")
def list_memories(status: str | None = None):
    return get_store().list_memories(status)


@app.get("/memories/search")
def search_memories(q: str, k: int = 3):
    return {"results": get_store().search_memories(q, k)}

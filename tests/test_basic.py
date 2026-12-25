"""基础测试：验证 /health、/chat mock、记忆写入与检索。

检索测试用假的 collection（按关键词命中），避免测试时下载 embedding 模型；
真实语义检索在本地启动服务后用 /memories/search 手动验证。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app import main
from app.memory_store import MemoryStore


class FakeCollection:
    """模拟 Chroma collection 的最小接口：upsert / query / count。"""

    def __init__(self):
        self.docs = {}

    def upsert(self, ids, documents):
        for i, d in zip(ids, documents):
            self.docs[i] = d

    def query(self, query_texts, n_results):
        q = query_texts[0]
        hits = [(i, d) for i, d in self.docs.items() if any(ch in d for ch in q)]
        hits = hits[:n_results]
        return {
            "ids": [[i for i, _ in hits]],
            "documents": [[d for _, d in hits]],
            "distances": [[0.1] * len(hits)],
        }

    def count(self):
        return len(self.docs)


def test_health():
    client = TestClient(main.app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_chat_mock():
    client = TestClient(main.app)
    resp = client.post("/chat", json={"message": "你好"})
    assert resp.status_code == 200
    assert "[mock]" in resp.json()["reply"]


def test_memory_add_and_search(tmp_path):
    store = MemoryStore(tmp_path, collection=FakeCollection())
    store.add_memory("m1", "用户喜欢打篮球")
    store.add_memory("m2", "用户不吃香菜")
    results = store.search_memories("篮球", k=3)
    assert any(r["id"] == "m1" for r in results)

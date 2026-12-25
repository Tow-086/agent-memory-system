"""记忆自动抽取与 /chat 写入测试。"""
import sqlite3

from fastapi.testclient import TestClient

from app import config, main
from app.extractor import extract_memories
from app.memory_store import MemoryStore


class FakeCollection:
    def __init__(self):
        self.docs = {}

    def upsert(self, ids, documents):
        self.docs.update(zip(ids, documents))

    def query(self, query_texts, n_results):
        return {"ids": [[]], "documents": [[]], "distances": [[]]}

    def count(self):
        return len(self.docs)


def test_mock_extracts_two_facts(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "mock")
    result = extract_memories("我叫小明，我喜欢打篮球", "好的")
    assert [item["text"] for item in result] == ["用户的名字叫小明", "用户喜欢打篮球"]


def test_mock_greeting_extracts_nothing(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "mock")
    assert extract_memories("你好", "你好！") == []


def test_api_extracts_markdown_json_array(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "api")
    monkeypatch.setattr(
        "app.extractor.llm.chat",
        lambda messages: '模型回复：```json\n[{"text":"用户喜欢游泳","importance": 7.8}]\n```',
    )
    assert extract_memories("我喜欢游泳", "好的") == [
        {"text": "用户喜欢游泳", "importance": 7}
    ]


def test_chat_records_episode_and_memory(tmp_path, monkeypatch):
    store = MemoryStore(tmp_path, collection=FakeCollection())
    monkeypatch.setattr(main, "_store", store)
    monkeypatch.setattr(config, "LLM_MODE", "mock")
    client = TestClient(main.app)

    response = client.post("/chat", json={"message": "我叫小红"})
    assert response.status_code == 200
    assert response.json()["extracted_memories"] == ["用户的名字叫小红"]

    with sqlite3.connect(store.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0] == 1
    memories = client.get("/memories").json()
    assert any(item["text"] == "用户的名字叫小红" for item in memories)

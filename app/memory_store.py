"""记忆存储层：相当于 Java 里的 Repository / Mapper 层。

两份存储各管一件事：
- Chroma（向量库）：存记忆文本的向量，负责「按意思找」——搜「爱好」能找到「喜欢打篮球」，
  这是普通数据库 LIKE 查询做不到的，也是这个课题的核心。
- SQLite：存记忆的元数据（id、原文、创建时间、状态），负责列表、更新、冲突标记这些结构化操作。

三层记忆和这里的对应关系：
- 工作记忆 = 当前对话上下文（在 main.py 里组装，不落盘）
- 情景记忆 = 对话与事件日志（后续存 SQLite 的 episodes 表）
- 语义记忆 = 这里存的长期事实（Chroma + SQLite memories 表）
"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class MemoryStore:
    def __init__(self, data_dir: Path, collection=None):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = data_dir / "app.db"
        self._init_db()
        if collection is not None:
            # 测试时注入假的 collection，避免下载 embedding 模型
            self.collection = collection
        else:
            import chromadb

            client = chromadb.PersistentClient(path=str(data_dir / "chroma"))
            # 默认 embedding 函数：第一次运行会自动下载一个小模型（约 80MB）
            self.collection = client.get_or_create_collection("memories")

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                )"""
            )
            columns = {row[1] for row in conn.execute("PRAGMA table_info(memories)")}
            if "importance" not in columns:
                conn.execute("ALTER TABLE memories ADD COLUMN importance INTEGER DEFAULT 5")
            if "source" not in columns:
                conn.execute("ALTER TABLE memories ADD COLUMN source TEXT DEFAULT 'seed'")
            conn.execute(
                """CREATE TABLE IF NOT EXISTS episodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_message TEXT NOT NULL,
                    assistant_reply TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )

    def add_memory(self, memory_id: str, text: str, importance: int = 5, source: str = "seed") -> None:
        """写入一条长期记忆：向量进 Chroma，元数据进 SQLite。"""
        self.collection.upsert(ids=[memory_id], documents=[text])
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO memories (id, text, created_at, status, importance, source) VALUES (?, ?, ?, 'active', ?, ?)",
                (memory_id, text, datetime.now(timezone.utc).isoformat(), importance, source),
            )

    def add_episode(self, user_message: str, assistant_reply: str) -> None:
        """记录一轮完整对话，作为情景记忆。"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO episodes (user_message, assistant_reply, created_at) VALUES (?, ?, ?)",
                (user_message, assistant_reply, datetime.now(timezone.utc).isoformat()),
            )

    def list_memories(self, status: str | None = None) -> list[dict]:
        """按创建时间倒序返回长期记忆列表。"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if status is None:
                rows = conn.execute("SELECT id, text, importance, status, source, created_at FROM memories ORDER BY created_at DESC").fetchall()
            else:
                rows = conn.execute("SELECT id, text, importance, status, source, created_at FROM memories WHERE status = ? ORDER BY created_at DESC", (status,)).fetchall()
            return [dict(row) for row in rows]

    def search_memories(self, query: str, k: int = 3) -> list[dict]:
        """按语义相似度检索记忆，返回最相关的 k 条（distance 越小越相关）。"""
        result = self.collection.query(query_texts=[query], n_results=k)
        items = []
        for mid, text, distance in zip(
            result["ids"][0], result["documents"][0], result["distances"][0]
        ):
            items.append({"id": mid, "text": text, "distance": distance})
        return items

    def count(self) -> int:
        return self.collection.count()


SEED_MEMORIES = [
    ("seed-name", "用户的名字叫小明"),
    ("seed-major", "用户是计算机科学与技术专业的本科生"),
    ("seed-hobby", "用户喜欢打篮球，周末常去球场"),
    ("seed-project", "用户正在做毕业设计，题目和大模型智能体有关"),
    ("seed-taboo", "用户不吃香菜，点餐时要避开"),
]


def seed_if_empty(store: MemoryStore) -> None:
    """库为空时写入 5 条测试记忆，保证检索接口一启动就能验证。"""
    if store.count() == 0:
        for memory_id, text in SEED_MEMORIES:
            store.add_memory(memory_id, text)

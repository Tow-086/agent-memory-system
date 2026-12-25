"""从对话中抽取适合长期保存的用户事实。"""
import json
import logging
import re

from app import config, llm

logger = logging.getLogger(__name__)


def _mock_extract(user_message: str) -> list[dict]:
    """用简单规则抽取常见的用户事实，便于离线运行和测试。"""
    patterns = [
        (r"我叫([^，。！？,.!\\s]+)", "用户的名字叫{}"),
        (r"我是([^，。！？,.!\\s]+)专业", "用户是{}专业"),
        (r"我喜欢([^，。！？,.!]+)", "用户喜欢{}"),
        (r"我不吃([^，。！？,.!]+)", "用户不吃{}"),
        (r"我住在([^，。！？,.!]+)", "用户住在{}"),
    ]
    memories = []
    for pattern, template in patterns:
        for match in re.finditer(pattern, user_message):
            value = match.group(1).strip()
            if value:
                memories.append({"text": template.format(value), "importance": 5})
    return memories


def extract_memories(user_message: str, assistant_reply: str) -> list[dict]:
    """抽取用户事实，失败时返回空列表。"""
    if config.LLM_MODE == "mock":
        return _mock_extract(user_message)

    prompt = (
        "从下面对话中提炼用户值得长期记住的事实。只输出 JSON 数组，"
        '每项格式为 {"text":"一句话事实","importance":1到10的整数}。'
        "没有事实就输出 []，不要输出任何其他文字。\n"
        f"用户：{user_message}\n助手：{assistant_reply}"
    )
    raw_result = llm.chat([{"role": "user", "content": prompt}])
    try:
        match = re.search(r"\[[\s\S]*\]", raw_result)
        if match is None:
            raise ValueError("未找到 JSON 数组")
        result = json.loads(match.group(0))
        if not isinstance(result, list):
            return []
        memories = []
        for item in result:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                continue
            importance = item.get("importance", 5)
            if isinstance(importance, bool) or not isinstance(importance, (int, float)):
                continue
            importance = int(importance)
            memories.append({"text": item["text"], "importance": max(1, min(10, importance))})
        return memories
    except (ValueError, TypeError, KeyError):
        logger.warning("模型记忆抽取结果解析失败，原始返回前 200 字：%s", raw_result[:200])
        return []

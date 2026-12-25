"""大模型调用层：相当于 Java 里封装第三方 HTTP 接口的 Client 类。

对外只暴露一个 chat(messages) 函数，业务代码不用关心底层是 mock 还是真实 API。
messages 格式和 OpenAI 接口一致：[{"role": "system"/"user"/"assistant", "content": "..."}]
"""
import httpx

from app import config


def chat(messages: list[dict]) -> str:
    """把组装好的消息列表发给大模型，返回回复文本。"""
    if config.LLM_MODE == "mock":
        # mock 模式：把用户最后一句话原样带回，验证链路通不通，不花钱
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
        )
        return f"[mock] 收到：{last_user}"

    # api 模式：调用 OpenAI 兼容接口（DeepSeek / Qwen 等都支持这个格式）
    if not (config.LLM_BASE_URL and config.LLM_API_KEY and config.LLM_MODEL):
        raise RuntimeError("LLM_MODE=api 时必须在 .env 里填 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL")

    resp = httpx.post(
        f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
        json={"model": config.LLM_MODEL, "messages": messages},
        timeout=30,
    )
    resp.raise_for_status()  # HTTP 错误直接抛出来，不要吞掉，方便排查
    return resp.json()["choices"][0]["message"]["content"]

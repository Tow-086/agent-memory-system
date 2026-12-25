"""配置读取：相当于 Java 项目里的 application.yml + @Value。

所有配置只从环境变量 / .env 读，密钥永远不写进代码。
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# LLM_MODE=mock 时不调用真实大模型，先把系统链路跑通；=api 时走真实接口
LLM_MODE = os.getenv("LLM_MODE", "mock")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")

# 数据目录：SQLite 文件和 Chroma 向量库都放这里，运行时生成，不提交 Git
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))

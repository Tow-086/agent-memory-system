# 面向大模型智能体的分层记忆管理与提示词安全防护系统

本科毕业设计。第一步骨架：FastAPI 服务 + 大模型调用（mock/API 双模式）+ Chroma 语义记忆检索 + SQLite 元数据。

## 目录结构

```
app/
  main.py          接口层（相当于 Spring Controller）
  llm.py           大模型调用层（相当于封装第三方接口的 Client）
  memory_store.py  记忆存储层（相当于 Repository：Chroma 向量 + SQLite 元数据）
  config.py        配置读取（相当于 application.yml）
tests/             pytest 测试
data/              运行时生成（SQLite + Chroma 数据），不提交 Git
```

## 运行（Windows PowerShell）

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

首次访问记忆检索时，Chroma 会自动下载一个 embedding 小模型（约 80MB），需要联网，稍等一会儿。

## 验证

- 浏览器打开 http://127.0.0.1:8000/health ，应返回 `{"status":"ok","llm_mode":"mock"}`
- 浏览器打开 http://127.0.0.1:8000/memories/search?q=爱好 ，应搜到「用户喜欢打篮球」那条种子记忆
- 交互式接口文档：http://127.0.0.1:8000/docs ，在里面试 POST /chat
- 跑测试：`pytest`

## 切到真实大模型 API

改 .env 四行，不用改代码（以 DeepSeek 为例）：

```
LLM_MODE=api
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=你的key
LLM_MODEL=deepseek-chat
```

重启服务后 /health 里的 llm_mode 会变成 api。

## 后续模块（按顺序做）

1. 记忆写入：对话中自动抽取关键信息写入长期记忆
2. 记忆检索与提示词编排：召回记忆按权限顺序组装进提示词，返回本轮召回了哪几条
3. 预设切换与冲突处理
4. 安全防护：注入检测 + 输出审查 + 拦截日志
5. 单页前端：聊天框 + 记忆面板 + 拦截提示
6. 评测：召回测试集与注入测试集各 20-30 条

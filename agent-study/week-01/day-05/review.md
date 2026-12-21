# Day 5 作业验收报告

- 日期：待生成（作业 push 到 `main` 之后的次日 09:30）
- 状态：待提交作业
- 作业目录：[homework/](homework/)
- 学习资料：[README.md](README.md)

## 说明

当前还没有可验收的作业。请把 `solution.py` 和 `notes.md` 放到 [homework/](homework/) 并 push 到 `main`。提交说明见 [homework/README.md](homework/README.md)。

不要把作业写进本文件。本文件留给验收报告。

次日 09:30 的定时任务会读取当时 `main` 分支上的 `homework/`，覆盖本模板，并写入一份验收分析。分析固定看四个方面：

1. **代码正确性**：`solution.py` 是否实现了命令行「最小 ReAct 代码审查循环」；是否内置或接收待审查代码文本；是否提供至少 2 个只读工具（例如 `read_lines` 和 `search_keyword`）；是否用 Pydantic 校验每一步的 Thought / Action / Final Answer；无 `LLM_API_KEY` 时是否自动走本地 `--dry-run`，完整跑通至少 2 轮工具调用并打印每步 Thought、Action、Observation 和 Final Answer；有 `LLM_API_KEY` 时是否调用 OpenAI 兼容接口。
2. **工程规范**：API Key 是否只来自环境变量；作业文件和运行输出里是否出现密钥或 `base_url`；`.venv/` 和 `.env` 是否被排除在提交之外；解析模型输出时是否使用 JSON 解析和 Pydantic，而没有使用 `eval`；工具是否只读取传入的内存代码文本，没有执行任意代码。
3. **边界处理**：是否实现 `max_steps` 防止死循环；未知工具名是否拒绝并反馈合法工具列表；参数缺失或类型错误是否拦截并反馈；Observation 是否截断；没有 `LLM_API_KEY` 时是否自动走本地 `--dry-run`，并且不报错、不硬编码密钥；调用失败时是否不打印密钥。
4. **思考题回答**：`notes.md` 是否用自己的话回答了三道理解检查题，是否写到了「是什么」和「为什么」。

下面各节在任务运行前保持空白。

## 代码正确性

（待写入）

## 工程规范

（待写入）

## 边界处理

（待写入）

## 思考题回答

（待写入）

## 总评

（待写入）

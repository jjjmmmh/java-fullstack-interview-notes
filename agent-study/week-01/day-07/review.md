# Day 7 作业验收报告

- 日期：待生成（作业 push 到 `main` 之后的次日 09:30）
- 状态：待提交作业
- 作业目录：[homework/](homework/)
- 学习资料：[README.md](README.md)

## 说明

当前还没有可验收的作业。请把 `solution.py` 和 `notes.md` 放到 [homework/](homework/) 并 push 到 `main`。提交说明见 [homework/README.md](homework/README.md)。

不要把作业写进本文件。本文件留给验收报告。

次日 09:30 的定时任务会读取当时 `main` 分支上的 `homework/`，覆盖本模板，并写入一份验收分析。分析固定看四个方面：

1. **代码正确性**：`solution.py` 是否实现了命令行「代码审查小工具 v1」；是否能解析 Unified Diff；是否支持 `--diff-file` 与 `--max-diff-tokens`；是否过滤 lockfile、二进制文件、压缩文件和构建产物目录，并把跳过原因写入 `skipped_files`；是否按文件 / Hunk 分块，并在单 Hunk 超预算时显式截断且标记 `truncated=True`；是否用安全模板组装 Prompt；是否用 Pydantic 汇总 `CodeReviewReport`（含文件级状态 `ok` / `fallback` / `skipped`、`truncated` 标记和汇总统计）；无 `LLM_API_KEY` 时是否自动走本地 `--dry-run`，并覆盖过滤汇总、截断标记、局部 fallback 三个场景；有 `LLM_API_KEY` 时是否调用 OpenAI 兼容接口。
2. **工程规范**：API Key 是否只来自环境变量；作业文件和运行输出里是否出现密钥或 `base_url`；`.venv/` 和 `.env` 是否被排除在提交之外；解析模型输出时是否使用 JSON 解析和 Pydantic，而没有使用 `eval`；组装含 Diff 的 Prompt 时是否避开了会把花括号当成占位符的 `str.format()`。
3. **边界处理**：diff 文件缺失或为空、预算参数越界时有没有能读懂的说明；审查行号是否按新文件（`+` 侧）计算；过滤和截断是否显式上报；单文件失败是否隔离为该文件的 fallback，并且没有把失败写成「无问题通过」；没有 `LLM_API_KEY` 时是否自动走本地 `--dry-run`，并且不报错、不硬编码密钥；调用失败时是否不打印密钥。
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

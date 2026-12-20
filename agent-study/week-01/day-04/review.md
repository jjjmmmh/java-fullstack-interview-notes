# Day 4 作业验收报告

- 日期：待生成（作业 push 到 `main` 之后的次日 09:30）
- 状态：待提交作业
- 作业目录：[homework/](homework/)
- 学习资料：[README.md](README.md)

## 说明

当前还没有可验收的作业。请把 `solution.py` 和 `notes.md` 放到 [homework/](homework/) 并 push 到 `main`。提交说明见 [homework/README.md](homework/README.md)。

不要把作业写进本文件。本文件留给验收报告。

次日 09:30 的定时任务会读取当时 `main` 分支上的 `homework/`，覆盖本模板，并写入一份验收分析。分析固定看四个方面：

1. **代码正确性**：`solution.py` 是否用 Pydantic 定义了代码审查 Schema（含 `summary`、`has_issues`、`issues` 及二者一致性校验）；是否支持 `--show-schema` 输出 JSON Schema；是否支持 `--raw` 或 `--validate-file` 对模型原始输出做清洗与校验并给出清晰结果；有 `LLM_API_KEY` 时是否调用 OpenAI 兼容接口，并对真实响应跑同一套校验与有限次重试。
2. **工程规范**：API Key 是否只来自环境变量；作业文件和运行输出里是否出现密钥或 `base_url`；`.venv/` 和 `.env` 是否被排除在提交之外；解析模型输出时是否使用 JSON 解析和 Pydantic，而没有使用 `eval`。
3. **边界处理**：原始输出为空、不是 JSON、缺字段、类型错、枚举越界、行号小于 1 或业务不变量冲突时，会不会把坏输出当成审查成功；`--validate-file` 不存在时有没有能读懂的说明；没有 `LLM_API_KEY` 时是否自动走本地 `--dry-run`，演示校验与重试闭环或失败兜底，并且不报错、不硬编码密钥；调用失败时是否不打印密钥；重试是否有上限。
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

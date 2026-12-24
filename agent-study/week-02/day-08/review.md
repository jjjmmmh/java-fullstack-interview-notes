# Day 8 作业验收报告

- 日期：待生成（作业 push 到 `main` 之后的次日 09:30）
- 状态：待提交作业
- 作业目录：[homework/](homework/)
- 学习资料：[README.md](README.md)

## 说明

当前还没有可验收的作业。请把 `solution.py` 和 `notes.md` 放到 [homework/](homework/) 并 push 到 `main`。提交说明见 [homework/README.md](homework/README.md)。

不要把作业写进本文件。本文件留给验收报告。

次日 09:30 的定时任务会读取当时 `main` 分支上的 `homework/`，覆盖本模板，并写入一份验收分析。分析固定看四个方面：

1. **代码正确性**：`solution.py` 是否实现了本地可运行的多块审查结果汇总；是否使用 `dict[str, set[int]]` Diff 索引；是否用 Pydantic 校验 finding；是否区分 `verified` / `unverified_line` / `dropped_hallucination`；是否用确定性规则按 `(file_path, line, category)` 去重，并在碰撞时保留更严重或信息更完整的条目；部分块失败时是否把整体状态标为 `partial`，保留成功块结果，并在 `failed_chunks` 中记录 `chunk_id`、文件列表和失败原因；内置样例是否覆盖合法条目、重复条目、幻觉文件名、偏移行号和失败块。
2. **工程规范**：是否带类型标注；解析和校验是否使用 Pydantic，而没有使用 `eval`；`.venv/` 和 `.env` 是否被排除在提交之外；作业文件里是否出现密钥。
3. **边界处理**：索引表为空、finding 缺字段、失败块没有写原因时有没有能读懂的说明；幻觉文件是否被拦截且没有进入正式问题列表；行号未命中的条目是否降级保留；有失败块时 `review_completed` 是否为 `false`，`has_issues` 是否没有被写成 `false` 来宣称「无问题」；去重和丢弃是否留下记录。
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

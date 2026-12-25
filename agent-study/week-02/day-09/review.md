# Day 9 作业验收报告

- 日期：待生成（作业 push 到 `main` 之后的次日 09:30）
- 状态：待提交作业
- 作业目录：[homework/](homework/)
- 学习资料：[README.md](README.md)

## 说明

当前还没有可验收的作业。请把 `solution.py` 和 `notes.md` 放到 [homework/](homework/) 并 push 到 `main`。提交说明见 [homework/README.md](homework/README.md)。

不要把作业写进本文件。本文件留给验收报告。

次日 09:30 的定时任务会读取当时 `main` 分支上的 `homework/`，覆盖本模板，并写入一份验收分析。分析固定看四个方面：

1. **代码正确性**：`solution.py` 是否写明固定的 category 与 severity 名单；是否包含「有问题」和「没有问题」两类 Few-shot；是否能从围栏或说明文字中取出 JSON；是否把已知别名归一成固定类别；是否用 Pydantic 校验 finding；未知类别是否丢弃并留记录；JSON 解析失败是否没有被当成「没有问题」。
2. **工程规范**：是否带类型标注；是否使用 `json.loads` 和 Pydantic，而没有使用 `eval`；`.venv/` 和 `.env` 是否被排除在提交之外；作业文件里是否出现密钥。
3. **边界处理**：缺少 `findings`、`findings` 不是数组、finding 缺字段、行号小于 1 时有没有能读懂的说明；丢弃的条目是否留下记录；空数组和解析失败是否被区分开。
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

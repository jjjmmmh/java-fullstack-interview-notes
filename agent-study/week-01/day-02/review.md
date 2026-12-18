# Day 2 作业验收报告

- 日期：待生成（作业 push 到 `main` 之后的次日 09:30）
- 状态：待提交作业
- 作业目录：[homework/](homework/)
- 学习资料：[README.md](README.md)

## 说明

当前还没有可验收的作业。请把 `solution.py` 和 `notes.md` 放到 [homework/](homework/) 并 push 到 `main`。提交说明见 [homework/README.md](homework/README.md)。

不要把作业写进本文件。本文件留给验收报告。

次日 09:30 的定时任务会读取当时 `main` 分支上的 `homework/`，覆盖本模板，并写入一份验收分析。分析固定看四个方面：

1. **代码正确性**：`solution.py` 是否能设置 `system` 提示词；是否用同一个 `messages` 列表按顺序记下多轮 `user` 与 `assistant`；`trim_messages` 是否始终保留第一条 `system`，并成对丢掉最早的 `user` / `assistant`；是否用流式输出逐块打印，结束后把完整文本追加回去；`temperature` 默认是否为 `0.2`、`max_tokens` 默认是否为 `512`，并且能被环境变量或命令行改掉。
2. **工程规范**：API Key 是否只来自环境变量；作业文件和运行输出里是否出现密钥或 `base_url`；`.venv/` 和 `.env` 是否被排除在提交之外。
3. **边界处理**：空白输入会不会被推进历史；退出条件是否明确；`choices` 为空或 `delta.content` 为 `None` 时脚本会不会崩；`finish_reason` 为 `length` 时有没有截断提示，截断文本有没有追加；没有 `LLM_API_KEY` 时是否逐段打印本地占位，并写明没有调用真实接口；调用失败或流中途断开时，是否不追加空的或半截的 `assistant`，并且不打印密钥。发生裁剪时，终端是否有一句短提示。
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

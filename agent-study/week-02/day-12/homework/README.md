# Day 12 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的命令行脚本。为每个送审块组装 `messages`，支持 dry-run，并能演示调用成功、超时或坏回复时的失败记账。失败块不能被当成没有问题 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 12 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行：

```bash
git status
git add agent-study/week-02/day-12/homework/solution.py agent-study/week-02/day-12/homework/notes.md
git commit -m "Add day 12 agent study homework"
git push origin main
git status
```

`git status` 用来核对两件事：

- 暂存列表里有 `solution.py` 和 `notes.md`。
- 暂存列表里没有 `.env`、`.venv/`，也没有密钥文件。

提交说明可以换成你自己的话。

## 不要提交的东西

- 不要提交 `.env`。
- 不要把 API Key 写进 `solution.py`、`notes.md` 或提交说明。
- 不要提交 `.venv/`。虚拟环境可以在本机随时重建。
- 今天不要求必须调用真实模型接口。没有密钥时，用 dry-run 和本地模拟或本机临时 HTTP 服务完成演示即可。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。

## 没有密钥时怎么交

`solution.py` 不依赖真实的 `LLM_API_KEY`。至少做到：

1. dry-run 打印每个送审块的 `messages`，并写明没有调用模型、没有生成审查报告。
2. 一种离线调用演示能得到审查报告。成功时，OrderController 这类问题可以留在报告里，跳过的文件仍要列出。
3. 某一块超时，或回复不是 JSON 时，这一块记为失败。状态是 `partial`，退出码为 1，结论不能写「没有问题」。
4. 文件不存在、文件为空、内容不是 Unified Diff 时，退出码为 2。

如果实现了 live 模式，没有密钥时应退回 dry-run 或明确停止，不要把模拟结果写成真实模型的审查。

解析使用 `json.loads`，校验使用 Pydantic。不要用 `eval`。带类型标注。

## notes.md 模板

把下面这一段复制成 `agent-study/week-02/day-12/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 12 学习笔记

## 1. dry-run 和真正完成审查有什么区别？为什么 dry-run 不能生成「本次没有报告问题」？

（在这里写你自己的话。）

## 2. 为什么每个送审块要单独组装一份 messages？Diff 正文为什么放在 user，而不是放进 system？

（在这里写你自己的话。）

## 3. 某一块请求超时，或者回复不是 JSON 时，为什么不能把这一块记成没有发现问题？哪些失败适合有限次数的重试？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

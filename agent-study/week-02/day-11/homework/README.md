# Day 11 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的命令行脚本。从 Diff 文件或内置场景出发，过滤并记账跳过的文件，用模拟回复走完归一、落地、去重，并从同一份结果生成 Markdown 和 JSON 报告。输入错误、审查不完整和审查完整要能用退出码区分 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 11 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行：

```bash
git status
git add agent-study/week-02/day-11/homework/solution.py agent-study/week-02/day-11/homework/notes.md
git commit -m "Add day 11 agent study homework"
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
- 今天的作业以本地模拟回复为主，不要求调用真实模型接口。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。

## 没有密钥时怎么交

今天的作业不依赖 `LLM_API_KEY`。`solution.py` 使用内置的模拟回复，在本地完成读取 Diff、过滤、归一、落地、去重和报告生成。运行时写明这是本地模拟，没有调用真实模型接口。

内置场景至少覆盖：

1. 审查完整，并且留下了问题。退出码为 0。
2. 审查完整，并且没有报告问题。结论可以写「本次没有报告问题」，跳过的文件仍要列出。
3. 有块失败。状态是 `partial`，退出码为 1，结论不能写「没有问题」。
4. Diff 里的文件全部被跳过。状态是 `no_reviewable_files`，整体风险是 `unknown`，退出码为 1。

另外要能演示三种输入错误，退出码为 2：文件不存在、文件为空、内容不是 Unified Diff。

解析使用 `json.loads`，校验使用 Pydantic。不要用 `eval`。Markdown 和 JSON 由同一份结果生成。带类型标注。

## notes.md 模板

把下面这一段复制成 `agent-study/week-02/day-11/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 11 学习笔记

## 1. 为什么跳过的文件必须写进最终报告？如果 Diff 里的文件全部被跳过，为什么不能写「本次没有报告问题」？

（在这里写你自己的话。）

## 2. Markdown 报告和 JSON 报告为什么要从同一份结构化结果生成？

（在这里写你自己的话。）

## 3. 退出码 0 能不能理解成「没有发现问题」？输入错误和审查不完整为什么要使用不同的退出码？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

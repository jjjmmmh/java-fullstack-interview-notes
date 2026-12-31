# Day 15 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的命令行脚本。解析 Markdown，并处理 PDF 文字抽取或写明解析限制；清洗空白；按标题和预算切块；每个切块保留来源 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 15 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行：

```bash
git status
git add agent-study/week-03/day-15/homework/solution.py agent-study/week-03/day-15/homework/notes.md
git commit -m "Add day 15 agent study homework"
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
- 今天不要求调用真实模型接口，也不要求接入向量库。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。

## 没有密钥时怎么交

`solution.py` 不依赖 `LLM_API_KEY`。至少做到：

1. Markdown 能按标题切块，代码块里的 `#` 不当成标题。
2. 每个切块保留来源文件名，以及标题路径或页码。
3. 抽不出文字、文件不存在、文件为空时留下原因，不能当成知识库本来没有内容。
4. 重叠不小于块大小时明确拒绝。
5. 有自检，或在笔记中写出你实际跑过的场景对照。

不要用 `eval`。带类型标注。

## notes.md 模板

把下面这一段复制成 `agent-study/week-03/day-15/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 15 学习笔记

## 1. RAG 是什么？为什么不把整份知识库每次都放进一次提问？

（在这里写你自己的话。）

## 2. 切块时为什么要保留文件名、标题路径或页码？丢掉这些信息以后会怎样？

（在这里写你自己的话。）

## 3. 抽不出文字的 PDF 为什么不能记成「这份文档没有内容」？字符预算为什么不能直接当成 Token 预算？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

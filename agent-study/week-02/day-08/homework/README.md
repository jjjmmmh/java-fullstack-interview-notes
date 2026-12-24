# Day 8 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的「多块审查结果汇总」脚本。读取 Diff 索引和多块 finding，完成 Schema 校验、行号落地、确定性去重、风险定级和部分失败降级，并打印完整报告 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 8 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行。路径按你的实际文件来，下面是 Day 8 的路径：

```bash
git status
git add agent-study/week-02/day-08/homework/solution.py agent-study/week-02/day-08/homework/notes.md
git commit -m "Add day 8 agent study homework"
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
- 密钥只放在环境变量里。今天的作业以本地模拟数据为主，不要求调用真实模型接口。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。如果你改用了别的文件名，例如 `.env.local`，先把这个名字加进 `.gitignore`，再执行 `git add`。

## 没有密钥时怎么交

今天的作业不依赖 `LLM_API_KEY`。`solution.py` 使用内置的 Diff 索引和多块模拟 finding，在本地跑完校验、去重、汇总和降级。运行时写明这是本地模拟汇总，没有调用真实模型接口。

内置样例要覆盖下面这些情况，并在报告里都能核对到：

1. 合法条目：文件和 `+` 侧行号都落在 Diff 索引里，落地为 `verified`。
2. 重复条目：同一 `(file_path, line, category)` 或邻近行上的同类问题，去重后只留更严重或信息更完整的一条，并记录丢弃原因。
3. 幻觉文件名：文件不在本次 Diff 索引里，落地为 `dropped_hallucination`，拦截丢弃并计数。
4. 偏移行号：文件在本次 Diff 中，但行号没有命中变更行，落地为 `unverified_line`，降级保留供人工复核。
5. 失败块：至少一块失败。整体状态是 `partial`，成功块结果仍保留，`failed_chunks` 写明 `chunk_id`、文件列表和失败原因。有失败块时不能宣称「无问题」，`has_issues` 不能写成 `false`。

解析和校验使用 Pydantic。不要用 `eval`。带类型标注。索引表为空、finding 缺字段、失败块没有写原因时，给出能读懂的说明。

## notes.md 模板

把下面这一段复制成 `agent-study/week-02/day-08/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 8 学习笔记

## 1. 为什么多块审查的 Reduce 汇总优先用确定性 Python 代码而不是再调一次 LLM？

（在这里写你自己的话。）

## 2. 行号落地校验如何区分 verified / unverified_line / dropped_hallucination，它的能力边界是什么？

（在这里写你自己的话。）

## 3. 5 个 Chunk 里 1 个失败时，为什么既不能整次崩溃、也不能静默忽略后宣称「无问题」？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

# Day 17 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的命令行脚本。把带来源的向量保存下来，重新读取后按问题做 Top-K 检索，并保留来源 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 17 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行：

```bash
git status
git add agent-study/week-03/day-17/homework/solution.py agent-study/week-03/day-17/homework/notes.md
git commit -m "Add day 17 agent study homework"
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
- 今天不要求调用真实 Embedding 接口，也不要求安装 Milvus、Qdrant 或 Chroma。如果运行时生成了本地库文件，例如 JSON，不要把它当成必须提交的作业；作业看的是 `solution.py` 和 `notes.md`。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。

## 没有密钥时怎么交

`solution.py` 不依赖 `LLM_API_KEY`，也不依赖 Embedding 服务的密钥。至少做到：

1. 把带来源的切块向量保存下来，并记下规则名称和维度。
2. 重新读取后，按问题做 Top-K 检索，并保留来源文件名，以及标题路径或页码。
3. 写明这是本地教学库，还是某个真实向量库。教学库不能说成已经部署了 Milvus、Qdrant 或 Chroma。
4. 空白问题、非法 Top-K、重复编号、模型不一致要明确处理。
5. 有自检，或在笔记中写出你实际跑过的场景对照。

不要用 `eval`。带类型标注。

## notes.md 模板

把下面这一段复制成 `agent-study/week-03/day-17/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 17 学习笔记

## 1. 向量库是什么？为什么切块变成向量之后，还要把向量和来源一起保存？

（在这里写你自己的话。）

## 2. 一条向量记录为什么要同时保存 chunk_id、来源、模型名称和维度？同一个 chunk_id 被再次写入时，为什么不能悄悄多出一条？

（在这里写你自己的话。）

## 3. Top-K 是什么？返回了 K 条结果，为什么不等于这 K 条都能回答问题？今天的 JSON 教学库为什么不能说成已经部署了 Milvus、Qdrant 或 Chroma？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

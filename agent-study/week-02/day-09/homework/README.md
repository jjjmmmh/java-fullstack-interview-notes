# Day 9 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的脚本。写明审查标准 Rubric 和 Few-shot 示例，解析模拟的单块审查回复，归一已知别名，用 Pydantic 校验，并区分空 `findings` 与解析失败 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 9 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行：

```bash
git status
git add agent-study/week-02/day-09/homework/solution.py agent-study/week-02/day-09/homework/notes.md
git commit -m "Add day 9 agent study homework"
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

今天的作业不依赖 `LLM_API_KEY`。`solution.py` 使用内置的模拟回复，在本地完成取出 JSON、类别归一、Pydantic 校验和失败记录。运行时写明这是本地模拟，没有调用真实模型接口。

内置样例至少覆盖：

1. 合法条目：`category` 和 `severity` 已经是固定名字，校验后保留。
2. 别名或 Markdown 围栏：例如 `SQL-Injection`，归一成 `sql_injection` 后保留，并留下归一记录。
3. 空 `findings`：表示这一块没有报告问题。
4. 未知类别：例如 `style_nit`，丢弃这一条并留下记录，不要猜成别的类别。同一块里的其他合法条目保留。
5. 截断或无法解析的 JSON：明确说明这一块解析失败，不能当成「没有问题」。

解析使用 `json.loads`，校验使用 Pydantic。不要用 `eval`。带类型标注。

## notes.md 模板

把下面这一段复制成 `agent-study/week-02/day-09/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 9 学习笔记

## 1. Rubric 是什么？为什么 Day 8 的去重要求各块使用稳定的 category？

（在这里写你自己的话。）

## 2. 已知别名和未知类别应该分别怎么处理？为什么未知类别不能猜成一个接近的名字？

（在这里写你自己的话。）

## 3. findings: [] 和 JSON 解析失败有什么区别？Few-shot 里为什么要放一条没有问题的示例？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

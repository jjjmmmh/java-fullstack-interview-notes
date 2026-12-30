# Day 14 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的命令行脚本。把代码审查小工具收成一次可核对的交付：固定流水线、结构化报告、版本或运行记录，以及自检或场景对照 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 14 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行：

```bash
git status
git add agent-study/week-02/day-14/homework/solution.py agent-study/week-02/day-14/homework/notes.md
git commit -m "Add day 14 agent study homework"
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
- 今天不要求必须调用真实模型接口。没有密钥时，用本地模拟或本机临时 HTTP 服务完成演示即可。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。

## 没有密钥时怎么交

`solution.py` 不依赖真实的 `LLM_API_KEY`。至少做到：

1. 一次完整审查能给出结构化报告，并写明版本或回复来源。
2. 一块失败时状态是 `partial`，退出码为 1，结论不能写「没有问题」。
3. 全部文件被跳过时，状态是 `no_reviewable_files`，退出码为 1。
4. 文件不存在、文件为空、内容不是 Unified Diff 时，退出码为 2。
5. 有自检，或在笔记中写出你实际跑过的场景对照。

如果实现了 live 模式，没有密钥时应退回 dry-run 或明确停止，不要把模拟结果写成真实模型的审查。dry-run 不能生成审查报告。

解析使用 `json.loads`，校验使用 Pydantic。不要用 `eval`。带类型标注。

## notes.md 模板

把下面这一段复制成 `agent-study/week-02/day-14/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 14 学习笔记

## 1. 为什么说代码审查小工具的交付物是一份可核对的结构化报告，而不是模型写出的一段审查文字？

（在这里写你自己的话。）

## 2. 运行记录里的 Prompt 版本和输入摘要分别能说明什么？它们为什么不能证明模型审查正确？

（在这里写你自己的话。）

## 3. 自检全部通过，为什么仍然不能说明真实模型的审查质量合格？dry-run 的退出码 0 为什么也不能说明审查完成？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

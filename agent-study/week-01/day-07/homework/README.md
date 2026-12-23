# Day 7 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 命令行「代码审查小工具 v1」。解析 Unified Diff，过滤并记录跳过文件，按文件 / Hunk / Token 预算分块，超长 Hunk 显式截断，用安全模板组装请求，再用 Pydantic 汇总 `CodeReviewReport` |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 7 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行。路径按你的实际文件来，下面是 Day 7 的路径：

```bash
git status
git add agent-study/week-01/day-07/homework/solution.py agent-study/week-01/day-07/homework/notes.md
git commit -m "Add day 7 agent study homework"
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
- 密钥只放在环境变量里。调用接口使用的三个名字是 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。如果你改用了别的文件名，例如 `.env.local`，先把这个名字加进 `.gitignore`，再执行 `git add`。

## 没有密钥时怎么交

`solution.py` 可以接上真实的兼容接口，也可以在读不到 `LLM_API_KEY` 时自动走本地 `--dry-run`。dry-run 要覆盖下面 3 个场景，并在终端写明：当前为本地 dry-run，未调用真实模型接口。

1. 多文件 diff 过滤 lockfile 并正常汇总。跳过的文件要出现在 `skipped_files` 里，并带上原因。报告里要有文件级状态 `ok` / `skipped`、`truncated` 标记和汇总统计。
2. 超长 Hunk 触发预算截断，并显式标记 `truncated=True`。截断后的结论只能覆盖可见片段，不能写成整文件无问题。
3. 单文件审查失败触发局部 fallback。该文件的状态是 `fallback`，`has_issues` 不能写成 `false` 来假装通过。其他文件的审查结果仍要保留。

没有密钥时也要能跑通解析、过滤、分块、预算、安全模板、Pydantic 校验和汇总。真实密钥仍然不要出现在文件里。

环境里如果还有别的密钥变量，只要 `LLM_API_KEY` 为空，就走本地 dry-run，不要悄悄发起真实请求。没有密钥时脚本应正常结束，不要因为缺 Key 就报错退出。

解析模型输出时使用 JSON 解析和 Pydantic。不要用 `eval`。组装含 Diff 的 Prompt 时，不要直接用 `str.format()`。命令行需要支持 `--diff-file` 和 `--max-diff-tokens`。不传 `--diff-file` 时，使用内置多文件示例 diff。

## notes.md 模板

把下面这一段复制成 `agent-study/week-01/day-07/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 7 学习笔记

## 1. Unified Diff 的 Hunk 头 `@@ -旧行,行数 +新行,行数 @@` 怎么读？为什么审查报告的行号必须按新文件（`+` 侧）计算？只看 Diff 时，上下文边界在哪里？

（在这里写你自己的话。）

## 2. 为什么过滤掉的文件和被截断的材料必须显式写进报告，而不能静默丢弃或悄悄截断后返回「无问题」？

（在这里写你自己的话。）

## 3. 单次 Diff 可用预算为什么要写成「模型总上下文窗口 − System Prompt − 输出预留（`max_tokens`）− 安全余量」？少扣其中任何一项，会在哪一步出问题？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

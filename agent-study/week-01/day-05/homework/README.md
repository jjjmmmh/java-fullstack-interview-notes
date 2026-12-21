# Day 5 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 命令行「最小 ReAct 代码审查循环」小工具。内置或接收待审查代码文本，提供至少 2 个只读工具（例如 `read_lines` 和 `search_keyword`），用 Pydantic 校验每一步，并实现 `max_steps`、未知工具拦截与 Observation 截断 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 5 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行。路径按你的实际文件来，下面是 Day 5 的路径：

```bash
git status
git add agent-study/week-01/day-05/homework/solution.py agent-study/week-01/day-05/homework/notes.md
git commit -m "Add day 5 agent study homework"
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

`solution.py` 可以接上真实的兼容接口，也可以在读不到 `LLM_API_KEY` 时自动走本地 `--dry-run`。dry-run 要完整跑通至少 2 轮工具调用，并在终端打印每一步的 Thought、Action、Observation 和最终的 Final Answer。终端还要写明：这是本地 dry-run，没有调用真实接口。

没有密钥时也要能跑通只读工具、Pydantic 校验、`max_steps`、未知工具拦截和 Observation 截断。真实密钥仍然不要出现在文件里。

环境里如果还有别的密钥变量，只要 `LLM_API_KEY` 为空，就走本地 dry-run，不要悄悄发起真实请求。没有密钥时脚本应正常结束，不要因为缺 Key 就报错退出。

解析模型输出时使用 JSON 解析和 Pydantic。不要用 `eval`。工具只读取传入的内存代码文本，不要执行模型给的任意代码或系统命令。

## notes.md 模板

把下面这一段复制成 `agent-study/week-01/day-05/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 5 学习笔记

## 1. 为什么光有 CoT 还不够，代码审查时为什么还要让程序执行工具，并把 Observation 送回下一轮？

（在这里写你自己的话。）

## 2. ReAct 的一步里，为什么 `action` 和 `final_answer` 必须二选一？Observation 为什么必须由程序执行工具后写入，而不能让模型自己编？

（在这里写你自己的话。）

## 3. 为什么 ReAct 循环必须写死 `max_steps`、未知工具拦截、Observation 截断和重复动作检测，而不能写成 `while True`？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

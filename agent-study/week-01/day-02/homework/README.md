# Day 2 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 命令行多轮对话脚本。能设置 `system` 提示词，裁剪历史，并用流式输出把每一轮的 `user` / `assistant` 记进同一个 `messages` 列表 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 2 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行。路径按你的实际文件来，下面是 Day 2 的路径：

```bash
git status
git add agent-study/week-01/day-02/homework/solution.py agent-study/week-01/day-02/homework/notes.md
git commit -m "Add day 2 agent study homework"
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
- `temperature` 和 `max_tokens` 可以用 `LLM_TEMPERATURE`、`LLM_MAX_TOKENS`，或命令行参数 `--temperature`、`--max-tokens`。不要把密钥和这两个数字写在一起提交。

`agent-study/.gitignore` 会忽略 `agent-study/` 目录树里的 `.venv/` 和名为 `.env` 的文件。它管不到仓库根目录的同名文件。请把虚拟环境和 `.env` 放在 `agent-study/` 下面。如果你改用了别的文件名，例如 `.env.local`，先把这个名字加进 `.gitignore`，再执行 `git add`。

## 没有密钥时怎么交

`solution.py` 可以接上真实的兼容接口，也可以在读不到 `LLM_API_KEY` 时用本地模拟流式输出把多轮 `messages` 跑通。占位回复要逐段打印，并在终端写明：这是本地占位，没有调用真实接口。

没有密钥时也要能演示三件事：历史裁剪的提示、流式逐块打印、以及 `finish_reason == "length"` 时的截断提示。截断可以用本地构造的结束原因来练习，终端里要写明这是本地模拟，没有调用真实接口。真实密钥仍然不要出现在文件里。

环境里如果还有别的密钥变量，只要 `LLM_API_KEY` 为空，就走本地占位，不要悄悄发起真实请求。

## notes.md 模板

把下面这一段复制成 `agent-study/week-01/day-02/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 2 学习笔记

## 1. Token 和上下文窗口分别是什么？为什么多轮对话变长后不能简单地把 messages[0] 一起裁掉？

（在这里写你自己的话。）

## 2. 同样是控制回复长度，max_tokens 和在 Prompt 里写「请控制在 100 字以内」有什么本质区别？如果触发了 finish_reason="length"，在后续结构化 JSON 输出场景会带来什么问题？

（在这里写你自己的话。）

## 3. 为什么大模型会产生幻觉？把 temperature 调成 0 能不能彻底消灭幻觉，为什么？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

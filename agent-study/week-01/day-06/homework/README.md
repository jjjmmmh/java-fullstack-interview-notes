# Day 6 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 命令行「稳定代码审查调用器」。用安全模板渲染带版本号的 Prompt，配置采样参数，按错误类型做指数退避重试，失败时返回明确结构化兜底 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 6 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行。路径按你的实际文件来，下面是 Day 6 的路径：

```bash
git status
git add agent-study/week-01/day-06/homework/solution.py agent-study/week-01/day-06/homework/notes.md
git commit -m "Add day 6 agent study homework"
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

`solution.py` 可以接上真实的兼容接口，也可以在读不到 `LLM_API_KEY` 时自动走本地 `--dry-run`。dry-run 要覆盖下面 3 个场景，并在终端写明：这是本地 dry-run，没有调用真实接口。

1. `--scenario retry-success`：模拟先遇到 429 或超时，退避后重试成功。
2. `--scenario auth-error`：模拟 401，立即停止，不重试。
3. `--scenario fallback`：模拟连续超时，重试耗尽后返回结构化兜底。兜底结果要写明审查未完成、错误类型和尝试次数，不能写成「无问题通过」。

没有密钥时也要能跑通模板渲染、采样参数、错误分类、指数退避和明确兜底。真实密钥仍然不要出现在文件里。

环境里如果还有别的密钥变量，只要 `LLM_API_KEY` 为空，就走本地 dry-run，不要悄悄发起真实请求。没有密钥时脚本应正常结束，不要因为缺 Key 就报错退出。

解析模型输出时使用 JSON 解析和 Pydantic。不要用 `eval`。渲染含 Java 或 JSON 花括号的 Prompt 时，不要直接用 `str.format()`。

## notes.md 模板

把下面这一段复制成 `agent-study/week-01/day-06/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 6 学习笔记

## 1. 什么是 `temperature` 和 `top_p`？为什么代码审查和结构化输出任务要用低温度，而且即便设成 0 也不能把模型当成 100% 确定性的纯函数？

（在这里写你自己的话。）

## 2. 为什么在代码审查场景里不能直接用 Python 的 `str.format()` 拼接含代码的 Prompt？把 Prompt 模板化并加版本号解决什么工程问题？

（在这里写你自己的话。）

## 3. 调用大模型 API 失败时，为什么必须区分「可重试错误」和「不可重试错误」？指数退避（Exponential Backoff）和明确失败兜底各自防什么坑？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

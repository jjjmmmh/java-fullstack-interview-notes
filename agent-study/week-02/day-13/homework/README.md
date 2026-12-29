# Day 13 作业提交指南

把今天的作业放在**本目录**，然后提交并 push 到 `main`。

需要的两个文件：

| 文件 | 内容 |
| --- | --- |
| `solution.py` | 本地可运行的命令行脚本。检查模型回复能不能当成审查结果：处理代码块包裹、截断、多个 JSON 对象和字段不合格，并且格式修复最多一次 |
| `notes.md` | 用自己的话回答下面三道思考题 |

验收标准的完整说明在上一层的学习资料里：[Day 13 学习资料](../README.md)。

## 提交步骤

在仓库根目录执行：

```bash
git status
git add agent-study/week-02/day-13/homework/solution.py agent-study/week-02/day-13/homework/notes.md
git commit -m "Add day 13 agent study homework"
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

1. 代码块包住的唯一 JSON 可以去掉标记后继续校验。
2. `finish_reason=length` 时，这一块记为失败，不补括号，也不做格式修复。
3. findings 里有条目未通过校验时，不能丢掉后把这一块当成没有问题。最多格式修复 1 次。
4. 修复后仍然不合格时，状态是 `partial`，退出码为 1，结论不能写「没有问题」。
5. 文件不存在、文件为空、内容不是 Unified Diff 时，退出码为 2。

如果实现了 live 模式，没有密钥时应退回 dry-run 或明确停止，不要把模拟结果写成真实模型的审查。dry-run 不能生成审查报告。

解析使用 `json.loads`，校验使用 Pydantic。不要用 `eval`。带类型标注。

## notes.md 模板

把下面这一段复制成 `agent-study/week-02/day-13/homework/notes.md`，然后在每题下面用自己的话写。每题写清楚「是什么」和「为什么」，两到五句就够。空着标题、或者只把题目再抄一遍，验收时会视为这题还没有回答。

```markdown
# Day 13 学习笔记

## 1. HTTP 200 为什么不等于这一块审查成功？finish_reason=length 时，为什么不能补全括号后继续解析？

（在这里写你自己的话。）

## 2. 回复被代码块包住，和回复里有多个 JSON 对象，处理方式为什么不同？

（在这里写你自己的话。）

## 3. findings 里有一条未通过校验时，为什么不能丢掉它，再把这一块当成没有问题？格式修复为什么要有次数上限？

（在这里写你自己的话。）
```

## 验收什么时候出现

本目录被 push 到 `main` 之后，次日 09:30 的定时任务会读取这里的文件，并把分析写入同日的 [review.md](../review.md)。报告会看代码正确性、工程规范、边界处理，以及这三道题的回答。

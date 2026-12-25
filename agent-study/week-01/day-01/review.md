# Day 1 作业验收报告

- 日期：2026-12-25
- 状态：已验收
- 作业目录：[homework/](homework/)
- 学习资料：[README.md](README.md)

## 说明

已读取 `main` 上的 `homework/solution.py` 和 `homework/notes.md`。下面按代码正确性、工程规范、边界处理、思考题回答来写。结论：核心的多轮对话和 `system` 提示词已经做出来，可以验收通过；有几处边界还没补上，建议之后改 `homework/` 里的文件，不必另开一天重交。

本地检查：`python3 -m py_compile` 通过，语法没有问题。当前环境没有安装 `openai` 包，脚本在导入阶段就退出，所以没有用真实接口跑通多轮对话。下面的行为判断来自逐行阅读代码，不是一次真实调用的输出。

## 代码正确性

**做得好的地方**

- `SYSTEM_PROMPT` 写在常量里，`build_conversation` 总是把它放在列表第一条。模型每次请求都能看到角色设定。
- 循环里把用户输入追加成 `("user", s)`，流式读完后把完整 `answer` 追加成 `("assistant", answer)`。下一轮会把之前的问答一起带上，这就是「脚本自己保存上下文」。
- `ChatMessage` 用 `dataclass` 表示一条消息，`to_dict()` 转成 `{"role": ..., "content": ...}`，和 Chat Completions 的消息结构对得上。
- `validate_messages` 会检查列表非空、每条是字典、`role` 只能是三种角色、`content` 是非空字符串，并指出是第几条。
- 输入 `EXIT` 时用 `s.upper() == EXIT_TAG`，大小写都能退出。
- 调用使用了 `stream=True`，并跳过 `choices` 为空的分片，用 `delta.content or ""` 避开 `None`。

**发现的问题**

- 验收要求每一轮结束后打印当前条数和角色顺序。现在 `build_conversation` 打印的是整份 `payload`。能间接看到角色，但没有单独的条数和角色顺序列表。
- `messages` 的标注写成了 `list[dict[str, str]]`，实际存的是 `("user", s)` 这种元组。运行时 Python 不检查标注，所以现在能跑；以后如果有人按标注去读 `message["role"]`，会对不上。
- 流式结束后无论 `answer` 是不是空字符串，都会 `messages.append(("assistant", answer))`。空回复会进入历史。下一轮 `validate_messages` 会因为 content 为空抛出 `ValueError`，而且这个异常没有被接住。

**原理，用大白话说**

Chat Completions 这一次请求本身不记得上一次。你把历史放进 `messages`，模型才能看见上一轮说过什么。`system` 放第一条，是因为它是整场对话的底色；后面的 `user` 和 `assistant` 按发生顺序排，模型才知道谁先说、谁后说。

## 工程规范

**做得好的地方**

- 密钥、地址和模型名都从 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` 读取，并调用了 `load_dotenv()`。
- 读到配置后只打印「已读取，内容不打印」，没有把密钥或 `base_url` 打到终端。
- 作业文件里没有看到密钥。`homework/` 目录里只有提交说明、`solution.py` 和 `notes.md`。

**可以改进的地方**

- `require_env` 在缺少 `LLM_BASE_URL` 或 `LLM_MODEL` 时也会直接退出。这能避免空配置请求，符合「给出能读懂的说明」。
- `default_headers` 里的 `x-opencode-session` 不是密钥，但和对话内容无关，可以去掉，避免以后误以为这是必须的鉴权头。

## 边界处理

**做得好的地方**

- 退出条件明确：输入 `exit`（不区分大小写）就结束循环。
- 创建请求失败时，捕获 `APIError`，把错误类型和 `exc.message` 打到标准错误，然后退出。此时还没有追加 assistant。
- 流读到一半失败时，`messages.append(("assistant", answer))` 在循环之后，异常会先退出，半截回复不会写进历史。

**发现的问题或边界漏洞**

- 只输入空白时，没有提示重新输入。空白字符串会被追加成 user。随后 `validate_messages` 发现 content 去掉空白后是空的，抛出未捕获的 `ValueError`，程序崩掉。Day 1 要求空白输入提示再输入一次，并且不把空白推进 `messages`。
- 没有密钥时脚本直接退出。Day 1 允许这样做，也允许用本地占位回复把多轮结构跑通。退出本身不算做错，只是没有占位演示。
- 如果用户在输入结束时直接关掉输入（`EOFError`），脚本没有处理。这不是当天的硬性要求，命令行脚本里值得知道。

**改进建议**

1. 读到输入后先 `s.strip()`。空白就打印「请输入非空问题」，`continue`，不要 append。
2. 流结束后，如果 `answer.strip() == ""`，打印一句说明，不要追加空的 assistant。
3. 每轮结束后打印 `len(payload)` 和 `[m["role"] for m in payload]`。
4. 把历史列表的标注改成 `list[tuple[Role, str]]`，和实际存放的元组一致。

## 思考题回答

1. **接口为什么记不住上一轮。** 你写到它相当于一次普通 HTTP 调用，没有上下文、没有状态；自己保存 messages 是为了维护当前上下文。方向正确。可以再补一句：服务端不会自动把你上一次的请求和这一次拼起来，所以「记忆」是客户端把历史重新放进这一次请求。
2. **三种角色和密钥。** system 是基础角色设定，assistant 用来记录模型回复，这两点清楚。user 那句「对用户的说话内容进行回答」容易读成 user 在回答，其实 user 是用户说的话。密钥放环境变量或 `.env`，再用 gitignore 避免推送，这一点正确。
3. **temperature、max_tokens 和流式。** max_tokens 用来卡住回复长度和费用，流式是一份份收到小分片，这两点正确。temperature 写成「越小越准确，越大越发散」不够准确。temperature 调的是抽样时有多愿意选概率没那么高的下一个 token。越小，输出越稳定、越常重复高概率的说法；越大，用词更多变。稳定不等于正确，温度低也可能一本正经地答错。

## 总评

Day 1 已验收。多轮 `messages`、`system` 提示词、环境变量读密钥、流式拼接和失败时不写入半截回复，这些主干是对的。优先补三处：空白输入不要进历史；空的 assistant 不要追加；temperature 不要理解成「准确率旋钮」。

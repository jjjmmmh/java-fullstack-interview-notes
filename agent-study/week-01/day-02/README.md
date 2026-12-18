# 第 1 周第 2 天：Token、上下文窗口、流式输出（SSE）与幻觉边界

- 日期：2026-12-18
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 1 周第 1 天](../day-01/README.md)

Day 1 把两块地基放平了：项目自己的虚拟环境、密钥放在环境变量里，以及一次对话在程序里是一份 `messages` 列表。今天不换接口。今天把同一次调用背后，最影响稳定性、体验和费用的四个机制讲透：Token、上下文窗口、流式输出、采样参数和幻觉边界。

这四个机制会直接写进第 1–2 周最后那个结构化「代码审查」小工具。diff 很长时要知道它占多少 token；`system` 里写的输出格式不能在裁历史时被丢掉；回复被 `max_tokens` 拦腰截断时，半截 JSON 不能当成审查结果；温度调低只会让模型稳定，不会让编出来的行号变成真的。

## 今天结束时你手里有什么

1. 你能解释 token 为什么不是「一个字」或「一个英文单词」，也能看懂响应里的 `usage`。
2. 你有一个不依赖第三方包的保守估算函数，并且知道账单以服务端 `usage` 为准。
3. 你有一个 `trim_messages`：始终保留 `messages[0]`，成对丢掉最早的 `user` / `assistant`。
4. 你读过并能运行示例 B 的本地占位流。它不需要 API Key。有密钥时，同一份读取循环走 `stream=True`。
5. 你能说清 `temperature`、`top_p`、`max_tokens` 各管什么，以及温度为 0 仍然会幻觉。
6. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1–2 周「建立 LLM 与 Prompt 基础」的第 2 天。总览在 [学习线入口](../../README.md)。这一周的交付物是一个结构化的代码审查小工具：输入代码或 diff，输出符合 Schema 的审查意见。

**为什么今天先讲这四件事。** Day 1 的脚本已经能把 `system`、`user`、`assistant` 按顺序放进列表，再发出去。列表一长，四件新问题会同时出现：

- 费用和长度限制按 token 计，不按你肉眼看到的字数计。
- 模型一次能读的 token 有上限。超了，请求会失败，或者最早的那些话不见了。
- 人看回复时希望第一个字先出现，后面的字接着往下走。程序要把完整文本和结束原因收回来，再写进历史。
- 模型会把「最像下一句的话」说得很确定。这个确定来自概率，不来自查证。

**后面几天怎么用到今天。** Prompt 工程会把任务、输出字段和例子写进 `system`。结构化输出要求整段回复是可解析的 JSON。代码审查 Agent 会把 diff 放进 `user`。这三件事都假设：`system` 还在、回复没被截断、低温输出仍要校验。今天把这三条约好。

**边界。** 今天不讲 RAG 的检索实现，不讲工具调用循环，也不要求安装 `tiktoken`。RAG（Retrieval-Augmented Generation，检索增强生成）和工具调用在总览的后面几周。今天只把它们当成「幻觉防线」里的两层名字。

## 2. Token 是什么：模型为什么不是按“字”读文本

### 2.1 先把 token 想成一块乐高

**是什么。** Token 是模型词表里的一块积木。词表是一份允许使用的积木清单，每一块对应一个整数编号。模型读文本，是把字符串切成这些编号；模型写回复，是一个编号一个编号地往下接。计费、上下文窗口、`max_tokens` 数的都是编号的个数。

**为什么要单独记这个单位。** 词表是从训练文本里统计出来的常用块。一个 Unicode 字符不一定是一块，一个英文单词也不一定是一块。常见英文单词经常是一整块。没进词表的片段会继续往下拆，最细可以拆到字节。所以：

- 一个汉字可能是 1 个 token，也可能要好几块字节拼起来才能还原成这个字。
- 一个英文单词可能是 1 个 token。一个长句也可能只有十几个 token。
- 空格、标点、换行、缩进都会占块。代码里这些符号很密。

Java 里的 `String.length()`，以及 Python 3 的 `len`，量的是字符（Python 数的是码点）。那是给程序看的长度。模型的长度是另一把尺子。

**一个具体例子。** 「Hello」在下面两套编码里都是 1 个 token，`len` 却是 5。「你好」的 `len` 是 2；同一套旧编码里是 2 个 token，较新的一套编码里是 1 个 token。两个函数都没算错，它们量的不是同一个东西。

### 2.2 中文、英文、代码，数字为什么对不齐

**是什么。** 同一段意思，换成中文、英文或代码，token 数会变。换一套词表，中文的数字还会再变一次。

**为什么要管它。** 用「大约 1000 个汉字」去预留窗口，在旧词表上会把中文估少，请求到了服务端才发现超限。把某一篇博客里的「1 个 token 约等于 4 个英文字符」抄来估中文，方向会反。代码审查要送 diff，diff 里的符号比散文更碎，也不能按英文散文的比例去估。

**编写本页时量到的数字。** 临时虚拟环境里的 `tiktoken` 版本是 **0.14.0**。用它的 `cl100k_base` 和 `o200k_base` 两套编码，对同一批字符串各编了一次。`cl100k_base` 是较早一批聊天模型用的编码，`o200k_base` 是更新的一套。你的模型用哪一套，以服务商文档为准。本页不把其中任何一套说成「所有模型的分词器」。

可选脚本和完整输出在文末验证记录里。下表的 token 列来自那次运行，估算列来自示例 A 的 `estimate_tokens`。

| 文本 | 字符数 | cl100k_base | o200k_base | 本页估算 |
| --- | ---: | ---: | ---: | ---: |
| 你好，请用一句话解释什么是虚拟环境。 | 18 | 22 | 12 | 36 |
| Hello, explain what a virtual environment is in one sentence. | 61 | 12 | 12 | 31 |
| 示例 A 里的 `add` 函数，含换行和缩进 | 62 | 18 | 18 | 31 |
| Hello | 5 | 1 | 1 | 3 |
| 你好 | 2 | 2 | 1 | 4 |
| virtual environment | 19 | 2 | 2 | 10 |
| 虚拟环境 | 4 | 7 | 3 | 8 |
| 龘 | 1 | 2 | 2 | 2 |
| 𪚥 | 1 | 4 | 4 | 4 |
| 😊 | 1 | 2 | 1 | 4 |

从这张表里可以直接读到四件事：

- 英文句子 61 个字符，两套编码都是 12 个 token。「virtual environment」19 个字符是 2 个 token，第二块带一个前导空格。
- 中文句子只有 18 个字符。`cl100k_base` 上是 22 个 token，比那句更长的英文还多；`o200k_base` 上是 12，和英文句子相同。更短的字符串可以更贵，换编码之后又可以变得一样贵。
- 「虚拟环境」在 `cl100k_base` 上是 7 块。能单独还原成汉字的只有「环」，其余块是不完整的字节。同一词在 `o200k_base` 上是「虚」「拟」「环境」三块。
- 示例函数 62 个字符，两套编码都是 18 个 token。`def`、括号、冒号、缩进各自占块。

**边界。** 表里的数字只对 `tiktoken` 0.14.0 的这两套编码成立。服务商换模型、换词表，数字就变。特殊符号、长数字、Base64、压缩过的前端代码，都可能比这张表更碎。不要把某一格的比例背下来当成公式。

### 2.3 账单看 `usage`

**是什么。** 一次完成请求的账本通常放在响应的 `usage` 里。`openai` 3.72.0 的 `CompletionUsage` 有三个必填整数，注释原文是：

- `prompt_tokens`：Number of tokens in the prompt.
- `completion_tokens`：Number of tokens in the generated completion.
- `total_tokens`：Total number of tokens used in the request (prompt + completion).

用今天的话说：`prompt_tokens` 是你这次交出去的全部消息（`system`、历史、本轮 `user`）占了多少；`completion_tokens` 是模型这次生成了多少；`total_tokens` 是两者相加。

下面是字段形状，数字是占位，**不是**这次编写抓到的真实响应：

```json
{
  "usage": {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0
  }
}
```

**为什么要自己看这个字段。** 本地估算用来决定「发之前要不要裁」。钱和配额按服务端这本账扣。两本账不一致时，以 `usage` 为准，再回去修正估算。

**流式响应里的 usage。** `openai` 3.72.0 的 `ChatCompletionStreamOptionsParam` 写明：把 `include_usage` 设为真时，`data: [DONE]` 之前会多来一块。这块的 `usage` 是整次请求的统计，`choices` 永远是空数组。同一段注释还写明：流被中断时，你可能收不到这最后一块。类型注释也写了，最后这块会让 `choices` 变成空列表。

示例 B **没有**打开 `include_usage`。循环里仍然先判断 `choices` 是不是空的，因为库已经说明空列表会出现。空列表上写 `chunk.choices[0]` 会抛 `IndexError`。

**边界。** 有的模型会把推理用的 token 也算进完成一侧。`CompletionTokensDetails` 里有可选的 `reasoning_tokens`。可见的那段文字因此可能短于 `completion_tokens`。本页没有发起真实请求，看不到一份真实的 `usage`。先记住账本和肉眼看到的字符串不是同一把尺子。

### 2.4 `tiktoken` 的思路，以及没有额外依赖时怎么估

**是什么。** `tiktoken` 是 OpenAI 开源的分词库。用法就是：按模型文档选一套编码，`encode` 得到一串整数，整数的个数就是 token 数。上面的表是这样做出来的。

**为什么作业不要求安装它。** 它多一个依赖，词表也要另准备。复习环境、内网机器、没装包的解释器，都要能先把裁剪跑通。示例 A 只用标准库，给一个故意偏大的估算，当作裁剪前的安全垫。

**怎么做。** `estimate_tokens` 的规则写在函数文档字符串里，这里用一句话复述：

- 空字符串是 0。
- 码点大于 U+FFFF 的字符按 4 计。表里的「𪚥」和「😊」走这条。
- CJK 统一汉字、扩展 A、中日韩标点、全角字符按 2 计。
- 其余字符每 2 个计 1 个，零头进 1。
- 一条消息再加 4。这 4 是教学用的外壳余量，用来盖住 `role` 外面的 JSON，不是某个模型公布的开销。

**一个具体例子。** 中文句子估算 36，高于 22，也高于 12。英文句子估算 31，高于 12。示例函数估算 31，高于 18。「𪚥」估算 4，和两次测量相同，没有再多留。

**边界。** 对这 10 条文本，估算都大于或等于两次测量。这只说明安全垫在这些样本上没有偏小。别的字符、别的编码仍可能让估算偏小。偏大的后果是你更早裁掉历史，少用一点本可以留下的上下文。偏小的后果是请求在服务端被拒绝。预算不要顶满整个窗口：先扣掉留给回复的 `max_tokens`，再拿剩下的数去裁历史。

可选对照脚本如下。没有 `tiktoken` 时它会说明缺包并正常结束。保存时不要用 `tiktoken.py` 这个文件名：Python 会优先导入当前目录里的同名文件，`import tiktoken` 就会引到脚本自己。

```python
"""可选对照：打印 tiktoken 对几段文本的 token 数。

作业不要求安装 tiktoken。
当前解释器没有这个包时，脚本说明缺包并正常结束。
不要把本文件保存成 tiktoken.py，否则 import tiktoken 会引到这个文件自己。
运行：python3 本文件.py
"""

from __future__ import annotations

SAMPLES: list[str] = [
    "你好，请用一句话解释什么是虚拟环境。",
    "Hello, explain what a virtual environment is in one sentence.",
    "def add(left: int, right: int) -> int:\n    return left + right",
    "Hello",
    "你好",
    "virtual environment",
    "虚拟环境",
    "龘",
    "𪚥",
    "😊",
]


def main() -> None:
    try:
        import tiktoken
    except ImportError:
        print("当前解释器没有 tiktoken。这是可选对照，不影响示例 A。")
        return

    print(f"tiktoken {tiktoken.__version__}")
    encodings = [tiktoken.get_encoding(name) for name in ("cl100k_base", "o200k_base")]
    print(f"{'chars':>5} {'cl100k_base':>12} {'o200k_base':>12} text")
    for text in SAMPLES:
        counts = [len(encoding.encode(text)) for encoding in encodings]
        shown = text.replace("\n", "\\n")
        print(f"{len(text):5d} {counts[0]:12d} {counts[1]:12d} {shown}")

    def show_pieces(encoding_name: str, text: str) -> None:
        encoding = tiktoken.get_encoding(encoding_name)
        print(f"切分 {encoding_name} {text!r}:")
        for token in encoding.encode(text):
            raw = encoding.decode_single_token_bytes(token)
            try:
                piece = raw.decode("utf-8")
            except UnicodeDecodeError:
                piece = "字节 " + raw.hex()
            print(f"  {piece!r}")

    show_pieces("cl100k_base", "虚拟环境")
    show_pieces("o200k_base", "虚拟环境")
    show_pieces("cl100k_base", "virtual environment")


if __name__ == "__main__":
    main()
```

## 3. 上下文窗口（Context Window）与历史裁剪策略

### 3.1 一张固定大小的办公桌

**是什么。** 上下文窗口（Context Window）是模型这一次请求能放下的 token 总量。可以把它想成一张固定大小的办公桌。同一次请求里，下面四样东西要同时摆上去：

```text
| system | 较早的历史轮次 | 最近的历史轮次 | 本轮 user | 预留给回复的 max_tokens |
|<------------------------ 上下文窗口（单位是 token） ------------------------>|
```

**为什么要管它。** Day 1 说过：这个 HTTP 接口不替你保存会话，每轮都要自己把 `messages` 再送一遍。轮次一多，桌子先被历史占满。`system` 里的语言、拒答规则、输出格式如果被挤出去，后面的审查结果会换一种语言，或者不再按字段说话。

**边界。** 窗口有多大，写在该模型的文档里，常见说法是 context window 或 context length。本页不写死某一个型号的数字。那会过时，而且编写时没有为了核对数字去调用模型。

### 3.2 超出窗口时会发生什么

桌子摆不下时，常见两类结果。具体哪一类，以你的服务商为准。本页没有故意发送超限请求，所以不引用某一家的报错原文。

- 接口拒绝这次请求。错误文本里常见上下文长度、context length、maximum context 一类说法。这次调用失败，历史里也不该再追加一条空的 assistant。
- 有的产品在服务端自己丢掉最早的消息，再继续生成。程序没有报错，`system` 或早期事实却已经不在了。

自己裁，是为了让丢掉的内容是你选的那几轮。

`max_tokens` 管的是桌子右侧那块预留，也是生成过程的硬刹车。输入本身已经超过窗口，和回复生成到一半被刹车，是两件不同的事。前者请求可能直接失败；后者请求成功结束，`finish_reason` 为 `length`，正文是半截的。硬刹车放在第五节。

### 3.3 滑动窗口：留着第一条，成对丢掉最早的轮次

**是什么。** 滑动窗口裁剪是：历史变长时，从最早的对话往外拿，给新问题和回复腾位置。

今天的规则有五条：

1. `messages[0]` 必须是 `system`，并且永远留着。作业和 Day 1 一样，开头只放一条 `system`。
2. 一个完整轮次是一条 `user` 加上紧跟的一条 `assistant`。丢掉时两行一起丢。
3. 末尾还没回复的那条 `user` 是本轮问题，另留，不把它算进「已经完成的轮次」。
4. 默认最多保留最近 6 个完整轮次。6 是作业的例子，不是模型的窗口大小。
5. 若另外给了 token 预算，就在轮数限制之上继续成对丢，直到估算放进预算，或者已经没有完整轮次可丢。

**为什么不能把 `messages[0]` 一起裁掉。** 列表变长之后，最早的那条恰好是工作说明。按「只保留最后 N 条」均匀切一刀，第一刀就会切到它。后面的模型仍然会回答，只是不再遵守语言、拒答和输出格式。多轮对话要忘记的是闲聊，不是规矩。

**为什么要成对丢。** 只删 `user`、留下 `assistant`，或者反过来，角色交替就断了。有的兼容接口会拒绝这种历史。模型也可能把一条没头没尾的回答当成已经成立的事实。成对丢，剩下的序列仍然是 `system`、`user`、`assistant`、`user`，如此交替。

**为什么对不上就停。** 历史如果从一条孤立的 `assistant` 开始，它不是一个完整轮次。示例 A 遇到这种情况会停下来，不把这一条单独删掉。修复方式是把历史接回成对的样子，而不是在裁剪函数里猜哪条该扔。

**token 预算怎么传。** `token_budget` 是消息本身的估算上限，不含回复。调用前用「窗口减去 `max_tokens`」得到它。预算小到连 `system` 加当前 `user` 都放不下时，函数不再拆这两条。这时要缩短本轮输入，例如少贴一点 diff。继续删历史已经没有完整轮次可删。

**编写示例时踩到的一个 Python 切片。** 第一次把「保留 0 轮」写成 `pairs[-max_rounds:]`。`max_rounds` 为 0 时，`-0` 就是 `0`，切片等于原列表，最早的轮次一条都没丢掉，打印出来的角色和裁剪前一样。改成只有 `max_rounds > 0` 才做负索引切片之后，「最多 0 轮」才变成 `system` 加当前 `user`。文末的输出是改完之后的那一次。

### 3.4 示例 A

下面整段只使用标准库。不访问网络，不读取密钥。把代码保存成文件后执行：

```bash
python3 你保存的文件名.py
```

```python
"""示例 A：保守估算 token，并成对裁剪历史（无需 API Key）。

这个文件只使用 Python 标准库。
它不访问网络，也不读取密钥。
运行：python3 本文件.py
"""

from __future__ import annotations

from dataclasses import dataclass


def estimate_tokens(text: str) -> int:
    """按字符做保守估算，给裁剪当安全垫。

    空字符串返回 0。
    码点大于 U+FFFF 的字符（不少 emoji、增补平面汉字）按 4 计。
    CJK 统一汉字、扩展 A、中日韩标点和全角字符按 2 计。
    其余字符每 2 个计 1 个，不足 2 个进 1。

    这不是任何一个模型的分词器。账单以服务端 usage 为准。
    """
    if text == "":
        return 0

    supplementary = 0
    cjk_like = 0
    other = 0
    for char in text:
        code = ord(char)
        if code > 0xFFFF:
            supplementary += 1
        elif (
            0x3400 <= code <= 0x4DBF
            or 0x4E00 <= code <= 0x9FFF
            or 0x3000 <= code <= 0x303F
            or 0xFF00 <= code <= 0xFFEF
        ):
            cjk_like += 1
        else:
            other += 1

    other_tokens = (other + 1) // 2 if other else 0
    return supplementary * 4 + cjk_like * 2 + other_tokens


def estimate_message_tokens(message: dict[str, str]) -> int:
    """估算一条消息。末尾的 4 是教学用的外壳余量，用来盖住角色名外面的 JSON 结构。"""
    role = message.get("role") or ""
    content = message.get("content") or ""
    return estimate_tokens(role) + estimate_tokens(content) + 4


def estimate_messages_tokens(messages: list[dict[str, str]]) -> int:
    return sum(estimate_message_tokens(message) for message in messages)


@dataclass(frozen=True)
class TrimResult:
    """裁剪结果。dropped_messages 是被丢掉的消息条数，0 表示没有裁。"""

    messages: list[dict[str, str]]
    dropped_messages: int


def _completed_pairs(
    history: list[dict[str, str]],
) -> tuple[list[tuple[dict[str, str], dict[str, str]]], list[dict[str, str]]]:
    """从历史开头切出连续的 (user, assistant) 轮次。

    一旦角色对不上，后面整段留在尾巴里，避免拆开不成对的消息。
    """
    pairs: list[tuple[dict[str, str], dict[str, str]]] = []
    index = 0
    while index + 1 < len(history):
        first = history[index]
        second = history[index + 1]
        if first.get("role") == "user" and second.get("role") == "assistant":
            pairs.append((first, second))
            index += 2
            continue
        break
    return pairs, history[index:]


def trim_messages(
    messages: list[dict[str, str]],
    *,
    max_rounds: int = 6,
    token_budget: int | None = None,
) -> TrimResult:
    """保留 messages[0]，成对丢掉最早的 user/assistant 轮次。

    max_rounds：最多留下多少个已经完成的轮次。末尾还没回复的那条 user 会另留。
    token_budget：消息本身的估算上限。调用方应先扣掉留给回复的 max_tokens。
    预算仍然放不下时，不再拆开 system 和当前这条 user。
    """
    if not messages:
        return TrimResult(messages=[], dropped_messages=0)
    if max_rounds < 0:
        raise ValueError("max_rounds 不能为负数")
    if token_budget is not None and token_budget < 0:
        raise ValueError("token_budget 不能为负数")

    head = messages[0]
    if head.get("role") != "system":
        raise ValueError("messages[0] 必须是 system，裁剪不会把第一条丢掉")

    pairs, tail = _completed_pairs(list(messages[1:]))
    dropped = 0

    if len(pairs) > max_rounds:
        dropped += (len(pairs) - max_rounds) * 2
        # pairs[-0:] 在 Python 里等于 pairs 本身，所以 0 轮要单独收成空列表。
        pairs = pairs[-max_rounds:] if max_rounds > 0 else []

    while token_budget is not None and pairs:
        candidate = [head]
        for user_message, assistant_message in pairs:
            candidate.append(user_message)
            candidate.append(assistant_message)
        candidate.extend(tail)
        if estimate_messages_tokens(candidate) <= token_budget:
            break
        pairs.pop(0)
        dropped += 2

    trimmed = [head]
    for user_message, assistant_message in pairs:
        trimmed.append(user_message)
        trimmed.append(assistant_message)
    trimmed.extend(tail)
    return TrimResult(messages=trimmed, dropped_messages=dropped)


def _roles(messages: list[dict[str, str]]) -> list[str]:
    return [message["role"] for message in messages]


def _assert_keeps_system_and_alternates(messages: list[dict[str, str]]) -> None:
    if not messages or messages[0].get("role") != "system":
        raise AssertionError(f"第一条必须是 system，实际是 {_roles(messages)}")
    expect = "user"
    for message in messages[1:]:
        if message.get("role") != expect:
            raise AssertionError(f"角色交替被破坏: {_roles(messages)}")
        expect = "assistant" if expect == "user" else "user"


def _sample_messages() -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": "你是代码审查助手。用简体中文。没有依据就回答不知道。",
        },
        {"role": "user", "content": "第1轮：token 是什么？"},
        {"role": "assistant", "content": "第1轮：token 是模型词表里的一块。"},
        {"role": "user", "content": "第2轮：上下文窗口是什么？"},
        {"role": "assistant", "content": "第2轮：它是这一次请求能放下的总长度。"},
        {"role": "user", "content": "第3轮：为什么要留着 system？"},
        {"role": "assistant", "content": "第3轮：工作说明放在第一条，裁历史时不能撤走。"},
        {"role": "user", "content": "第4轮：只根据最近的问题回答。"},
    ]


def _print_trim(title: str, result: TrimResult, source: list[dict[str, str]]) -> None:
    print(title)
    print("  角色:", _roles(result.messages))
    print("  丢掉的消息条数:", result.dropped_messages)
    print("  估算 token:", estimate_messages_tokens(result.messages))
    print("  第一条正文未被改写:", result.messages[0]["content"] == source[0]["content"])
    if result.dropped_messages:
        rounds = result.dropped_messages // 2
        print(
            f"  已裁剪最早的 {result.dropped_messages} 条历史消息"
            f"（{rounds} 轮）。system 提示词仍保留。"
        )
    _assert_keeps_system_and_alternates(result.messages)


def main() -> None:
    samples = [
        ("中文", "你好，请用一句话解释什么是虚拟环境。"),
        ("英文", "Hello, explain what a virtual environment is in one sentence."),
        ("代码", "def add(left: int, right: int) -> int:\n    return left + right"),
    ]
    print("保守估算（不是模型分词器的结果）:")
    for label, text in samples:
        print(f"  {label}: 字符 {len(text)}，估算 token {estimate_tokens(text)}")

    messages = _sample_messages()
    print("裁剪前角色:", _roles(messages))
    print("裁剪前估算 token:", estimate_messages_tokens(messages))

    by_rounds = trim_messages(messages, max_rounds=2)
    _print_trim("按最多 2 轮裁剪:", by_rounds, messages)
    print(
        "  保留的 user 正文:",
        [item["content"] for item in by_rounds.messages if item["role"] == "user"],
    )

    by_budget = trim_messages(messages, max_rounds=6, token_budget=200)
    _print_trim("最多 6 轮，且 token 预算 200:", by_budget, messages)

    too_small = trim_messages(messages, max_rounds=6, token_budget=80)
    _print_trim("最多 6 轮，且 token 预算 80:", too_small, messages)
    estimated = estimate_messages_tokens(too_small.messages)
    if estimated > 80:
        print(
            "  预算 80 仍放不下。剩下的是 system 和当前 user，"
            f"估算 {estimated}。函数没有把这两条拆开。"
        )

    no_history = trim_messages(messages, max_rounds=0)
    _print_trim("最多 0 轮:", no_history, messages)

    broken = [
        {"role": "system", "content": "规矩"},
        {"role": "assistant", "content": "孤立的回答"},
        {"role": "user", "content": "下一句"},
    ]
    kept_broken = trim_messages(broken, max_rounds=0)
    print("开头对不成轮次时不拆开。角色:", _roles(kept_broken.messages))
    print("  丢掉的消息条数:", kept_broken.dropped_messages)

    try:
        trim_messages([{"role": "user", "content": "没有 system"}], max_rounds=6)
    except ValueError as exc:
        print("缺少 system 已被拦住:", exc)
    else:
        raise AssertionError("缺少 system 时应该被拦住")

    print("传入的列表长度未变:", len(messages) == 8)
    print("返回的是新列表:", by_rounds.messages is not messages)
    print("本地校验通过")


if __name__ == "__main__":
    main()
```

读输出时可以顺着这四次裁剪看：

- 最多 2 轮：丢掉第 1 轮，留下第 2 轮、第 3 轮，以及还没回答的第 4 轮。估算从 318 降到 255。
- 预算 200：2 轮时的 255 仍然超过 200，再丢掉第 2 轮。留下第 3 轮和当前 `user`，估算 178。
- 预算 80：完整轮次都丢掉了，剩下 `system` 和当前 `user`，估算仍是 94。函数说明这条放不下，并且没有把这两条拆开。
- 最多 0 轮：同样只剩 `system` 和当前 `user`。传入的原列表长度仍是 8，返回的是另一个列表。

## 4. 流式输出（Streaming / SSE）实战

### 4.1 一次性拿回整段，和一边生成一边推

**是什么。** 不打开流式时，程序发出请求后一直等，直到服务把回复生成完，一次拿回一个完整对象。等待期间终端上没有字。

打开流式时，HTTP 响应不马上结束。服务每生成一小块，就按事件推出来。`openai` 3.72.0 对 `stream` 参数的说明是：设为真时，模型的响应数据会用 **server-sent events** 推给客户端。Server-Sent Events 缩写 SSE，意思是服务器发送事件：连接保持着，服务器按事件把小块数据推给客户端，客户端逐块读。

**和 Java 的对应关系。** Spring MVC 里做这件事的类是 `SseEmitter`：先返回这个对象，再用 `send` 一段段推。WebFlux 里对应的是 `Flux` 配上 SSE。都是「响应先开始，正文随后到达」。Day 1 的非流式调用更接近一次性拿完整响应体。

**为什么 Agent 两种都要会。** 聊天界面在意「第一个字什么时候出现」。工具调用和结构化 JSON 在意「这一段是不是已经完整、能不能解析」。请求里的 `messages` 是同一份，变的是你怎么收。

### 4.2 首字延迟（TTFT）和总耗时

**是什么。** TTFT（Time To First Token，首字延迟）是从请求发出，到第一块正文到达的时间。总耗时是从请求发出，到流结束或一次性响应返回的时间。

**为什么要分开。** 流式把 TTFT 暴露给界面：用户先看见第一个字，后面的字继续接上。它不减少模型要生成的 token 数。总耗时仍然跟着「生成了多少 token、服务推得有多快」走。费用看 `usage`，不看你开没开流式。

**边界。** 首字很快、总长度很长的回复，体验上已经有反应，账上仍然按全部 token 计。流到一半断网，你手里是半句。半句的处理和 `finish_reason == "length"` 不一样，见示例 B 的后两段。

### 4.3 用 `openai` SDK 逐块读

**是什么。** `stream=True` 时，`client.chat.completions.create(...)` 返回一个可迭代对象。每一块上和今天有关的路径是：

- `chunk.choices`：可能是空列表。
- `chunk.choices[0].delta.content`：类型在 3.72.0 里是可选字符串，角色块和收尾块经常是 `None`。
- `chunk.choices[0].finish_reason`：大多数块是空的。结束那一块才会带上原因。

`finish_reason` 在这个版本的类型里可以是 `stop`、`length`、`tool_calls`、`content_filter`、`function_call`，或空。注释写明：`stop` 是自然停住或命中了你提供的停止序列；`length` 是达到了请求里声明的 token 上限。今天的作业要认出 `stop` 和 `length`。另外三个名字先知道存在。Day 1 已经见过工具调用的结构，真正去接是后面几周的事。

**怎么做。** 循环里按这个顺序：

1. `choices` 为空就跳过，不要取 `[0]`。
2. `delta.content` 有文字才打印、才拼进缓冲区。打印用 `print(piece, end="", flush=True)`，这样一块到达就显示一块，而不是等换行才刷出来。
3. `content` 是 `None` 时不要把 Python 的 `"None"` 拼进回复。
4. 记下最后一次非空的 `finish_reason`。
5. 循环正常结束、并且拼出来的正文不是空字符串时，才把完整文本追加为一条 `assistant`。
6. 若 `finish_reason == "length"`，追加之后在终端打印：`回复因达到 max_tokens 上限被截断`。

`length` 是服务正常结束的一种。截断的文本是你这次真正拿到的全部正文，要写回历史，否则下一轮会假装没说过这半句。同时必须告诉人：这半句不完整。连接中途抛错则相反：循环没有正常结束，不要追加。

**真实调用长什么样。** 示例 B 的 `run_remote` 在读到 `LLM_API_KEY` 时才会执行。它使用 `openai` 3.72.0 里仍然存在的参数名：

```text
stream = client.chat.completions.create(
    model=model,
    messages=messages,
    temperature=temperature,
    max_tokens=max_tokens,
    stream=True,
)
```

Day 1 的示例 B 按同一版本文档的建议，真实调用传的是 `max_completion_tokens`。那个注释写明：`max_tokens` 已建议改用 `max_completion_tokens`，并且和 o 系列模型不兼容。今天的示例把参数名写成 `max_tokens`，是为了和作业里的配置项对齐：配置项表示「回复 token 上限」。你的服务商若拒绝旧字段，把这个参数名改成 `max_completion_tokens`，配置项的名字不用改。

密钥和 `LLM_BASE_URL` 只读取，不打印。失败时只打印异常类型和 `APIError.message`，不打印请求对象。这个版本的 `APIError` 上挂着 `request`，认证头可能在里面。

### 4.4 没有密钥时的本地占位流

**是什么。** 读不到 `LLM_API_KEY`（没设置，或去掉空白后是空字符串）时，示例 B 不导入 `openai`，不访问网络。它用本地对象模仿三件要读的东西：`choices`、`delta.content`、`finish_reason`，然后走同一条 `consume_stream`。

占位正文以「【本地占位回复，未调用真实接口】」开头。终端也会先打印一句：没有读取到密钥，下面是本地占位。环境里即使还有 `OPENAI_API_KEY`，只要 `LLM_API_KEY` 为空，就仍然走这条本地路径，避免脚本悄悄打到另一个账号。

本地演示做了四段，每一段都是程序自己构造的，不是某次线上调用：

1. 正常结束，`finish_reason` 为 `stop`，完整占位文本被追加。
2. 只推出前两块文字，并把 `finish_reason` 标成 `length`。终端打出截断那句话。这是在练习识别结束原因，不是某次真实的超限。
3. 只有空 `choices` 和 `content is None`。正文为空，不追加。这段输出里，`content` 为 `None` 的分片是 2：开头那块，加上因为没有文字而补上的结束块。`choices` 为空仍是 1。
4. 生成器推出「半句」后抛出 `RuntimeError`。异常从 `consume_stream` 里冒出来，`assistant` 没有被追加。

**边界。** 本地对象不是 `openai` 库的类型。它只保证教学代码要读的属性在。有密钥时的真实分片还会带 `id`、`model` 等字段，示例不读它们。

```python
"""示例 B：流式读取回复；没有密钥时用本地占位流。

有三个环境变量、并且当前解释器安装了 openai 时，会发起一次真实请求：
LLM_API_KEY、LLM_BASE_URL、LLM_MODEL。
可选：LLM_TEMPERATURE（默认 0.2）、LLM_MAX_TOKENS（默认 512）。

编写本示例时，临时虚拟环境里安装到的库版本是 openai 3.72.0。
stream、temperature、max_tokens 这几个参数名按这个版本核对过。
本文件不会打印密钥，也不会把密钥写进消息。

没有 LLM_API_KEY 时不导入 openai，也不访问网络。
运行：python3 本文件.py
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass
class LocalDelta:
    """本地占位分片的正文。只模仿教学代码要读的 content 字段。"""

    content: str | None


@dataclass
class LocalChoice:
    """本地占位的一条 choice。finish_reason 为空表示这一块还没结束。"""

    delta: LocalDelta
    finish_reason: str | None = None


@dataclass
class LocalChunk:
    """本地占位的一个流式块。choices 允许为空，用来练防护。"""

    choices: list[LocalChoice]


def parse_temperature(raw: str) -> float:
    """空字符串用默认值 0.2。openai 3.72.0 的说明把取值写在 0 到 2。"""
    if raw.strip() == "":
        return 0.2
    try:
        value = float(raw)
    except ValueError:
        print(f"LLM_TEMPERATURE 必须是数字，收到的是 {raw!r}。", file=sys.stderr)
        raise SystemExit(1) from None
    if not 0 <= value <= 2:
        print(f"LLM_TEMPERATURE 需要落在 0 到 2 之间，收到的是 {value}。", file=sys.stderr)
        raise SystemExit(1)
    return value


def parse_max_tokens(raw: str) -> int:
    """空字符串用默认值 512。上限至少为 1，0 会让回复还没开始就被截断。"""
    if raw.strip() == "":
        return 512
    try:
        value = int(raw)
    except ValueError:
        print(f"LLM_MAX_TOKENS 必须是整数，收到的是 {raw!r}。", file=sys.stderr)
        raise SystemExit(1) from None
    if value < 1:
        print(f"LLM_MAX_TOKENS 需要大于等于 1，收到的是 {value}。", file=sys.stderr)
        raise SystemExit(1)
    return value


def consume_stream(
    chunks: Iterable[object],
    messages: list[dict[str, str]],
) -> str | None:
    """逐块打印，结束后把完整正文追加为 assistant。

    choices 为空，或者 delta.content 为 None，都跳过正文。
    finish_reason 以最后一次非空值为准。
    循环中途抛错时，不追加 assistant。
    """
    parts: list[str] = []
    finish_reason: str | None = None
    skipped_empty_choices = 0
    skipped_none_content = 0

    print("助手：", end="", flush=True)
    try:
        for chunk in chunks:
            choices = getattr(chunk, "choices", None)
            if not choices:
                skipped_empty_choices += 1
                continue
            choice = choices[0]
            delta = getattr(choice, "delta", None)
            piece = getattr(delta, "content", None) if delta is not None else None
            if piece:
                parts.append(piece)
                print(piece, end="", flush=True)
            elif piece is None:
                skipped_none_content += 1
            reason = getattr(choice, "finish_reason", None)
            if reason:
                finish_reason = reason
    finally:
        print()

    print(f"跳过 choices 为空的分片: {skipped_empty_choices}")
    print(f"遇到 content 为 None 的分片: {skipped_none_content}")
    print(f"finish_reason: {finish_reason}")

    full = "".join(parts)
    if full == "":
        print("这一轮没有可保存的正文，不追加 assistant。")
        print("当前角色:", [item["role"] for item in messages])
        return finish_reason

    messages.append({"role": "assistant", "content": full})
    if finish_reason == "length":
        print("回复因达到 max_tokens 上限被截断")
    print("当前角色:", [item["role"] for item in messages])
    return finish_reason


def placeholder_text(user_text: str) -> str:
    return f"【本地占位回复，未调用真实接口】你刚才说的是：{user_text}"


def iter_local_chunks(
    text: str,
    finish_reason: str,
    *,
    cut_at: int | None = None,
) -> Iterable[LocalChunk]:
    """逐段产出本地占位块。开头故意放一个空 choices 和一个 content 为 None 的块。"""
    pieces = [text[i : i + 6] for i in range(0, len(text), 6)]
    if cut_at is not None:
        pieces = pieces[:cut_at]

    prepared: list[LocalChunk] = [
        LocalChunk(choices=[]),
        LocalChunk(choices=[LocalChoice(delta=LocalDelta(content=None))]),
    ]
    for index, piece in enumerate(pieces):
        is_last = index == len(pieces) - 1
        prepared.append(
            LocalChunk(
                choices=[
                    LocalChoice(
                        delta=LocalDelta(content=piece),
                        finish_reason=finish_reason if is_last else None,
                    )
                ]
            )
        )
    if not pieces:
        prepared.append(
            LocalChunk(
                choices=[
                    LocalChoice(
                        delta=LocalDelta(content=None),
                        finish_reason=finish_reason,
                    )
                ]
            )
        )

    for chunk in prepared:
        time.sleep(0.02)
        yield chunk


def iter_broken() -> Iterable[LocalChunk]:
    """本地模拟流到一半断开。不是某次线上故障的记录。"""
    yield LocalChunk(choices=[LocalChoice(delta=LocalDelta(content="半句"))])
    raise RuntimeError("本地模拟：生成器中途抛出错误")


def run_local_demo(user_text: str) -> None:
    base: list[dict[str, str]] = [
        {"role": "system", "content": "你是一个耐心的 Python 助教。用简体中文。"},
        {"role": "user", "content": user_text},
    ]
    text = placeholder_text(user_text)

    print("—— 正常结束（本地占位，finish_reason=stop）——")
    normal = [dict(item) for item in base]
    consume_stream(iter_local_chunks(text, "stop"), normal)
    print("保存的 assistant 以占位声明开头:", normal[-1]["content"].startswith("【本地占位回复，未调用真实接口】"))

    print("—— 触顶截断（本地模拟 finish_reason=length，没有发起网络请求）——")
    clipped = [dict(item) for item in base]
    consume_stream(iter_local_chunks(text, "length", cut_at=2), clipped)

    print("—— 只有空分片（本地构造，没有发起网络请求）——")
    empty_case = [dict(item) for item in base]
    before = len(empty_case)
    consume_stream(
        iter_local_chunks("", "stop"),
        empty_case,
    )
    print("消息条数未增加:", len(empty_case) == before)

    print("—— 流中断（本地抛错，没有发起网络请求）——")
    broken = [dict(item) for item in base]
    try:
        consume_stream(iter_broken(), broken)
    except RuntimeError as exc:
        print(f"流式输出中断：{type(exc).__name__}: {exc}")
    print("中断后未追加 assistant。当前角色:", [item["role"] for item in broken])
    print("本地流式演示通过")


def run_remote(
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
) -> None:
    """有密钥时才走到这里。认证信息和根地址只读取，不打印。"""
    try:
        from openai import APIError, OpenAI
    except ImportError:
        print(
            "当前解释器里没有 openai 包。请先激活虚拟环境，再执行：python -m pip install openai",
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    api_key = os.environ["LLM_API_KEY"].strip()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()
    if base_url == "" or model == "":
        print("缺少环境变量 LLM_BASE_URL 或 LLM_MODEL。值不打印。", file=sys.stderr)
        raise SystemExit(1)

    print("LLM_API_KEY 与 LLM_BASE_URL 已读取，内容不打印。", file=sys.stderr)
    print(f"模型：{model}", file=sys.stderr)
    print(
        f"temperature={temperature} max_tokens={max_tokens}",
        file=sys.stderr,
    )

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=30.0)
    try:
        # max_tokens 在 openai 3.72.0 的参数列表里。
        # 同一段注释写明：该值已建议改用 max_completion_tokens，并且和 o 系列模型不兼容。
        # 服务商若拒绝旧字段，把下面这个参数名改成 max_completion_tokens。
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
    except APIError as exc:
        print(f"接口调用失败：{type(exc).__name__}: {exc.message}", file=sys.stderr)
        raise SystemExit(1) from None

    try:
        consume_stream(stream, messages)
    except APIError as exc:
        print(f"流式输出中断：{type(exc).__name__}: {exc.message}", file=sys.stderr)
        raise SystemExit(1) from None


def main() -> None:
    temperature = parse_temperature(os.environ.get("LLM_TEMPERATURE", ""))
    max_tokens = parse_max_tokens(os.environ.get("LLM_MAX_TOKENS", ""))
    print(f"配置：temperature={temperature}，max_tokens={max_tokens}")

    user_text = "上下文窗口怎么裁？"
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if api_key == "":
        print("未读取到 LLM_API_KEY。下面是本地占位流式输出，没有调用真实接口。")
        run_local_demo(user_text)
        return

    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": "你是一个面向 Java 程序员的 Python 助教。用简体中文，先给一句话解释。",
        },
        {"role": "user", "content": user_text},
    ]
    run_remote(messages, temperature=temperature, max_tokens=max_tokens)


if __name__ == "__main__":
    main()
```

有密钥时的运行顺序和 Day 1 相同：激活 `agent-study/.venv`，安装 `openai`，用 `set -a` 和 `source .env` 载入变量，再运行脚本。编写本页时没有这样做，因此这里没有模型回复。

## 5. Temperature、top_p、max_tokens 与幻觉边界

### 5.1 `temperature`：选下一块积木时的胆子

**是什么。** `temperature` 是采样温度，管的是「下一个 token 有多愿意选不那么靠前的候选」。`openai` 3.72.0 的说明写着：取值在 0 到 2 之间。更高的值（说明里的例子是 0.8）让输出更随机，更低的值（说明里的例子是 0.2）让输出更集中。说明还建议：要调它，就不要同时再调 `top_p`。

可以用选积木来想。温度接近 0 时，模型几乎总是拿走当前概率最高的那一块，句子会比较稳，同一种问法更容易得到同一种说法。温度到 0.7 或 1.0 时，它更常去拿没那么靠前的块，措辞会散开，也更容易跑题。

**为什么代码审查和信息抽取用 0 到 0.2。** 这些任务要的是稳定的字段：文件、行号、严重级别、理由。温度低，解析器看到的形状比较整齐。需要多种措辞的草稿，才用 0.7 到 1.0。温度不表示模型更聪明或更笨。

**边界。** 一部分推理模型不接受这个参数，请求会直接报参数错误。遇到这种报错，先去掉 `temperature`，再对照该模型的文档。温度再低也不等于逐字可复现。同一版本文档里 `seed` 的说明写明：相同种子和参数会尽量返回相同结果，确定性没有保证。

### 5.2 `top_p`：只在累计概率的那一截里选

**是什么。** `top_p` 是核采样（nucleus sampling）。`openai` 3.72.0 的说明写着：模型只在累计概率质量达到 `top_p` 的那些 token 里做选择。`0.1` 表示只考虑构成最高 10% 概率质量的那些 token。

**为什么工程上通常只调一个。** `temperature` 和 `top_p` 都在改「候选集合有多宽」。两个一起动，输出变了你不知道是谁造成的。文档的建议是只改其中一个。本页的示例和作业只传 `temperature`，不传 `top_p`。

**边界。** 把 `top_p` 设得很小，候选会收得很窄，效果看起来会更稳。它仍然是在采样，不会替你去查数据库，也不会把事实校验打开。

### 5.3 `max_tokens` 是硬刹车

**是什么。** `max_tokens` 是这次回复最多生成多少 token 的上限。到数之后，服务停止生成。这是服务端的计数器，不是写在提示词里的一句请求。

**和「请控制在 100 字以内」的差别。** 提示词里的字数要求，是摆在桌上的一块积木。模型可以照做，也可以多写几个字，也可以忽略。它自己决定说完时，`finish_reason` 通常仍是 `stop`。`max_tokens` 由服务端计数，数到了就停，哪怕停在半个词、半个引号、半个括号上。这时 `finish_reason` 是 `length`。

**这对后面的 JSON 意味着什么。** 第 1–2 周后面要求模型输出结构化 JSON，例如一条代码审查意见。上限若在中途触发，正文可能停成这样：

```text
{"file": "Foo.java", "line": 12, "severity":
```

上面这一行是在说明「半截长什么样」，不是某次调用的记录。`json.loads` 会失败。缺了后半个括号和后半个字段的对象，不能当成审查成功。作业今天只要求把截断检测出来并告诉用户。重试、补全、换更大的上限，留到讲 Schema 校验的那一天。提示词里再写「请输出完整 JSON」，也挡不住这道硬刹车。

**边界。** 上限设得太小，正常的短回答也会被截断。设得太大，一次跑偏的长回复会把配额用完。示例和作业的默认值是 512，温度默认 0.2。512 对一两段解释够用，对一份很长的审查清单不一定够。不够时要加大上限或让任务分批，而不是只在提示词里求模型写短。

Day 1 已经写过：这个上限管的是生成出来的回复，不管输入有多长。输入过长撞上的是上下文窗口。

### 5.4 幻觉：流畅的下一句，不是查到的事实

**是什么。** 幻觉（Hallucination）是模型给出的、读起来完整、但没有被这次请求里的材料或工具结果支撑的内容。多出来的订单号、不存在的 API、对不上 diff 的行号，都算。

**为什么会出现。** 模型的一步是：根据已经摆好的积木，按概率放下一小块。训练目标是「像语料里会出现的续写」，不是「先查询一张事实表，查不到就停」。桌上没有的事实，只要某条续写的概率很高，它就会把那条续写摆完，而且语气可以很确定。确定来自概率集中，不来自查证。

**温度为 0 时幻觉还在。** 温度接近 0，模型会稳定地拿走概率最高的那一块。最高的那一块如果是错的，每次运行都会错得差不多一样。你得到的是一个好复现的错误，不是一个被消灭的错误。代码审查里，温度为 0 会稳定地给出同一个编造的行号。把温度调高，行号可能每次不一样，仍然可能是编的。

**四层防线。** 工程上把「模型会编」当成输入条件，用程序把编造挡在业务动作之前。

1. **允许拒答。** 在 `system` 里写明：材料不够就回答「不知道」，不要补。拒答是一种成功结果。代码审查里，没看到的代码就不要给行号。
2. **给足可信上下文。** 后面几周的 RAG 先从你自己的资料里查出片段，放进这次请求，再让模型组织语言。回答要能指回片段。没查到就走第 1 层，不让模型凭空补文档。
3. **用工具查实时和精确数据。** 现在几点、这笔订单的状态、这个算术结果，让程序去查。模型只声明要不要查、参数是什么。精确事实不要靠续写去「回忆」。工具循环是第 5–6 周的内容，今天先把这条边界记住。
4. **Schema 校验，高风险动作人工确认。** 输出对不上字段、类型或枚举，就拒绝或重试。半截 JSON 在这一层会被挡住。行号要能对上 diff，才允许写回评论。退款、改数据一类动作，校验通过之后仍然等人确认。

这四层解决的是四件不同的事。温度只影响第 4 层里「形状稳不稳」，不替代前三层。

## 6. 常见踩坑清单

下面每条都是写程序时会直接碰到的点。没有把它们写成某一次线上事故。

1. **用 `len` 或「一个汉字一个 token」去卡窗口。** 表里那句 18 字的中文，在 `cl100k_base` 上是 22 个 token，在 `o200k_base` 上是 12。同一段 diff 换模型，占位会变。字符数只用来做保守估算的输入，不拿来和窗口直接比较。
2. **裁历史时把 `messages[0]` 切掉，或者只删一对里的一行。** 均匀保留「最后 N 条」会先丢掉 `system`。只删 `user` 会留下一条没有问题的 `assistant`。规则是：第一条不动，其后再成对删。对不成对就停，不要猜。
3. **流式循环直接写 `chunk.choices[0]`。** 打开 `include_usage` 时，最后一块的 `choices` 是空数组。空数组取下标抛 `IndexError`，前面已经打印的字还留在屏幕上，历史里却没有。先判断空。`delta.content is None` 时也不要拼接；角色块经常没有正文。
4. **把两种「没说完」写成同一种处理。** `finish_reason == "length"` 是正常结束，正文要追加，并打印截断提示。连接中途抛错是不正常结束，不要把半句追加成 `assistant`，否则下一轮模型会把半句当成自己已经说完的结论。示例 B 用本地构造把这两条分开跑过。
5. **把提示词里的「100 字以内」当成长度上限。** 那句话模型可以不听，而且自己收尾时 `finish_reason` 仍是 `stop`。真正会把 JSON 切成半截字段的，是 `max_tokens`。半截文本解析失败，不能写入审查结果。
6. **温度设为 0 之后不再校验。** 低温让同一种输入更倾向于同一种续写。续写本身没有依据时，错误会稳定地重复。代码审查的行号、严重级别仍然要过 Schema，并且要对得上 diff。
7. **估算顶满窗口，或在日志里打印整个异常。** 预算若不先减去 `max_tokens`，回复一开始就没有桌面，要么请求失败，要么马上 `length`。`APIError` 上有 `request`，把异常对象整个写进日志，可能把认证头一起写出去。本页只打印异常类型和 `message`。密钥、`base_url` 都不打印。

## 7. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 运行示例 A，看到估算、四次裁剪，以及最后一行「本地校验通过」。不需要 API Key。
2. 运行示例 B。没有密钥时，应看到本地占位流、`stop`、`length` 提示、空分片不追加、中断不追加。不要为了跑通把密钥写进文件。
3. 有密钥时再走 `run_remote`。确认终端没有打印密钥和根地址。这一步不做也交得了作业。
4. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
5. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
6. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个命令行多轮对话脚本：
   - 启动时确定一条 `system` 提示词。写在常量里、用 `--system` 传入，或启动时输入一次，都可以。
   - 循环读取终端。每一轮把用户的话以 `user` 追加；流式打印结束后，把完整回复以 `assistant` 追加进同一个 `messages`。
   - 调用兼容接口时使用环境变量 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。
   - `temperature` 默认 `0.2`，`max_tokens` 默认 `512`。用环境变量 `LLM_TEMPERATURE`、`LLM_MAX_TOKENS`，或命令行 `--temperature`、`--max-tokens` 改掉，至少实现其中一种。两种都实现时，命令行高于环境变量，环境变量高于默认值。
   - 实现 `trim_messages`：始终保留 `system`。按最大历史轮数裁剪，默认保留最近 6 个完整轮次，可用 `LLM_MAX_ROUNDS` 或 `--max-rounds` 修改。若另外提供 token 预算（`LLM_TOKEN_BUDGET` 或 `--token-budget`），再按预算成对丢掉最早的 `user` / `assistant`。发生裁剪时，终端要有一句短提示，能看出丢掉了内容，并且 `system` 还在。
   - 使用 `stream=True` 逐块打印。`choices` 为空或 `delta.content is None` 时不能把脚本打崩。结束后追加完整文本。检测到 `finish_reason == "length"` 时，打印 `回复因达到 max_tokens 上限被截断`。
2. **工程规范。** API Key 只来自环境变量。`solution.py` 和 `notes.md` 里不出现密钥，运行时也不打印密钥或 `base_url`。`.venv/` 和 `.env` 不被提交。本课程的忽略规则在 [`agent-study/.gitignore`](../../.gitignore)。虚拟环境和 `.env` 放在 `agent-study/` 下面。
3. **边界处理。** 只输入空白时，提示再输入，不把空白推进 `messages`。输入 `exit`（不区分大小写）时结束。没有 `LLM_API_KEY` 时，逐段打印本地占位回复，并写明这是本地占位、没有调用真实接口；不要因为环境里存在别的密钥变量就发起真实请求。调用失败，或流在中途抛错时，给出能读懂的说明，不追加空的或半截的 `assistant`。`length` 是正常结束：截断文本要追加，同时打印截断那句提示。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

没有密钥也可以交。本地占位要把多轮、裁剪、流式打印和截断提示的结构跑通。真实密钥仍然不要出现在文件里。

Token 预算用你自己的估算即可，在代码注释或笔记里写清它是估算。不要求安装 `tiktoken`。服务端若返回了 `usage`，以那本账为准；本地占位模式没有这本账。

`max_tokens` 在作业里是配置项的名字，表示回复 token 上限。`openai` 3.72.0 若对你的模型拒绝旧字段，调用时改传 `max_completion_tokens`，命令行和环境变量仍然可以叫 `max_tokens`。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. Token 和上下文窗口分别是什么？为什么多轮对话变长后不能简单地把 `messages[0]` 一起裁掉？
2. 同样是控制回复长度，`max_tokens` 和在 Prompt 里写「请控制在 100 字以内」有什么本质区别？如果触发了 `finish_reason="length"`，在后续结构化 JSON 输出场景会带来什么问题？
3. 为什么大模型会产生幻觉？把 `temperature` 调成 `0` 能不能彻底消灭幻觉，为什么？

## 编写时的验证记录

这一节只记录编写本页时在这台环境里实际跑过的命令和输出。示例 B 没有使用真实密钥，因此没有模型回复。本地四段流都是脚本自己构造的分片。

环境：`python3 --version` 打印 `Python 3.12.3`。`LANG` 是 `en_US.UTF-8`。下面三份 Python 是从本文件的代码块原样抽出后再运行的。三份都通过了 `python3 -m py_compile`，退出码 0。

示例 A 退出码 0，标准输出：

```text
保守估算（不是模型分词器的结果）:
  中文: 字符 18，估算 token 36
  英文: 字符 61，估算 token 31
  代码: 字符 62，估算 token 31
裁剪前角色: ['system', 'user', 'assistant', 'user', 'assistant', 'user', 'assistant', 'user']
裁剪前估算 token: 318
按最多 2 轮裁剪:
  角色: ['system', 'user', 'assistant', 'user', 'assistant', 'user']
  丢掉的消息条数: 2
  估算 token: 255
  第一条正文未被改写: True
  已裁剪最早的 2 条历史消息（1 轮）。system 提示词仍保留。
  保留的 user 正文: ['第2轮：上下文窗口是什么？', '第3轮：为什么要留着 system？', '第4轮：只根据最近的问题回答。']
最多 6 轮，且 token 预算 200:
  角色: ['system', 'user', 'assistant', 'user']
  丢掉的消息条数: 4
  估算 token: 178
  第一条正文未被改写: True
  已裁剪最早的 4 条历史消息（2 轮）。system 提示词仍保留。
最多 6 轮，且 token 预算 80:
  角色: ['system', 'user']
  丢掉的消息条数: 6
  估算 token: 94
  第一条正文未被改写: True
  已裁剪最早的 6 条历史消息（3 轮）。system 提示词仍保留。
  预算 80 仍放不下。剩下的是 system 和当前 user，估算 94。函数没有把这两条拆开。
最多 0 轮:
  角色: ['system', 'user']
  丢掉的消息条数: 6
  估算 token: 94
  第一条正文未被改写: True
  已裁剪最早的 6 条历史消息（3 轮）。system 提示词仍保留。
开头对不成轮次时不拆开。角色: ['system', 'assistant', 'user']
  丢掉的消息条数: 0
缺少 system 已被拦住: messages[0] 必须是 system，裁剪不会把第一条丢掉
传入的列表长度未变: True
返回的是新列表: True
本地校验通过
```

示例 B 在未设置 `LLM_API_KEY` 时退出码 0。标准错误为空。标准输出：

```text
配置：temperature=0.2，max_tokens=512
未读取到 LLM_API_KEY。下面是本地占位流式输出，没有调用真实接口。
—— 正常结束（本地占位，finish_reason=stop）——
助手：【本地占位回复，未调用真实接口】你刚才说的是：上下文窗口怎么裁？
跳过 choices 为空的分片: 1
遇到 content 为 None 的分片: 1
finish_reason: stop
当前角色: ['system', 'user', 'assistant']
保存的 assistant 以占位声明开头: True
—— 触顶截断（本地模拟 finish_reason=length，没有发起网络请求）——
助手：【本地占位回复，未调用真
跳过 choices 为空的分片: 1
遇到 content 为 None 的分片: 1
finish_reason: length
回复因达到 max_tokens 上限被截断
当前角色: ['system', 'user', 'assistant']
—— 只有空分片（本地构造，没有发起网络请求）——
助手：
跳过 choices 为空的分片: 1
遇到 content 为 None 的分片: 2
finish_reason: stop
这一轮没有可保存的正文，不追加 assistant。
当前角色: ['system', 'user']
消息条数未增加: True
—— 流中断（本地抛错，没有发起网络请求）——
助手：半句
流式输出中断：RuntimeError: 本地模拟：生成器中途抛出错误
中断后未追加 assistant。当前角色: ['system', 'user']
本地流式演示通过
```

另一次把 `LLM_API_KEY` 设成三个空格。脚本先去掉首尾空白，因此仍然走本地占位。退出码 0，标准输出与上面这一份相同，标准错误为空。没有发出网络请求。

把 `LLM_TEMPERATURE` 设成 `abc`。退出码 1，标准输出为空，标准错误：

```text
LLM_TEMPERATURE 必须是数字，收到的是 'abc'。
```

把 `LLM_TEMPERATURE` 设成 `0`、`LLM_MAX_TOKENS` 设成 `128`，并且不设置 `LLM_API_KEY`。退出码 0。标准输出的前两行是：

```text
配置：temperature=0.0，max_tokens=128
未读取到 LLM_API_KEY。下面是本地占位流式输出，没有调用真实接口。
```

可选的 `tiktoken` 对照，在系统自带的 `python3`（没有安装 `tiktoken`）上运行，退出码 0，标准输出：

```text
当前解释器没有 tiktoken。这是可选对照，不影响示例 A。
```

同一份脚本交给已经安装 `tiktoken` 0.14.0 的临时虚拟环境解释器。退出码 0，标准输出：

```text
tiktoken 0.14.0
chars  cl100k_base   o200k_base text
   18           22           12 你好，请用一句话解释什么是虚拟环境。
   61           12           12 Hello, explain what a virtual environment is in one sentence.
   62           18           18 def add(left: int, right: int) -> int:\n    return left + right
    5            1            1 Hello
    2            2            1 你好
   19            2            2 virtual environment
    4            7            3 虚拟环境
    1            2            2 龘
    1            4            4 𪚥
    1            2            1 😊
切分 cl100k_base '虚拟环境':
  '字节 e899'
  '字节 9a'
  '字节 e68b'
  '字节 9f'
  '环'
  '字节 e5a2'
  '字节 83'
切分 o200k_base '虚拟环境':
  '虚'
  '拟'
  '环境'
切分 cl100k_base 'virtual environment':
  'virtual'
  ' environment'
```

把示例 A 的 `estimate_tokens` 对第二节表格里的 10 条文本各算一次，标准输出是：

```text
36 你好，请用一句话解释什么是虚拟环境。
31 Hello, explain what a virtual environment is in one sentence.
31 def add(left: int, right: int) -> int:\n    return left + right
 3 Hello
 4 你好
10 virtual environment
 8 虚拟环境
 2 龘
 4 𪚥
 4 😊
```

这 10 个估算与第二节的表一致，前三句也与示例 A 印出的 36、31、31 一致。

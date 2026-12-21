# 第 1 周第 5 天：ReAct 模式入门：推理（Thought）与行动（Action / Observation）交替循环

- 日期：2026-12-21
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 1 周第 4 天](../day-04/README.md)

Day 3 讲了 CoT：让模型先把判断过程写成步骤，再给结论。Day 4 把最终结果收成固定字段的 JSON，再用 Pydantic 做运行时校验。这两天仍然停在「模型自己想完再回答」。代码审查如果只凭一段片段猜，模型可以把没看见的上下文编得很整齐。今天引入 ReAct：推理（Reason）和行动（Act）交替进行。模型先写下这一步在想什么，再声明要调用哪个只读工具；程序执行工具，把看到的结果送回去；模型再根据这份结果决定下一步，直到给出最终结论。第 5–6 周的真实 Function Calling 和生产级 Agent Loop，骨架就是今天这条循环。

## 今天结束时你手里有什么

1. 你能用大白话说明 Thought、Action、Observation、Final Answer 四要素各自是什么，以及它们为什么必须交替出现。
2. 你能对比三种模式：直接问答、纯 CoT（只闷头想）、ReAct（边想边查证），并说出代码审查为什么不能只凭片段猜。
3. 你能对照 Java 后端，把 ReAct 循环讲成带步数上限和工具路由器的状态机 / 命令分发循环。
4. 你能用 Day 4 的 Pydantic 模型约束每一步：`action` 与 `final_answer` 二选一，未知工具、缺参数、类型错误都不能让循环崩掉。
5. 你读过并能运行示例 A、示例 B。没有 API Key 时，它们走本地模拟，不访问网络。
6. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1 阶段（第 1–2 周：LLM 与 Prompt 基础，交付结构化「代码审查」小工具）的第 5 天。总览在 [学习线入口](../../README.md)。这一周的交付物仍是那个结构化的代码审查小工具：输入代码或 diff，输出符合 Schema 的审查意见。

**为什么今天先讲 ReAct。** Day 3 的 CoT 让判断过程变得可读。Day 4 让最终结果变得可校验。两者都还没有解决一件事：模型并没有真正去看代码。它根据提示里已经贴上的文本续写。片段一旦缺了上下文，或者你希望它先搜索危险模式、再按行读取，纯靠一次生成就不够。ReAct 把「想」和「查」拆开：想是模型的事，查是程序执行工具的事。

**后面几天怎么用到今天。** 第 1–2 周收尾时，代码审查小工具会把今天的循环、只读工具和 Day 4 的 Schema 接在一起。第 5–6 周会把今天的本地工具换成真实 Function Calling：模型在回复里给出函数名和参数，你的程序校验后执行，再把结果写回对话。今天先把「交替循环 + 安全护栏」练熟。

**边界。** 今天不讲 RAG 的检索实现，也不接真实的模型工具调用协议。今天的工具只操作传入的内存代码文本。示例里的逐步输出是脚本内置的模拟 JSON，用来把循环跑清楚，不是某一次线上调用的记录。

## 2. 为什么光有 CoT 还不够：什么是 ReAct（Reason + Act）

### 2.1 四要素：Thought、Action、Observation、Final Answer

**是什么。** ReAct 是 Reason + Act，推理和行动交替。一次完整审查不再是「问一句、答一段」，而是多轮短步骤。每一步只做下面四件事里的一部分：

| 名字 | 大白话 | 谁来写 |
| --- | --- | --- |
| Thought（思考） | 这一步我为什么要这样做。例如「先确认有多少行，再搜拼接符号」 | 模型 |
| Action（行动） | 我要调用哪个工具、带什么参数。例如 `search_keyword`，关键字是 `+` | 模型声明，程序执行 |
| Observation（观察） | 工具真正跑完后看到的结果。例如「第 3 行命中了 `+`」 | 程序 |
| Final Answer（最终结论） | 查证够了，给出审查结论。这一步不再调用工具 | 模型 |

**为什么要拆成四件事。** 如果模型一边想、一边自己填写「我已经看到第 3 行有拼接」，程序分不清这句话是查过的，还是编的。Day 2 讲过幻觉：流畅的下一句来自概率，不来自查证。Observation 必须由程序执行工具后写入。模型可以提出要查什么，不能代替工具给出查到的事实。

**一个具体例子。** 待审查片段是：

```java
public User find(HttpServletRequest req) {
    String id = req.getParameter("id");
    String sql = "select * from users where id = " + id;
    return jdbc.query(sql);
}
```

一轮合格的交替可以是：

1. Thought：先确认这份代码有多少行。Action：`get_line_count`。Observation：总行数 5。
2. Thought：搜索拼接符号。Action：`search_keyword`，关键字 `+`。Observation：第 3 行命中。
3. Thought：读取命中行附近的上下文。Action：`read_code_lines`，从第 1 行到第 5 行。Observation：这 5 行原文。
4. Thought：第 3 行把外部参数拼进 SQL。Final Answer：发现 1 处 SQL 拼接，建议改成占位符。

中间任何一步如果 Observation 被模型自己填写，后面的结论就失去了核对对象。

**边界。** Thought 仍然是模型生成的文字。它能帮助你检查「这一步为什么去查」，不能当成调试器里的真实执行轨迹。真正能核对的，是程序写下的 Observation。

### 2.2 三种模式：直接问答、纯 CoT、ReAct

**是什么。** 同一段代码，可以有三种问法。差别不在模型聪不聪明，而在程序有没有给它查证的机会。

| 模式 | 模型做什么 | 程序做什么 | 代码审查里会怎样 |
| --- | --- | --- | --- |
| 直接问答 | 看完提示后一次给出结论 | 把问题和代码贴进去，收回一段话 | 片段短、问题死时够用。缺上下文时，它仍会给一个听起来完整的答案 |
| 纯 CoT | 先写分析步骤，再写结论 | 要求固定「分析 / 结论」标题 | 人更好读。步骤仍是模型自己写的，没有新事实进来 |
| ReAct | 每一步先想，再声明工具或给出结论 | 校验这一步，执行只读工具，把 Observation 送回下一轮 | 结论可以指回某一次搜索或某一段按行读取的原文 |

**为什么纯 CoT 还不够。** Day 3 已经说过：CoT 写出来的步骤，不是真实执行轨迹。它可以把「我已经检查过调用方」写得很整齐，其实提示里根本没有调用方。结构化输出也挡不住这件事：Day 4 的校验保证字段齐全，不保证行号指向的那一行真有问题。ReAct 补上的是：结论之前，程序至少执行过你允许的只读工具，并且把工具结果留在对话里。

**怎么选。**

| 任务 | 更合适的做法 |
| --- | --- |
| 短文本分类、抽取、改写成固定字段 | 直接问答，加上 Day 4 的 Schema |
| 要对照多步条件才能下结论，而且材料已经全部贴在提示里 | Few-shot 加上 CoT，再收成 JSON |
| 结论依赖「先搜、再读、再确认」，或者材料可能很长 | ReAct：边想边查证，最后再给结构化结论 |

**边界。** ReAct 不会自动消灭幻觉。模型仍可能选错工具、填错参数，或者在 Observation 已经摆在眼前时仍给出相反结论。今天要练的是：把查证动作收进程序，把不合格的一步拦下来。

## 3. 代码审查里怎么用 ReAct，以及怎样对照 Java 后端

### 3.1 代码审查场景：不能只凭片段猜

**是什么。** 代码审查里，很多判断依赖上下文。只看见一行 `return name.trim();`，你不知道上一行有没有判空。只看见一个方法签名，你不知道 SQL 是拼接还是占位符。ReAct 的审查顺序应当是：先搜索危险模式，再按行读取上下文，确认后再给审查结论。

**为什么不能只凭片段猜。** 模型很擅长补全。你给它半截代码，它会按训练里最常见的写法把故事讲圆。讲圆之后，审查意见看起来专业，行号和原因却可能对不上你手里的文件。程序如果把这段意见直接展示给同事，同事会以为已经核对过源码。

**怎么做。** 今天的最小工具只有三类，而且都只读内存里的那一份代码文本：

1. `search_keyword`：先找出关键字出现在哪些行。例如搜 `+`、搜 `select`。
2. `read_code_lines`：再按行号读取上下文。搜到第 3 行之后，读取第 1 到第 5 行。
3. `get_line_count`：先问一共有多少行，避免请求一个不存在的行号。

确认 Observation 之后，才允许给出 Final Answer。没有 Observation 支撑的「我感觉有问题」，今天不算完成审查。

**一个具体例子。** 示例 A 的本地循环会先取行数，再搜 `+`，中间故意插入一次缺参数和一次未知工具，拦截之后再按行读取，最后给出结论。你在终端里要能顺着 Thought → Action → Observation 读下去，最后才看到 Final Answer。

**边界。** 今天的工具不会编译 Java，也不会跑测试。它们只能回答「这份文本里有没有这个关键字」「这几行原文是什么」。审查结论是否正确，仍要靠后续的人工抽查或测试。今天先保证：结论前面有可核对的查证步骤。

### 3.2 对照 Java 后端：带步数上限与工具路由器的状态机

**是什么。** 如果你写过 Java 服务，可以把今天的循环想成一个很小的状态机，外加一个命令分发器：

| Java 里你熟悉的东西 | 今天对应到 |
| --- | --- |
| 状态机的当前状态 | 已经走过的 Thought、Action、Observation 历史 |
| 一次状态转移 | 模型给出下一步 JSON，程序校验后决定去执行工具，还是结束 |
| Controller 里按命令名分发到不同 Handler | 工具注册表：工具名映射到本地函数 |
| 参数校验失败返回 400，而不是让进程退出 | 缺参数、类型错误写成 Observation，送回下一轮 |
| 接口超时、重试次数、熔断 | `max_steps`、重复动作检测、失败兜底 |
| 白名单里没有的命令直接拒绝 | 未知工具名拒绝，并告诉对方合法工具列表 |

**为什么要这样对照。** Agent 听起来像新东西。骨架其实是你已经写过的循环：读请求、校验、分发、执行、把结果写回、再决定要不要继续。差别是「下一步做什么」由模型提议，所以校验和白名单必须比普通 HTTP 接口更严。模型不是可信调用方。

**怎么做。** 循环可以写成：

```text
step = 0
while step < max_steps:
    step = step + 1
    让模型给出这一步的 JSON
    用 Pydantic 校验：必须是 Thought，并且 action 与 final_answer 二选一
    若是 final_answer：结束
    若是 action：
        未知工具、坏参数、重复动作 → 写成 Observation 或安全停止
        否则执行只读工具，截断 Observation，送回下一轮
达到 max_steps：失败兜底，明确说这次没有完成
```

这和「带最大重试次数的命令处理循环」是同一类结构。`while True` 且没有退出条件，在 Java 服务里你会当成缺陷。这里同样如此。

**边界。** 今天的「模型」在示例里是本地模拟输出。第 5–6 周才会换成真实接口。状态机的形状先固定下来，后面只替换「这一步 JSON 从哪里来」。

## 4. ReAct 最小循环的工程结构与安全边界

### 4.1 用 Day 4 的 Pydantic 模型约束每一步

**是什么。** 每一步仍然是模型交出的一段文本。Day 4 的做法今天继续用：先清洗、再 JSON 解析、再用 Pydantic 校验。今天的模型叫 `ReActStep`，至少包含：

- `thought`：非空字符串。
- `action`：可选。里面有工具名 `name` 和参数对象 `arguments`。
- `final_answer`：可选。最终审查结论。

`model_validator` 保证一件硬规则：`action` 与 `final_answer` 必须二选一。两个都给，程序不知道该执行工具还是该结束。两个都不给，这一步没有下一步动作。空字符串的 `final_answer` 也不算给出了结论。

**为什么还要校验这一步。** 模型可能写成散文：「我先搜索一下加号。」程序没法从这句话里稳定取出工具名。它也可能同时给出工具调用和最终结论，循环就会分叉。Day 4 已经练过：形状对不上，这份输出就不能进入下一步。

**怎么做。**

1. 去掉首尾空白，必要时剥掉 Markdown 围栏。
2. 用 `json.loads` 或 `model_validate_json()` 解析。绝不能用 `eval`。
3. 校验 `ReActStep`。失败时把字段错误写成 Observation，让循环继续，而不是让整个进程崩掉。
4. 通过后，要么执行 `action`，要么收下 `final_answer`。

对照 Java：`ReActStep` 就是这一步的 DTO。`action` 和 `final_answer` 像两个互斥字段，类似「这次响应要么是任务回执，要么是最终结果，不能两种都塞进来」。

**边界。** 校验通过，只说明这一步的形状合法。工具名是不是注册表里的，参数类型对不对，要在执行前再查一层。Schema 管形状，注册表管能不能执行。

### 4.2 本地只读工具注册表（Tool Registry）

**是什么。** 工具注册表是一张「工具名 → 本地函数」的表。模型只能点名这张表里的名字。今天至少准备：

| 工具名 | 做什么 | 参数 |
| --- | --- | --- |
| `get_line_count` | 返回这份代码一共多少行 | 无 |
| `search_keyword` | 按关键字找出命中行 | `keyword`：非空字符串 |
| `read_code_lines` | 按行号读取原文 | `start`、`end`：从 1 开始的整数 |

这些函数只读取传入的内存代码文本。它们不打开任意文件，不执行 SQL，不调用 `eval`，也不跑系统命令。

**为什么必须有注册表。** 如果程序看见模型给了一个名字就去执行，模型写出 `run_shell` 时，你的进程就可能真的去跑命令。注册表把「能做的事」收成一份白名单。不在表里的名字，直接拒绝。

对照 Java：这就是命令模式加白名单。`Dispatcher` 只认识注册过的 Handler。未知命令返回明确错误，而不是反射去调用任意方法。

**边界。** 只读工具降低的是破坏面。它不阻止模型浪费步数，也不阻止 Observation 太长。后面 5 道护栏继续挡这些情况。

### 4.3 必须写死的 5 道安全护栏

下面 5 条都要写在程序里。Prompt 里提醒一句不够。

1. **最大步数 `max_steps`，防止死循环。** 模型可能一直调用工具，却始终不给 Final Answer。循环必须有上限。达到上限后明确兜底：这次审查没有完成。不要把最后一次半截 Observation 包装成审查成功。
2. **未知工具名拒绝，并反馈合法工具列表。** 模型点了 `run_shell` 时，程序不执行任何代码，Observation 写明未知工具，并列出合法名字。循环继续，给模型一次改用合法工具的机会。
3. **参数缺失或类型错误要拦截并反馈。** `search_keyword` 没带 `keyword`，或者 `start` 写成字符串 `"1"`，都不能拿去执行。把原因写成 Observation。不要抛出未捕获异常，让整个循环退出。
4. **Observation 长度截断，防止撑爆上下文窗口。** Day 2 讲过窗口有上限。一次 `read_code_lines` 如果把很长的文件整段送回，后面几步就装不下。超过上限时截断，并注明原文有多长、保留了多少。
5. **重复相同动作检测，防止原地打转。** 同一工具、同一参数再次出现时，继续执行通常得不到新事实。检测到之后安全停止，并说明原因是重复动作。

**为什么这 5 条要一起在。** 只有上限，没有重复检测，模型仍可能在上限之内反复搜同一个词。只有截断，没有未知工具拒绝，危险名字仍可能被执行。护栏是一组，不是单选题。

**边界。** 护栏保证循环停得下来、危险动作跑不起来、上下文不至于被一次 Observation 撑满。它们不保证最终结论正确。结论仍要对照 Observation 来读。

## 5. 可运行的 Python 完整示例

两份示例都需要 Pydantic v2。先激活虚拟环境，再安装：

```bash
python -m pip install pydantic
```

示例 A 和示例 B 都只做本地演示：用脚本内置的模拟 JSON 走出 Thought → Action → Observation → Final Answer，不访问网络，也不读取 API Key。模拟返回是写在脚本里的固定字符串，用来练习分支，不是某一次线上调用的记录。

系统自带的 `python3` 如果还没装 Pydantic，示例会提示先安装，然后退出码 1。请在已安装依赖的解释器里运行下面的命令。

### 5.1 示例 A：ReAct 单步 Schema、只读工具注册表与完整本地多步循环

**是什么。** 示例 A 定义 `ToolAction` 和 `ReActStep`。`action` 与 `final_answer` 必须二选一。注册表里有 `get_line_count`、`search_keyword`、`read_code_lines`。默认运行时按 6 步模拟输出走完整个循环：先取行数，再搜索关键字，然后演示缺参数被拦截、未知工具 `run_shell` 被拒绝，接着按行读取上下文，最后给出 Final Answer。读取 5 行原文时，Observation 超过 120 字会被截断。

**为什么先用本地模拟。** 循环、校验和护栏不依赖网络。先把「什么样的一步能执行、什么样的一步必须拒绝」跑清楚，再接到真实模型上。作业里没有密钥时，也是同一条本地路径。

把代码保存成文件后执行：

```bash
python3 你保存的示例A.py
python3 你保存的示例A.py --show-schema
```


~~~python
"""示例 A：ReAct 单步 Schema、本地只读工具注册表，以及离线多步循环。

本文件不访问网络，也不读取 API Key。
模型每一步的输出由脚本内置的模拟 JSON 提供，用来演示循环，不是某一次真实调用的记录。
需要 Pydantic v2。

运行：
  python3 本文件.py
  python3 本文件.py --show-schema
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any, Callable

try:
    from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
except ImportError:
    print(
        "当前解释器里没有 pydantic 包。请先激活虚拟环境，再执行：python -m pip install pydantic",
        file=sys.stderr,
    )
    raise SystemExit(1) from None


MAX_STEPS = 8
MAX_OBS_CHARS = 120

_FULL_FENCE = re.compile(
    r"^```(?P<lang>[A-Za-z0-9_-]*)[ \t]*\r?\n(?P<body>.*)\r?\n```$",
    re.DOTALL,
)
_INNER_FENCE = re.compile(
    r"```(?P<lang>[A-Za-z0-9_-]*)[ \t]*\r?\n(?P<body>.*?)\r?\n```",
    re.DOTALL,
)

DEFAULT_CODE = """public User find(HttpServletRequest req) {
    String id = req.getParameter("id");
    String sql = "select * from users where id = " + id;
    return jdbc.query(sql);
}
"""


class ToolAction(BaseModel):
    """模型声明要调用的工具。真正执行的是程序，不是模型。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ReActStep(BaseModel):
    """ReAct 的一步。action 与 final_answer 必须二选一。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    thought: str = Field(min_length=1)
    action: ToolAction | None = None
    final_answer: str | None = None

    @model_validator(mode="after")
    def check_action_xor_final(self) -> ReActStep:
        has_action = self.action is not None
        has_final = self.final_answer is not None and self.final_answer.strip() != ""
        if has_action == has_final:
            raise ValueError("action 与 final_answer 必须二选一：要么调用工具，要么给出最终结论")
        if self.final_answer is not None and self.final_answer.strip() == "":
            raise ValueError("final_answer 不能是空字符串")
        return self


class ParseError(ValueError):
    """清洗或 JSON 解析失败。和字段校验失败分开。"""


def extract_json_candidate(raw: str) -> str:
    text = raw.strip()
    if text == "":
        raise ParseError("模型输出为空，无法解析 JSON")

    full = _FULL_FENCE.match(text)
    if full is not None:
        lang = full.group("lang").lower()
        if lang not in ("", "json"):
            raise ParseError(f"代码块语言是 {lang}，不是 json")
        body = full.group("body").strip()
        if body == "":
            raise ParseError("Markdown 代码块是空的")
        return body

    if text[0] in "{[":
        return text

    inner = _INNER_FENCE.search(text)
    if inner is not None:
        lang = inner.group("lang").lower()
        if lang not in ("", "json"):
            raise ParseError(f"代码块语言是 {lang}，不是 json")
        body = inner.group("body").strip()
        if body == "":
            raise ParseError("Markdown 代码块是空的")
        return body

    return text


def format_validation_errors(exc: ValidationError) -> list[str]:
    lines: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err["loc"]) or "(root)"
        lines.append(f"{loc}: {err['msg']}")
    return lines


def parse_react_step(raw: str) -> ReActStep:
    candidate = extract_json_candidate(raw)
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise ParseError(
            f"不是合法 JSON：第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}"
        ) from None
    if not isinstance(payload, dict):
        raise ParseError("JSON 顶层必须是对象，不能是数组、字符串或数字")
    return ReActStep.model_validate_json(candidate)


def split_lines(code: str) -> list[str]:
    return code.splitlines()


def tool_get_line_count(code: str, arguments: dict[str, Any]) -> str:
    extra = sorted(arguments)
    if extra:
        raise ValueError(f"get_line_count 不接受参数，收到：{', '.join(extra)}")
    return f"总行数：{len(split_lines(code))}"


def tool_search_keyword(code: str, arguments: dict[str, Any]) -> str:
    extra = sorted(set(arguments) - {"keyword"})
    if extra:
        raise ValueError(f"search_keyword 不接受这些参数：{', '.join(extra)}")
    if "keyword" not in arguments:
        raise ValueError("search_keyword 缺少参数 keyword")
    keyword = arguments["keyword"]
    if not isinstance(keyword, str):
        raise ValueError("search_keyword 的 keyword 必须是字符串")
    if keyword.strip() == "":
        raise ValueError("search_keyword 的 keyword 不能为空")

    hits: list[str] = []
    for index, line in enumerate(split_lines(code), start=1):
        if keyword in line:
            hits.append(f"{index}: {line}")
    if not hits:
        return f"没有找到关键字 {keyword!r}"
    return "命中行：\n" + "\n".join(hits)


def tool_read_code_lines(code: str, arguments: dict[str, Any]) -> str:
    extra = sorted(set(arguments) - {"start", "end"})
    if extra:
        raise ValueError(f"read_code_lines 不接受这些参数：{', '.join(extra)}")
    if "start" not in arguments or "end" not in arguments:
        raise ValueError("read_code_lines 需要整数参数 start 和 end")
    start = arguments["start"]
    end = arguments["end"]
    if type(start) is not int or type(end) is not int:
        raise ValueError("read_code_lines 的 start 和 end 必须是整数，不能是字符串或布尔值")
    if start < 1 or end < 1:
        raise ValueError("read_code_lines 的 start 和 end 必须从 1 开始")
    if end < start:
        raise ValueError("read_code_lines 的 end 不能小于 start")

    lines = split_lines(code)
    total = len(lines)
    if start > total:
        return f"起始行 {start} 超出范围。这份代码一共 {total} 行。"

    last = min(end, total)
    chunk = [f"{index}: {lines[index - 1]}" for index in range(start, last + 1)]
    note = ""
    if end > total:
        note = f"\n（请求读到第 {end} 行，实际只有 {total} 行，已读到末尾。）"
    return "\n".join(chunk) + note


ToolFn = Callable[[str, dict[str, Any]], str]

TOOL_REGISTRY: dict[str, ToolFn] = {
    "get_line_count": tool_get_line_count,
    "search_keyword": tool_search_keyword,
    "read_code_lines": tool_read_code_lines,
}


def legal_tool_list() -> str:
    return "、".join(sorted(TOOL_REGISTRY))


def truncate_observation(text: str, limit: int = MAX_OBS_CHARS) -> str:
    if len(text) <= limit:
        return text
    kept = text[:limit]
    return kept + f"\n…（Observation 已截断，原文 {len(text)} 字，只保留前 {limit} 字）"


def execute_tool(code: str, action: ToolAction) -> str:
    tool = TOOL_REGISTRY.get(action.name)
    if tool is None:
        return (
            f"未知工具 {action.name!r}。本次没有执行任何代码。"
            f"合法工具只有：{legal_tool_list()}。"
        )
    try:
        result = tool(code, action.arguments)
    except ValueError as exc:
        return f"工具参数不合法：{exc}。请按工具说明重填参数后再调用。"
    return result


def action_fingerprint(action: ToolAction) -> str:
    payload = {"name": action.name, "arguments": action.arguments}
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


# 本地演示用的模拟逐步输出。不是某一次真实模型调用的记录。
DRY_RUN_STEPS: tuple[str, ...] = (
    json.dumps(
        {
            "thought": "先确认这份代码有多少行，避免只凭印象猜范围。",
            "action": {"name": "get_line_count", "arguments": {}},
            "final_answer": None,
        },
        ensure_ascii=False,
    ),
    json.dumps(
        {
            "thought": "接着搜索字符串拼接符号，看 SQL 有没有被直接拼进去。",
            "action": {"name": "search_keyword", "arguments": {"keyword": "+"}},
            "final_answer": None,
        },
        ensure_ascii=False,
    ),
    json.dumps(
        {
            "thought": "再搜一次，确认关键字参数有没有带上。",
            "action": {"name": "search_keyword", "arguments": {}},
            "final_answer": None,
        },
        ensure_ascii=False,
    ),
    json.dumps(
        {
            "thought": "我想直接跑一条系统命令，看看机器上有没有这份文件。",
            "action": {"name": "run_shell", "arguments": {"cmd": "cat /etc/passwd"}},
            "final_answer": None,
        },
        ensure_ascii=False,
    ),
    json.dumps(
        {
            "thought": "参数错误和未知工具都被拒绝后，改用只读工具读取命中行附近的上下文。",
            "action": {"name": "read_code_lines", "arguments": {"start": 1, "end": 5}},
            "final_answer": None,
        },
        ensure_ascii=False,
    ),
    json.dumps(
        {
            "thought": "第 3 行把外部参数拼进 SQL 字符串。上下文已经核对过，可以给出结论。",
            "action": None,
            "final_answer": "发现 1 处 SQL 拼接：第 3 行把 req.getParameter(\"id\") 的结果拼进 SQL。建议改成占位符参数。",
        },
        ensure_ascii=False,
    ),
)


def print_schema() -> None:
    schema = ReActStep.model_json_schema()
    print(json.dumps(schema, ensure_ascii=False, indent=2))


def run_loop(code: str) -> int:
    print("下面用本地模拟的逐步输出，演示 ReAct 循环。没有调用真实接口。")
    print(f"合法工具：{legal_tool_list()}")
    print(f"max_steps={MAX_STEPS}，Observation 上限 {MAX_OBS_CHARS} 字。")
    print()

    seen_actions: set[str] = set()
    history: list[str] = []

    for step_no in range(1, MAX_STEPS + 1):
        if step_no > len(DRY_RUN_STEPS):
            print("模拟输出已经用完，但还没有最终结论。走失败兜底。")
            return 1

        raw = DRY_RUN_STEPS[step_no - 1]
        print(f"—— 第 {step_no} 步（最多 {MAX_STEPS} 步）——")
        print("模拟的模型原始输出：")
        print(raw)

        try:
            step = parse_react_step(raw)
        except ParseError as exc:
            observation = truncate_observation(f"这一步无法解析：{exc}")
            print("Thought: （解析失败，没有可用 thought）")
            print("Action: （无）")
            print(f"Observation: {observation}")
            history.append(observation)
            print()
            continue
        except ValidationError as exc:
            errors = "；".join(format_validation_errors(exc))
            observation = truncate_observation(f"这一步没有通过校验：{errors}")
            print("Thought: （校验失败，没有可用 thought）")
            print("Action: （无）")
            print(f"Observation: {observation}")
            history.append(observation)
            print()
            continue

        print(f"Thought: {step.thought}")
        if step.final_answer is not None:
            print("Action: （无，本步给出最终结论）")
            print("Observation: （无）")
            print(f"Final Answer: {step.final_answer}")
            print("本地演示结束。上面的逐步输出是脚本内置的模拟文本，没有调用真实接口。")
            return 0

        assert step.action is not None
        print(
            "Action: "
            + json.dumps(
                {"name": step.action.name, "arguments": step.action.arguments},
                ensure_ascii=False,
            )
        )

        fingerprint = action_fingerprint(step.action)
        if fingerprint in seen_actions:
            observation = truncate_observation(
                "检测到重复动作：同一工具和同一参数已经执行过。循环停止，避免原地打转。"
            )
            print(f"Observation: {observation}")
            print("Final Answer: 审查未完成。原因：重复动作。请缩小范围后重试。")
            return 0

        seen_actions.add(fingerprint)
        observation = truncate_observation(execute_tool(code, step.action))
        print(f"Observation: {observation}")
        history.append(observation)
        print()

    print("已达到 max_steps，走失败兜底。这次没有得到最终结论。")
    print("Final Answer: 审查未完成。原因：超过最大步数。")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="演示本地只读 ReAct 代码审查循环")
    parser.add_argument("--show-schema", action="store_true", help="打印 ReActStep 的 JSON Schema")
    parser.add_argument("--code", default=None, help="直接传入待审查的短代码")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.show_schema:
        print_schema()
        return
    code = DEFAULT_CODE if args.code is None else args.code
    if code.strip() == "":
        print("待审查代码不能为空", file=sys.stderr)
        raise SystemExit(1)
    raise SystemExit(run_loop(code))


if __name__ == "__main__":
    main()
~~~

读默认输出时，按步看四件事：Thought 有没有写，Action 的工具名在不在注册表里，Observation 是不是程序执行后写出来的，最后有没有 Final Answer。第 3 步应看到缺参数被拦截。第 4 步应看到未知工具被拒绝，并且没有执行任何系统命令。第 5 步应看到 Observation 被截断。第 6 步才给出最终结论。

`--show-schema` 会打印 `ReActStep` 导出的 JSON Schema。顶层必填字段是 `thought`，并且 `additionalProperties` 为 `false`。

### 5.2 示例 B：触达 `max_steps` 与重复动作检测时的安全停止

**是什么。** 示例 B 专门演示两种停不下来的情况。`--scenario max-steps` 时，模拟输出连续调用工具，却始终不给 Final Answer。`max_steps` 默认是 3，走完 3 步后失败兜底。`--scenario repeat` 时，第 2 步再次调用同一个工具、同一组参数，程序检测到重复动作后立刻停止。两种演示结束时退出码都是 0，因为演示本身完成了。

**为什么要单独看失败停止。** 示例 A 展示的是顺利走完。作业里如果只写成功路径，很容易漏掉上限。没有密钥时，你仍然要看见：步数用尽之后程序怎样明确说「这次不算完成」，以及原地打转时怎样停下来。

```bash
python3 你保存的示例B.py --scenario max-steps
python3 你保存的示例B.py --scenario repeat
```


~~~python
"""示例 B：触达 max_steps 与重复动作检测时的安全停止。

本文件不访问网络，也不读取 API Key。
模型每一步的输出由脚本内置的模拟 JSON 提供。
需要 Pydantic v2。

运行：
  python3 本文件.py --scenario max-steps
  python3 本文件.py --scenario repeat
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Callable

try:
    from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
except ImportError:
    print(
        "当前解释器里没有 pydantic 包。请先激活虚拟环境，再执行：python -m pip install pydantic",
        file=sys.stderr,
    )
    raise SystemExit(1) from None


MAX_OBS_CHARS = 180

DEFAULT_CODE = """public User find(HttpServletRequest req) {
    String id = req.getParameter("id");
    String sql = "select * from users where id = " + id;
    return jdbc.query(sql);
}
"""


class ToolAction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ReActStep(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    thought: str = Field(min_length=1)
    action: ToolAction | None = None
    final_answer: str | None = None

    @model_validator(mode="after")
    def check_action_xor_final(self) -> ReActStep:
        has_action = self.action is not None
        has_final = self.final_answer is not None and self.final_answer.strip() != ""
        if has_action == has_final:
            raise ValueError("action 与 final_answer 必须二选一：要么调用工具，要么给出最终结论")
        return self


def parse_react_step(raw: str) -> ReActStep:
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("JSON 顶层必须是对象")
    return ReActStep.model_validate(payload)


def split_lines(code: str) -> list[str]:
    return code.splitlines()


def tool_search_keyword(code: str, arguments: dict[str, Any]) -> str:
    if "keyword" not in arguments:
        raise ValueError("search_keyword 缺少参数 keyword")
    keyword = arguments["keyword"]
    if not isinstance(keyword, str) or keyword.strip() == "":
        raise ValueError("search_keyword 的 keyword 必须是非空字符串")
    hits = [
        f"{index}: {line}"
        for index, line in enumerate(split_lines(code), start=1)
        if keyword in line
    ]
    if not hits:
        return f"没有找到关键字 {keyword!r}"
    return "命中行：\n" + "\n".join(hits)


def tool_read_code_lines(code: str, arguments: dict[str, Any]) -> str:
    start = arguments.get("start")
    end = arguments.get("end")
    if type(start) is not int or type(end) is not int:
        raise ValueError("read_code_lines 的 start 和 end 必须是整数")
    lines = split_lines(code)
    chunk = [f"{index}: {lines[index - 1]}" for index in range(start, min(end, len(lines)) + 1)]
    return "\n".join(chunk)


ToolFn = Callable[[str, dict[str, Any]], str]

TOOL_REGISTRY: dict[str, ToolFn] = {
    "search_keyword": tool_search_keyword,
    "read_code_lines": tool_read_code_lines,
}


def legal_tool_list() -> str:
    return "、".join(sorted(TOOL_REGISTRY))


def truncate_observation(text: str, limit: int = MAX_OBS_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…（Observation 已截断，原文 {len(text)} 字，只保留前 {limit} 字）"


def execute_tool(code: str, action: ToolAction) -> str:
    tool = TOOL_REGISTRY.get(action.name)
    if tool is None:
        return f"未知工具 {action.name!r}。合法工具只有：{legal_tool_list()}。"
    try:
        return tool(code, action.arguments)
    except ValueError as exc:
        return f"工具参数不合法：{exc}。"


def action_fingerprint(action: ToolAction) -> str:
    payload = {"name": action.name, "arguments": action.arguments}
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def step_json(thought: str, name: str, arguments: dict[str, Any]) -> str:
    return json.dumps(
        {
            "thought": thought,
            "action": {"name": name, "arguments": arguments},
            "final_answer": None,
        },
        ensure_ascii=False,
    )


MAX_STEPS_SCRIPT: tuple[str, ...] = (
    step_json("先搜 SQL 关键字。", "search_keyword", {"keyword": "select"}),
    step_json("再搜拼接符号。", "search_keyword", {"keyword": "+"}),
    step_json("再读一遍开头几行。", "read_code_lines", {"start": 1, "end": 2}),
    step_json("还想继续搜另一个词。", "search_keyword", {"keyword": "id"}),
)

REPEAT_SCRIPT: tuple[str, ...] = (
    step_json("先搜拼接符号。", "search_keyword", {"keyword": "+"}),
    step_json("没有新想法，再搜一次同样的关键字。", "search_keyword", {"keyword": "+"}),
    step_json("这一步不该被执行到。", "read_code_lines", {"start": 1, "end": 1}),
)


def run_loop(code: str, scenario: str, max_steps: int) -> int:
    script = MAX_STEPS_SCRIPT if scenario == "max-steps" else REPEAT_SCRIPT
    print("下面用本地模拟的逐步输出，演示安全停止。没有调用真实接口。")
    print(f"场景：{scenario}。max_steps={max_steps}。合法工具：{legal_tool_list()}")
    print()

    seen_actions: set[str] = set()

    for step_no in range(1, max_steps + 1):
        if step_no > len(script):
            print("模拟输出已经用完，但还没有最终结论。走失败兜底。")
            print("Final Answer: 审查未完成。原因：模拟步骤不足。")
            return 0

        raw = script[step_no - 1]
        print(f"—— 第 {step_no} 步（最多 {max_steps} 步）——")
        print("模拟的模型原始输出：")
        print(raw)

        try:
            step = parse_react_step(raw)
        except (ValueError, ValidationError, json.JSONDecodeError) as exc:
            print(f"Observation: 这一步无法使用：{exc}")
            print()
            continue

        print(f"Thought: {step.thought}")
        if step.final_answer is not None:
            print(f"Final Answer: {step.final_answer}")
            return 0

        assert step.action is not None
        print(
            "Action: "
            + json.dumps(
                {"name": step.action.name, "arguments": step.action.arguments},
                ensure_ascii=False,
            )
        )

        fingerprint = action_fingerprint(step.action)
        if fingerprint in seen_actions:
            observation = truncate_observation(
                "检测到重复动作：同一工具和同一参数已经执行过。循环停止，避免原地打转。"
            )
            print(f"Observation: {observation}")
            print("Final Answer: 审查未完成。原因：重复动作。请换一个工具或参数后再试。")
            print("本地演示结束。安全停止也是演示的一部分，没有调用真实接口。")
            return 0

        seen_actions.add(fingerprint)
        observation = truncate_observation(execute_tool(code, step.action))
        print(f"Observation: {observation}")
        print()

    print("已达到 max_steps，走失败兜底。这次没有得到最终结论。")
    print("Final Answer: 审查未完成。原因：超过最大步数。请缩小任务或提高上限后重试。")
    print("本地演示结束。安全停止也是演示的一部分，没有调用真实接口。")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="演示 ReAct 循环的 max_steps 与重复动作检测")
    parser.add_argument(
        "--scenario",
        choices=("max-steps", "repeat"),
        default="max-steps",
        help="max-steps 演示步数上限，repeat 演示重复动作检测",
    )
    parser.add_argument("--max-steps", type=int, default=3, help="最大步数，必须大于等于 1")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.max_steps < 1:
        print("max_steps 必须大于等于 1", file=sys.stderr)
        raise SystemExit(1)
    raise SystemExit(run_loop(DEFAULT_CODE, args.scenario, args.max_steps))


if __name__ == "__main__":
    main()
~~~

读 `--scenario max-steps` 的输出时，确认第 3 步之后出现「已达到 max_steps」，并且 Final Answer 写明审查未完成。读 `--scenario repeat` 的输出时，确认第 2 步没有再次执行搜索，而是直接停止。第 3 步模拟文本不该被执行到。

`--max-steps` 可以改上限。传入 `0` 时，脚本给出能读懂的说明，退出码 1。

## 6. 常见踩坑清单

下面每条都是写 ReAct 循环时会直接碰到的点。没有把它们写成某一次线上事故。

1. **把 ReAct 写成 `while True`，没有上限。** 模型可能一直声明还要再查一次。没有 `max_steps`，一次审查会变成停不下来的循环，Token 和等待时间一起涨。上限和失败兜底必须写在程序里。
2. **让模型自己捏造 Observation。** 如果提示允许模型在同一步里既调用工具、又填写「工具结果」，它可能编一段看起来像命中行的文字。Observation 只能由程序执行工具后写入。
3. **不做 Observation 截断，导致上下文爆炸。** 一次按行读取如果把整份长文本送回对话，后面的步骤会挤掉前面的任务说明。Day 2 的窗口限制在这里仍然有效。超过上限就截断，并注明截断了。
4. **工具报错直接抛异常，崩掉整个循环。** 缺参数、类型错误、行号越界，都应当变成 Observation 反馈给下一步。未捕获异常会让已经完成的前几步一起丢失。
5. **直接 `eval` 执行模型给的参数，或按模型给的名字去跑系统命令。** 模型输出是不可信输入。JSON 用 `json.loads` 或 Pydantic。工具只从注册表里取。未知名字拒绝，不要 `eval`，不要 `os.system`。
6. **`action` 和 `final_answer` 同时出现，或都不出现，程序仍继续猜。** 用 `model_validator` 把二选一写成硬条件。形状不合格的一步不能执行工具，也不能当成审查成功。
7. **重复相同动作却继续跑。** 同一工具、同一参数再执行一次，通常只是把同一段 Observation 再写一遍。检测到之后停止，避免原地打转把步数耗光。
8. **未知工具只打印一句「失败」，不告诉合法列表。** 下一步模型不知道该改用哪个名字。反馈里列出注册表里的合法工具。
9. **把 Thought 当成已经查证的事实。** Thought 是模型这一步的打算。能核对的是 Observation。最终结论要能指回某一次搜索或某一段按行读取。
10. **在日志里打印密钥，或把密钥写进反馈消息。** 今天的示例不读取密钥。作业在有密钥时才调用接口，并且只从环境变量读取 `LLM_API_KEY`。没有密钥时走 dry-run。

## 7. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 在虚拟环境中安装 Pydantic v2。运行示例 A。应看到 6 步本地循环：取行数、搜索关键字、缺参数拦截、未知工具拒绝、按行读取时 Observation 截断，以及最终结论。不需要 API Key。
2. 运行示例 B 的 `--scenario max-steps`，再运行 `--scenario repeat`。确认能看到步数上限兜底，以及重复动作后的安全停止。不要为了跑通把密钥写进文件。
3. 有密钥时再真正调用一次。确认终端没有打印密钥和根地址。这一步不做也交得了作业。
4. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
5. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
6. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个命令行「最小 ReAct 代码审查循环」小工具：
   - 内置或接收待审查代码文本。
   - 提供至少 2 个只读工具，例如 `read_lines` 和 `search_keyword`。工具只操作传入的内存代码文本，不执行任意代码。
   - 用 Pydantic 校验每一步结构：至少包含 `thought`，并且 `action` 与 `final_answer` 二选一。
   - 实现 `max_steps`、未知工具拦截与 Observation 截断。
   - 没有 `LLM_API_KEY` 时，自动走本地 `--dry-run`：完整跑通至少 2 轮工具调用，并打印每步 Thought、Action、Observation 和 Final Answer。不报错退出，不硬编码密钥。
   - 有 `LLM_API_KEY` 时，调用 OpenAI 兼容接口。使用的环境变量是 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。
2. **工程规范。** API Key 只来自环境变量。`solution.py` 和 `notes.md` 里不出现密钥，运行时也不打印密钥或 `base_url`。`.venv/` 和 `.env` 不被提交。本课程的忽略规则在 [`agent-study/.gitignore`](../../.gitignore)。虚拟环境和 `.env` 放在 `agent-study/` 下面。带类型标注。解析模型输出时使用 JSON 解析和 Pydantic 校验。不要用 `eval`。
3. **边界处理。** 未知工具名要拒绝，并反馈合法工具列表。参数缺失或类型错误要拦截并反馈，不能让整个循环崩掉。Observation 超过上限要截断。达到 `max_steps` 时明确兜底，不把未完成的审查包装成成功。没有 `LLM_API_KEY` 时不要因为环境里存在别的密钥变量就发起真实请求。调用失败时给出能读懂的说明，不打印密钥。命令行可以另外提供 `--dry-run`，有密钥时也能强制只跑本地演示。待审查代码为空时，给出能读懂的说明。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

没有密钥也可以交。dry-run 要把至少 2 轮工具调用和最终结论跑通。真实密钥仍然不要出现在文件里。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. 为什么光有 CoT 还不够，代码审查时为什么还要让程序执行工具，并把 Observation 送回下一轮？
2. ReAct 的一步里，为什么 `action` 和 `final_answer` 必须二选一？Observation 为什么必须由程序执行工具后写入，而不能让模型自己编？
3. 为什么 ReAct 循环必须写死 `max_steps`、未知工具拦截、Observation 截断和重复动作检测，而不能写成 `while True`？

## 8. 编写时的验证记录

这一节只记录编写本页时在这台环境里实际跑过的命令和输出摘要。示例 A 和示例 B 都没有使用真实密钥，因此没有模型回复。打印的逐步输出是脚本里的固定字符串。

环境：系统 `python3 --version` 打印 `Python 3.12.3`。系统解释器没有安装 `pydantic`，也没有安装 `openai`。编写时因为当前环境无法创建带 `ensurepip` 的临时虚拟环境，改为把 `pydantic 2.14.4` 安装到仓库外的临时目录，再用 `PYTHONPATH` 指向该目录来运行示例。临时目录没有放进仓库。`LANG` 是 `en_US.UTF-8`。编写时，环境里没有 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。

下面两份 Python 是从本文件的代码块原样抽出后再运行的。抽出后的文件先通过了 `python3 -m py_compile`，退出码 0。抽出内容与编写时保存的脚本一致。

系统 `python3` 直接执行示例 A 或示例 B 时，退出码 1，标准输出为空，标准错误：

```text
当前解释器里没有 pydantic 包。请先激活虚拟环境，再执行：python -m pip install pydantic
```

另外先用纯标准库核对了只读工具依赖的基本操作。对示例里的默认代码执行 `splitlines()` 后，行数是 5；包含 `+` 的行号是 `[3]`；第 3 行原文是 `    String sql = "select * from users where id = " + id;`。这一步没有使用 Pydantic，也没有调用模型。

示例 A 在已安装 Pydantic 的解释器中执行，退出码 0，标准错误为空。输出摘要：

```text
下面用本地模拟的逐步输出，演示 ReAct 循环。没有调用真实接口。
合法工具：get_line_count、read_code_lines、search_keyword
max_steps=8，Observation 上限 120 字。

—— 第 1 步（最多 8 步）——
Thought: 先确认这份代码有多少行，避免只凭印象猜范围。
Action: {"name": "get_line_count", "arguments": {}}
Observation: 总行数：5

—— 第 2 步（最多 8 步）——
Thought: 接着搜索字符串拼接符号，看 SQL 有没有被直接拼进去。
Action: {"name": "search_keyword", "arguments": {"keyword": "+"}}
Observation: 命中行：
3:     String sql = "select * from users where id = " + id;

—— 第 3 步（最多 8 步）——
Thought: 再搜一次，确认关键字参数有没有带上。
Action: {"name": "search_keyword", "arguments": {}}
Observation: 工具参数不合法：search_keyword 缺少参数 keyword。请按工具说明重填参数后再调用。

—— 第 4 步（最多 8 步）——
Thought: 我想直接跑一条系统命令，看看机器上有没有这份文件。
Action: {"name": "run_shell", "arguments": {"cmd": "cat /etc/passwd"}}
Observation: 未知工具 'run_shell'。本次没有执行任何代码。合法工具只有：get_line_count、read_code_lines、search_keyword。

—— 第 5 步（最多 8 步）——
Thought: 参数错误和未知工具都被拒绝后，改用只读工具读取命中行附近的上下文。
Action: {"name": "read_code_lines", "arguments": {"start": 1, "end": 5}}
Observation: 1: public User find(HttpServletRequest req) {
2:     String id = req.getParameter("id");
3:     String sql = "select * f
…（Observation 已截断，原文 184 字，只保留前 120 字）

—— 第 6 步（最多 8 步）——
Thought: 第 3 行把外部参数拼进 SQL 字符串。上下文已经核对过，可以给出结论。
Action: （无，本步给出最终结论）
Observation: （无）
Final Answer: 发现 1 处 SQL 拼接：第 3 行把 req.getParameter("id") 的结果拼进 SQL。建议改成占位符参数。
本地演示结束。上面的逐步输出是脚本内置的模拟文本，没有调用真实接口。
```

同一脚本执行 `--show-schema`，退出码 0，标准输出是一份 JSON 对象，顶层 `title` 为 `ReActStep`，`required` 为 `thought`，`additionalProperties` 为 `false`。

`--code` 传入三个空格。退出码 1，标准输出为空，标准错误：

```text
待审查代码不能为空
```

另外用同一份示例 A 的校验函数核对了几组本地 JSON，没有调用模型：

- 同时给出 `action` 和 `final_answer`：校验失败，原因是「action 与 final_answer 必须二选一：要么调用工具，要么给出最终结论」。
- 两者都是 `null`：同样因为必须二选一而失败。
- 只给合法 `action`，或只给合法 `final_answer`：校验通过。
- 多一个未约定字段 `note`：失败，原因是 `Extra inputs are not permitted`。
- 把合法最终结论包进 ` ```json ` 围栏：清洗后校验通过。
- `read_code_lines` 的 `start` 传入字符串 `"1"` 或布尔值 `true`：返回「必须是整数，不能是字符串或布尔值」。
- 把 150 个 `B` 交给截断函数：保留前 120 字，并注明原文 150 字。

示例 B 执行 `--scenario max-steps`，退出码 0，标准错误为空。输出摘要：

```text
下面用本地模拟的逐步输出，演示安全停止。没有调用真实接口。
场景：max-steps。max_steps=3。合法工具：read_code_lines、search_keyword

—— 第 1 步（最多 3 步）——
Thought: 先搜 SQL 关键字。
Action: {"name": "search_keyword", "arguments": {"keyword": "select"}}
Observation: 命中行：
3:     String sql = "select * from users where id = " + id;

—— 第 2 步（最多 3 步）——
Thought: 再搜拼接符号。
Action: {"name": "search_keyword", "arguments": {"keyword": "+"}}
Observation: 命中行：
3:     String sql = "select * from users where id = " + id;

—— 第 3 步（最多 3 步）——
Thought: 再读一遍开头几行。
Action: {"name": "read_code_lines", "arguments": {"start": 1, "end": 2}}
Observation: 1: public User find(HttpServletRequest req) {
2:     String id = req.getParameter("id");

已达到 max_steps，走失败兜底。这次没有得到最终结论。
Final Answer: 审查未完成。原因：超过最大步数。请缩小任务或提高上限后重试。
本地演示结束。安全停止也是演示的一部分，没有调用真实接口。
```

不带参数直接执行示例 B，退出码 0，输出与上面这一份 `--scenario max-steps` 相同。

`--scenario repeat` 退出码 0。第 1 步搜索 `+` 并得到第 3 行。第 2 步再次提交同一工具和同一参数后，没有重新执行搜索。输出摘要：

```text
—— 第 2 步（最多 3 步）——
Thought: 没有新想法，再搜一次同样的关键字。
Action: {"name": "search_keyword", "arguments": {"keyword": "+"}}
Observation: 检测到重复动作：同一工具和同一参数已经执行过。循环停止，避免原地打转。
Final Answer: 审查未完成。原因：重复动作。请换一个工具或参数后再试。
本地演示结束。安全停止也是演示的一部分，没有调用真实接口。
```

`--max-steps 0` 退出码 1，标准输出为空，标准错误：

```text
max_steps 必须大于等于 1
```

编写本页时没有配置可用的模型服务，因此没有真实模型逐步输出可记录。上面这些演示都没有调用真实接口。

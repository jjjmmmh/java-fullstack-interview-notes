# 第 2 周第 9 天：代码审查标准 Rubric、类别归一与 Few-shot，让单块结果能被 Day 8 汇总

- 日期：2026-12-25
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 2 周第 8 天](../day-08/README.md)

Day 8 已经能把多块审查结果收成一份报告：先做行号落地，再按 `(file_path, line, category)` 去重，部分块失败时标成 `partial`。去重键里有一个 `category`。如果每一块自己发明类别名，一块写 `SQL-Injection`，另一块写 `sqli`，汇总层就会把同一个问题当成两类，重复条目去不掉。今天往前走一步：先把「什么叫问题、问题叫什么名字、严重到什么程度」写成一份审查标准（Rubric），再用 Few-shot 示例告诉模型输出长什么样，最后用确定性代码把别名归一、把未知类别拦下来。

## 今天结束时你手里有什么

1. 你能用大白话讲清 Rubric 是什么，以及它和「请认真审查这段代码」这种空要求差在哪里。
2. 你能说明 Day 8 的去重为什么依赖稳定的 `category`，别名不归一会怎样漏掉重复。
3. 你能写出一份很小的审查标准：允许的类别、允许的严重级别、没有问题时必须返回空数组。
4. 你能解释 Few-shot 是什么：在正式问题前面放几条「输入 → 标准输出」的例子。今天至少要有一条「有问题」和一条「没有问题」。
5. 你能从可能包着说明文字或 Markdown 围栏的回复里取出 JSON，用 Pydantic 校验，并把已知别名归一成固定名字。
6. 你能区分两件事：`findings` 为空，表示这一块没有报告问题；JSON 解析失败，不能当成「没有问题」。
7. 你读过并能运行今天的本地模拟示例。它不访问网络。
8. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1 阶段（第 1–2 周：LLM 与 Prompt 基础，交付结构化「代码审查」小工具）的第 9 天。总览在 [学习线入口](../../README.md)。

**为什么今天做审查标准，而不是先接检索。** Day 7 解决「Diff 怎么切开」。Day 8 解决「切开后的结果怎么收成一份报告」。报告要能去重，前提是各块使用同一套问题名字。名字不稳定，后面的汇总规则再确定，也会在入口处对不齐。第 3–4 周才会从仓库里检索跨文件上下文。今天先让单块审查的输出字段稳定下来。

**和前几天的关系。**

- Day 3 讲过 Few-shot：给模型看例子，比只给一句抽象要求更容易让它照着格式写。
- Day 4 讲过结构化输出和 Pydantic：字段对不上就拒绝，不要靠猜。
- Day 8 的去重键是 `(file_path, line, category)`，并且要求先把 `SQL-Injection` 和 `sql_injection` 归一。今天把这一步放到单块结果进入汇总之前。

**边界。** 今天不重新实现 Day 7 的 Diff 解析，也不重新实现 Day 8 的落地校验和去重。今天的示例用内置的模拟回复，代替真实模型输出。编写本页时用本地脚本跑过这些模拟回复，没有调用真实模型接口，因此没有真实模型回复可记录。

## 2. Rubric 是什么：先把评分标准写成清单

**是什么。** Rubric 是一份事先写好的审查标准。它回答三件事：

1. 什么样的情况才算问题。
2. 这个问题归到哪个固定类别。
3. 严重级别用哪几个词，每个词大概表示什么。

可以把它想成老师改卷前先发的评分表。没有评分表时，两个老师可能一个扣「命名不好」，一个扣「有注入风险」，事后没法把分数加在一起。代码审查也一样：模型每次自己起名字，后面的程序就不知道两条评论是不是同一类。

**为什么不能只写「请认真审查」。** 「认真」没有告诉模型：

- 风格问题和安全问题要不要分开；
- 没有问题时应该说「没有」，还是硬找一条；
- 类别能不能写成中文、能不能加连字符。

模型会补全这些空白。补全的方式每次可能不同。程序后面要按字段处理，所以空白要由你先填上。

**今天使用的最小标准。**

允许的 `category` 只有 5 个：

| 固定名字 | 意思 |
| --- | --- |
| `sql_injection` | 把不可信输入拼进 SQL |
| `null_dereference` | 可能对空值继续取字段或调用方法 |
| `resource_leak` | 文件、连接等资源用完没有关闭 |
| `hardcoded_secret` | 密钥、密码直接写在代码里 |
| `logic_error` | 条件、边界或计算逻辑写错 |

允许的 `severity` 只有 4 个：`low`、`medium`、`high`、`critical`。

另外两条规则：

- 只报告能指出文件和行号的问题。
- 没有问题时，`findings` 必须是空数组 `[]`。不要为了显得认真而编造一条。

**边界。** Rubric 能让名字和格式稳定。它不能保证模型指出的问题真的存在。一条 `sql_injection` 即使类别合法，内容仍可能判断错。类别合法只说明「这条记录能进入后续汇总」，不说明「审查结论正确」。这和 Day 8 说的「行号合法不等于审查结论正确」是同一类边界。

## 3. 类别归一：别名先收成固定名字，未知名字不要偷偷放行

**是什么。** 类别归一是一张对照表。模型如果写了 `SQL-Injection`、`sqli` 或 `SQL Injection`，程序把它改成 `sql_injection`。严重级别如果写了「高」，改成 `high`。

**为什么放在校验前面。** Pydantic 的 `Literal` 只接受名单里的精确字符串。`SQL-Injection` 不在名单里，直接校验会失败。如果这条其实是合法问题，只是写法不同，直接丢掉会漏报。所以顺序是：

1. 先看是不是已知别名，是就改成固定名字。
2. 再交给 Pydantic 检查字段是否齐全、类型是否正确、名字是否在名单里。
3. 既不是固定名字、也不是已知别名的，例如 `style_nit`，记录原因并丢弃这一条。不要把它改成某个看起来接近的类别。

**为什么未知类别不能猜。** 猜错类别，会让 Day 8 的去重键对错对象。宁可留下一条「未通过校验」的记录，让人看见它被丢掉了，也不要静默改名。

**路径和大小写。** 归一前先去掉首尾空白，再统一大小写。对照表里没有的写法，不要用「包含某个单词就算」这种模糊规则。`sql` 出现在标题里，不代表类别就是 `sql_injection`。

## 4. Few-shot：给模型看「有问题」和「没有问题」各长什么样

**是什么。** Few-shot 是在正式任务前面放少量示例。每个示例包含一段输入，以及你希望模型给出的输出。模型会模仿示例的格式和判断尺度。

**为什么今天必须有「没有问题」的示例。** 如果示例全是「找出了一个漏洞」，模型容易学会：每次都要找出点什么。代码审查里，没有问题是正常结果。空数组示例是在告诉它：`findings: []` 是合格答案。

**示例要和 Rubric 一致。** 示例里的 `category` 必须已经是固定名字，`severity` 必须是四个允许值之一。如果示例自己写了 `SQL-Injection`，模型会以为这种写法也可以。

**Few-shot 管不到的地方。** 示例只能提高「照着格式写」的机会，不能变成程序里的校验。模型仍可能输出围栏、解释文字、未知类别或截断的 JSON。所以示例后面必须接解析和校验。Prompt 负责提出要求，代码负责检查有没有做到。

## 5. 从回复里取出 JSON，再决定这一块算什么

模型有时会在 JSON 外包一层说明，或者包上 Markdown 代码围栏。今天的取法是：

1. 如果开头是围栏，去掉第一行围栏和最后一行围栏。
2. 在剩下的文本里，找第一个 `{` 和最后一个 `}`。
3. 把这一段交给 `json.loads`。
4. 解析失败就记录原因，这一块不能当成「没有问题」。

**为什么解析失败不能写成空 findings。** 空数组的意思是「看过了，没有报告问题」。解析失败的意思是「这一块的结果没读出来」。两者对读者完全不同。Day 8 已经要求：有失败块时不能宣称「无问题」。今天在单块入口处保持同一个原则。

**一条 finding 失败，不等于整块失败。** 如果 JSON 能解析，只是其中一条类别未知，丢掉这一条并记录原因，同一块里其他合法条目仍然保留。如果整段 JSON 都坏了，这一块才算解析失败。

## 6. 可运行的完整 Python 示例

### 6.1 运行前准备

在 `agent-study/` 下激活虚拟环境，并安装 Pydantic v2：

```bash
python -m pip install "pydantic>=2"
```

把下面代码保存为本地文件后运行。它不读取 API Key，也不访问网络。

### 6.2 完整示例代码

~~~python
"""Day 9 本地示例：审查标准 Rubric、类别归一、Few-shot 约束后的结构化校验。

不访问网络，不调用真实模型。下面的「模型回复」是脚本内置的模拟文本，
用来练习：从回复里取出 JSON、校验字段、把别名归一成固定类别、拒绝未知类别。
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

Severity = Literal["low", "medium", "high", "critical"]
Category = Literal[
    "sql_injection",
    "null_dereference",
    "resource_leak",
    "hardcoded_secret",
    "logic_error",
]

ALLOWED_CATEGORIES: set[str] = {
    "sql_injection",
    "null_dereference",
    "resource_leak",
    "hardcoded_secret",
    "logic_error",
}

# 别名表：模型爱用的写法，映射到 Day 8 去重键使用的固定名字。
CATEGORY_ALIASES: dict[str, str] = {
    "sql-injection": "sql_injection",
    "sqli": "sql_injection",
    "sql injection": "sql_injection",
    "npe": "null_dereference",
    "null-dereference": "null_dereference",
    "null pointer": "null_dereference",
    "resource-leak": "resource_leak",
    "secret": "hardcoded_secret",
    "hardcoded-secret": "hardcoded_secret",
    "logic-error": "logic_error",
}

SEVERITY_ALIASES: dict[str, str] = {
    "低": "low",
    "中": "medium",
    "高": "high",
    "严重": "critical",
    "blocker": "critical",
}


class Finding(BaseModel):
    file_path: str = Field(min_length=1)
    line: int = Field(ge=1)
    category: Category
    severity: Severity
    title: str = Field(min_length=1)
    suggestion: str = Field(min_length=1)

    @field_validator("file_path", "title", "suggestion")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("不能是空白字符串")
        return value.strip()


class ChunkReview(BaseModel):
    chunk_id: str = Field(min_length=1)
    findings: list[Finding]


def normalize_category(raw: str) -> str:
    key = raw.strip().lower().replace("_", "-")
    key_space = raw.strip().lower()
    if key_space in ALLOWED_CATEGORIES:
        return key_space
    if key in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[key]
    if key_space in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[key_space]
    underscored = key.replace("-", "_").replace(" ", "_")
    if underscored in ALLOWED_CATEGORIES:
        return underscored
    raise ValueError(f"未知类别: {raw!r}。允许的类别: {sorted(ALLOWED_CATEGORIES)}")


def normalize_severity(raw: str) -> str:
    key = raw.strip().lower()
    if key in {"low", "medium", "high", "critical"}:
        return key
    if raw.strip() in SEVERITY_ALIASES:
        return SEVERITY_ALIASES[raw.strip()]
    if key in SEVERITY_ALIASES:
        return SEVERITY_ALIASES[key]
    raise ValueError(f"未知严重级别: {raw!r}")


def extract_json_object(text: str) -> str:
    """从模型回复里取出第一个 JSON 对象。允许外面包着 Markdown 代码围栏。"""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        # 去掉第一行围栏和最后一行围栏
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start < 0 or end < 0 or end <= start:
        raise ValueError("回复里找不到 JSON 对象")
    return stripped[start : end + 1]


def parse_chunk_review(chunk_id: str, model_text: str) -> tuple[ChunkReview | None, list[str]]:
    notes: list[str] = []
    try:
        payload = json.loads(extract_json_object(model_text))
    except (ValueError, json.JSONDecodeError) as exc:
        return None, [f"{chunk_id}: JSON 无法解析：{exc}"]

    if not isinstance(payload, dict):
        return None, [f"{chunk_id}: JSON 顶层必须是对象"]

    raw_findings = payload.get("findings")
    if raw_findings is None:
        return None, [f"{chunk_id}: 缺少 findings 字段"]
    if not isinstance(raw_findings, list):
        return None, [f"{chunk_id}: findings 必须是数组"]

    kept: list[dict] = []
    for index, item in enumerate(raw_findings):
        if not isinstance(item, dict):
            notes.append(f"{chunk_id} 第 {index} 条不是对象，已丢弃")
            continue
        try:
            if "category" not in item or "severity" not in item:
                raise ValueError("缺少 category 或 severity")
            category = normalize_category(str(item["category"]))
            severity = normalize_severity(str(item["severity"]))
            if category != str(item["category"]).strip():
                notes.append(
                    f"{chunk_id} 第 {index} 条类别 {item['category']!r} 归一为 {category}"
                )
            candidate = dict(item)
            candidate["category"] = category
            candidate["severity"] = severity
            finding = Finding.model_validate(candidate)
            kept.append(finding.model_dump())
        except (ValueError, ValidationError) as exc:
            notes.append(f"{chunk_id} 第 {index} 条未通过校验，已丢弃：{exc}")

    review = ChunkReview.model_validate(
        {"chunk_id": payload.get("chunk_id") or chunk_id, "findings": kept}
    )
    return review, notes


RUBRIC = """审查标准（Rubric）：
1. 只报告本次给出的代码里能指出位置的问题。
2. category 只能是：sql_injection, null_dereference, resource_leak, hardcoded_secret, logic_error。
3. severity 只能是：low, medium, high, critical。
4. 没有问题时 findings 必须是空数组，不要为了显得认真而编造问题。
5. 只输出一个 JSON 对象，不要 Markdown 围栏，不要额外解释。
"""

FEW_SHOT = """示例 1（有问题）：
代码：String sql = "select * from user where id = " + userId;
输出：{"chunk_id":"demo-1","findings":[{"file_path":"UserDao.java","line":12,"category":"sql_injection","severity":"high","title":"字符串拼接 SQL","suggestion":"改用预编译参数"}]}

示例 2（没有问题）：
代码：return userRepository.findById(id);
输出：{"chunk_id":"demo-2","findings":[]}
"""


SIMULATED_REPLIES: list[tuple[str, str]] = [
    (
        "chunk-ok",
        """{"chunk_id":"chunk-ok","findings":[{"file_path":"UserDao.java","line":12,"category":"sql_injection","severity":"high","title":"字符串拼接 SQL","suggestion":"改用预编译参数"}]}""",
    ),
    (
        "chunk-alias",
        """下面是审查结果：
```json
{"chunk_id":"chunk-alias","findings":[{"file_path":"OrderService.java","line":8,"category":"SQL-Injection","severity":"高","title":"拼接查询条件","suggestion":"使用绑定变量"}]}
```
""",
    ),
    (
        "chunk-empty",
        """{"chunk_id":"chunk-empty","findings":[]}""",
    ),
    (
        "chunk-unknown",
        """{"chunk_id":"chunk-unknown","findings":[{"file_path":"Pay.java","line":3,"category":"style_nit","severity":"low","title":"命名不够好看","suggestion":"换个名字"},{"file_path":"Pay.java","line":9,"category":"hardcoded_secret","severity":"critical","title":"代码里写了密钥","suggestion":"改从环境变量读取"}]}""",
    ),
    (
        "chunk-broken",
        """{"chunk_id":"chunk-broken","findings":[{"file_path":"A.java","line":1,"category":"logic_error"}""",
    ),
]


def main() -> None:
    print("本地模拟：没有调用真实模型接口。")
    print("审查标准已固定类别和严重级别，Few-shot 同时给出「有问题」和「没有问题」两种示例。")
    print(f"Rubric 字符数：{len(RUBRIC)}，Few-shot 字符数：{len(FEW_SHOT)}")
    print()
    for chunk_id, text in SIMULATED_REPLIES:
        review, notes = parse_chunk_review(chunk_id, text)
        print(f"== {chunk_id} ==")
        for note in notes:
            print("记录：", note)
        if review is None:
            print("本块结果：解析失败，不能当成「没有问题」。")
        else:
            print(f"本块结果：保留 {len(review.findings)} 条")
            for finding in review.findings:
                print(
                    f"  - {finding.file_path}:{finding.line} "
                    f"{finding.category}/{finding.severity} {finding.title}"
                )
            if len(review.findings) == 0 and not notes:
                print("  findings 为空，表示这一块没有报告问题。")
        print()


if __name__ == "__main__":
    main()
~~~

### 6.3 本次实际运行结果

环境：使用临时虚拟环境中的 Python 运行上面的脚本，已安装 Pydantic v2。退出码 0。标准输出如下：

```text
本地模拟：没有调用真实模型接口。
审查标准已固定类别和严重级别，Few-shot 同时给出「有问题」和「没有问题」两种示例。
Rubric 字符数：258，Few-shot 字符数：326

== chunk-ok ==
本块结果：保留 1 条
  - UserDao.java:12 sql_injection/high 字符串拼接 SQL

== chunk-alias ==
记录： chunk-alias 第 0 条类别 'SQL-Injection' 归一为 sql_injection
本块结果：保留 1 条
  - OrderService.java:8 sql_injection/high 拼接查询条件

== chunk-empty ==
本块结果：保留 0 条
  findings 为空，表示这一块没有报告问题。

== chunk-unknown ==
记录： chunk-unknown 第 0 条未通过校验，已丢弃：未知类别: 'style_nit'。允许的类别: ['hardcoded_secret', 'logic_error', 'null_dereference', 'resource_leak', 'sql_injection']
本块结果：保留 1 条
  - Pay.java:9 hardcoded_secret/critical 代码里写了密钥

== chunk-broken ==
记录： chunk-broken: JSON 无法解析：Expecting ',' delimiter: line 1 column 96 (char 95)
本块结果：解析失败，不能当成「没有问题」。
```

对照这 5 块：

1. `chunk-ok`：固定类别，保留 1 条。
2. `chunk-alias`：回复外面包了说明和围栏，类别是 `SQL-Injection`，严重级别是「高」。取出 JSON 后，类别归一为 `sql_injection`，严重级别归一为 `high`。
3. `chunk-empty`：空数组，表示没有报告问题。
4. `chunk-unknown`：`style_nit` 被丢弃并留下记录；同一块里的 `hardcoded_secret` 保留。
5. `chunk-broken`：JSON 被截断，解析失败，明确说不能当成「没有问题」。

## 7. 边界与踩坑

下面每条都是把单块审查结果送进汇总之前会碰到的点。没有把它们写成某一次线上事故。

1. **只在 Prompt 里写允许的类别，不做代码校验。** 模型仍可能写出别名或新名字。校验要在程序里做。
2. **把未知类别改成最接近的已知类别。** 猜错会污染去重键。未知就丢弃这一条，并留下记录。
3. **Few-shot 只给「发现了问题」的例子。** 模型更容易每次都找出一条。补一条空数组示例。
4. **示例里的类别写法和 Rubric 不一致。** 示例会把错误写法教给模型。
5. **JSON 解析失败后返回空列表。** 调用方会以为这一块没有问题。解析失败要单独标记。
6. **一条 finding 校验失败，就丢掉整块。** 同一块里的其他合法条目应该保留。
7. **把类别合法当成问题属实。** 合法只说明名字能进入汇总。
8. **用 `eval` 解析模型回复。** 回复是外部文本。用 `json.loads`。
9. **代码围栏的语言标记大小写不同就放弃。** 今天的取法不依赖 `json` 这个标记，只去掉围栏行，再找花括号。
10. **把本地模拟回复当成模型已经按 Rubric 审查过真实代码。** 今天的示例只确认解析、归一和校验这条管道。

## 8. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 2 节，用自己的话写出 Rubric 要事先规定的三件事。
2. 阅读第 3 节，说明为什么别名要先归一，未知类别为什么不能猜。
3. 阅读第 4 节，说明 Few-shot 为什么要包含一条 `findings: []`。
4. 在虚拟环境中安装 Pydantic v2，运行第 6 节示例，按 6.3 的 5 块结果核对。
5. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
6. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
7. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个本地可运行的脚本：
   - 在代码里写明一份审查标准：至少包含固定的 `category` 名单和固定的 `severity` 名单。
   - 包含 Few-shot 示例文本，其中至少有一条「有问题」和一条「没有问题」（`findings` 为空数组）。
   - 内置至少 4 类模拟回复：合法固定类别、带别名或 Markdown 围栏的回复、空 `findings`、未知类别、截断或无法解析的 JSON。未知类别和解析失败可以和前面几类一起，总数不少于 4 块。
   - 能从围栏或前后说明文字中取出 JSON 对象。
   - 把已知别名归一成固定类别；严重级别如果支持中文别名，也要归一。
   - 用 Pydantic 校验保留下来的 finding。
   - 未知类别丢弃该条并留下记录，不猜测成别的类别。同一块里的其他合法条目保留。
   - JSON 解析失败时，明确说明这一块失败，不能打印成「没有问题」。
   - 运行时写明这是本地模拟，没有调用真实模型接口。
2. **工程规范。** 带类型标注。解析用 `json.loads`，校验用 Pydantic，不要用 `eval`。`.venv/` 和 `.env` 不被提交。作业文件里不出现密钥。
3. **边界处理。** 缺少 `findings`、`findings` 不是数组、finding 缺字段、行号小于 1 时，给出能读懂的说明。丢弃的条目不能静默消失。空数组合法，表示没有报告问题；它和解析失败不是同一种结果。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. Rubric 是什么？为什么 Day 8 的去重要求各块使用稳定的 `category`？
2. 已知别名和未知类别应该分别怎么处理？为什么未知类别不能猜成一个接近的名字？
3. `findings: []` 和 JSON 解析失败有什么区别？Few-shot 里为什么要放一条没有问题的示例？

## 编写时的验证记录

这一节只记录编写本页时实际跑过的结果。脚本没有调用真实模型。第 6.2 节代码与本次运行的脚本一致，退出码 0，输出见第 6.3 节。

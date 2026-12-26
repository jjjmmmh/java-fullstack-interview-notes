# 第 2 周第 10 天：把单块归一结果接入汇总，生成最终结构化审查报告

- 日期：2026-12-26
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 2 周第 9 天](../day-09/README.md)

前几天把代码审查小工具拆成了几段。Day 7 把 Diff 切开。Day 8 把多块结果收成一份报告。Day 9 让每一块交回来的类别先变成固定名字。今天把这几段接起来：单块回复先按 Day 9 的规则取出 JSON、归一类别、丢掉未知类别，再按 Day 8 的规则做行号落地、去重和部分失败判断，最后打印一份人能读的审查报告。

接起来之后，最容易出错的不是某一段算法，而是两段之间的「交接」。一块解析失败，如果被当成空的 `findings`，最终报告就会写成「没有问题」。今天要守住的就是这条交接规则。

## 今天结束时你手里有什么

1. 你能用大白话讲清「流水线」是什么：前一步的输出，必须按约定交给后一步，中间不能偷偷改意思。
2. 你能说出 Day 9 交给 Day 8 的两种块结果：成功的块带着归一后的 finding；失败的块只带着失败标记。
3. 你能按顺序走完：解析与归一 → 行号落地 → 去重 → 整体状态 → 生成报告。
4. 你能区分三句结论：「本次没有报告问题」、「结果不完整，不能说没有问题」、「全部失败，不能说没有问题」。
5. 你能解释报告为什么要把正式问题、待复核、被拦截的幻觉、去重记录和失败块分开写。
6. 你读过并能运行今天的本地模拟示例。它不访问网络。
7. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1 阶段（第 1–2 周：LLM 与 Prompt 基础，交付结构化「代码审查」小工具）的第 10 天。总览在 [学习线入口](../../README.md)。

**为什么今天做串联，而不是再发明一套新规则。** 单块校验和多块汇总如果各写各的，中间缺一个明确的交接，后面的报告就会用错前面的结果。第 1–2 周的交付物是一个结构化小工具：输入代码或 diff，输出符合约定的审查意见。工具要能交付，就不能只停留在「每一段单独能跑」。

**和前几天的关系。**

- Day 7：Diff 被切成块，并给出每个文件在新文件一侧的有效行号。今天的索引表沿用 Day 8 示例里的那一份，不再重新解析 Diff 文本。
- Day 8：落地分成 `verified`、`unverified_line`、`dropped_hallucination`；去重键是文件、行号和类别；有失败块时整体状态是 `partial`。
- Day 9：别名先归一，未知类别丢掉并留记录；空 `findings` 和 JSON 解析失败不是同一种结果。

**边界。** 今天不重新实现 Day 7 的 Diff 解析。示例里的「模型回复」是内置模拟文本。编写本页时用本地脚本跑过这些模拟回复，没有调用真实模型接口，因此没有真实模型回复可记录。

## 2. 流水线是什么：每一段只做自己的事，交接必须说清楚

**是什么。** 流水线就是把一件大事拆成固定顺序的几步。每一步吃进上一步交出来的东西，做出自己的处理，再交给下一步。

可以把它想成工厂传送带。前一站把零件放到固定的盒子里。后一站只认这个盒子。如果前一站把「坏掉的零件」和「没有零件」放进同一个盒子，后一站就分不清。

对照 Java：这很像几个 Service 按顺序调用。前一个方法的返回值，就是后一个方法的参数。返回值的含义要写在类型和字段里，不能靠调用方猜。

**为什么今天特别强调交接。** Day 9 已经能判断一块是成功还是失败。Day 8 已经能在有失败块时把整体标成 `partial`。如果中间有人把失败块改写成 `findings: []`，Day 8 看到的就是「这一块成功，而且没有问题」。规则本身没有错，错在交过去的材料被改了意思。

今天约定的交接只有两种：

| 单块结果 | 交给汇总层的意思 | 汇总层不能把它理解成 |
| --- | --- | --- |
| `status=ok`，`findings` 里有条目 | 这一块读出来了，这些条目可以继续做落地校验 | 这些条目的结论一定正确 |
| `status=ok`，`findings` 为空 | 这一块读出来了，它没有报告问题 | 整份 Diff 都没有问题 |
| `status=failed` | 这一块的结果没读出来 | 这一块没有问题 |

一块里如果有的条目合法、有的条目是未知类别，这一块仍然是 `ok`。未知条目丢掉并留下记录，合法条目继续往后走。这和 Day 9 一致：一条坏条目不把整块判失败。整块失败只留给「这块的 JSON 根本读不出来」，以及缺少 `findings`、`findings` 不是数组这类整块结构错误。

## 3. 固定顺序：先归一，再落地，再去重，最后写报告

顺序不能随便换。

1. **解析与归一（Day 9）。** 从可能包着说明文字或 Markdown 围栏的回复里取出 JSON。已知别名收成固定类别和固定严重级别。未知类别丢掉这一条，并留下记录。解析失败的块标记为 `failed`，不生成空的 finding 列表去冒充成功。
2. **行号落地（Day 8）。** 只处理成功块里留下来的 finding。
   - 文件不在本次 Diff 索引里：`dropped_hallucination`，拦截并记录。
   - 文件在，但行号不在该文件的有效行号里：`unverified_line`，降级保留，留给人工复核。
   - 文件和行号都命中：`verified`，进入正式问题列表。
3. **去重（Day 8）。** 先按文件、行号、类别和落地状态去掉完全重复的条目。再把同一文件、同一类别、同一落地状态、行号相差不超过 2 的条目收成一条。碰撞时优先留更严重、文字更完整的那条；仍然打平，留 `chunk_id` 字典序更小的那条。丢掉的条目写入去重记录。
4. **整体状态。**
   - 全部块成功：`completed`。
   - 至少一块成功、至少一块失败：`partial`。
   - 全部块失败，或者一块都没有：`failed`。
5. **整体风险。**
   - 留下了正式问题或待复核问题：取其中最高的严重级别。顺序是 `critical` > `high` > `medium` > `low`。
   - 全部成功，且没有留下问题：`none`。
   - 有失败块，且没有留下问题：`unknown`。这时没有资格说风险是「没有」。
   - 全部失败：`unknown`。
6. **生成报告。** 用确定性的 Python 代码把上面的结果排成 Markdown。不要再叫一次模型来「总结一下」。总结如果由模型重写，前面辛苦校验过的状态可能又被改写成一句好听但不准确的话。

**为什么落地放在归一之后。** 去重比较的是类别名字。名字还没归一，同一处问题可能因为 `SQL-Injection` 和 `sql_injection` 对不上而留成两条。落地判断看的是文件和行号，不看类别；但去重要用归一后的类别。所以先把名字收齐，再落地，再去重。

**为什么待复核也参与风险。** 行号没钉准，不等于这条意见一定是假的。它可能是真问题，只是位置还要人看。Day 8 已经让正式列表和待复核列表一起参与最高严重级别。今天沿用这个规则。

## 4. 最终报告要分开写的几栏

一份报告如果只写「发现 2 个问题」，读者不知道：

- 有没有块没审完；
- 有没有位置对不上、需要人看的条目；
- 有没有模型编造了 Diff 里不存在的文件；
- 有没有重复条目被合并掉。

所以今天的报告固定分成这些栏：

1. 状态、整体风险、审查是否完整、一句结论。
2. 正式问题：位置已经落到本次 Diff。
3. 待人工复核：文件在 Diff 中，行号未命中。
4. 被拦截的文件幻觉：文件不在本次 Diff 中。
5. 去重记录：哪一条留下，哪一条被合并。
6. 失败的块。
7. 单块处理记录：别名归一、未知类别丢弃、空 `findings`、解析失败原因。

**结论怎么写。**

| 状态 | 留下的问题 | 结论 |
| --- | --- | --- |
| `completed` | 没有 | 可以写「本次没有报告问题」 |
| `completed` | 有 | 列出留下的问题 |
| `partial` | 没有 | 不能写「没有问题」，只能写「结果不完整」 |
| `partial` | 有 | 同时写出问题和未完成的块 |
| `failed` | 无 | 不能写「没有问题」 |

**一个具体例子。** 场景 A 里，`chunk-01` 把 `SQL-Injection` 归一成 `sql_injection`，位置是 `OrderController.java` 第 42 行。`chunk-02` 又报了同一行，以及邻近的第 43 行。去重后留下 `chunk-01` 那条更完整的意见。`chunk-04` 留下 `UserService.java` 第 12 行的 `critical` 密钥问题；`style_nit` 是未知类别，丢掉并记录；第 40 行没有命中变更行，进入待复核；`GhostDao.java` 不在索引里，被拦截。`chunk-05` 的 JSON 被截断，这一块失败。于是状态是 `partial`，整体风险是 `critical`，审查不完整。

## 5. 可运行的完整 Python 示例

### 5.1 运行前准备

在 `agent-study/` 下激活虚拟环境，并安装 Pydantic v2：

```bash
python -m pip install "pydantic>=2"
```

把下面代码保存为本地文件后运行。它不读取 API Key，也不访问网络。

### 5.2 完整示例代码

~~~python
"""Day 10 本地示例：把 Day 9 归一后的单块结果接入 Day 8 汇总，并生成最终审查报告。

不访问网络，不调用真实模型。下面的「模型回复」是脚本内置的模拟文本。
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

CATEGORY_ALIASES: dict[str, str] = {
    "sql-injection": "sql_injection",
    "sqli": "sql_injection",
    "sql injection": "sql_injection",
    "npe": "null_dereference",
    "null-dereference": "null_dereference",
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

SEVERITY_RANK: dict[str, int] = {"low": 1, "medium": 2, "high": 3, "critical": 4}
NEARBY_LINE_WINDOW = 2

DIFF_INDEX: dict[str, set[int]] = {
    "src/main/java/demo/OrderController.java": {20, 21, 22, 23, 41, 42, 43, 44, 45},
    "src/main/java/demo/UserService.java": {10, 11, 12, 13, 14, 15, 16, 17},
    "src/main/java/demo/PaymentService.java": {20, 21, 22, 23},
}


class Finding(BaseModel):
    file_path: str = Field(min_length=1)
    line: int = Field(ge=1)
    category: Category
    severity: Severity
    title: str = Field(min_length=1)
    suggestion: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)

    @field_validator("file_path", "title", "suggestion", "chunk_id")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("不能是空白字符串")
        return value.strip()


def normalize_category(raw: str) -> str:
    key_space = raw.strip().lower()
    if key_space in ALLOWED_CATEGORIES:
        return key_space
    dashed = key_space.replace("_", "-")
    if dashed in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[dashed]
    if key_space in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[key_space]
    underscored = dashed.replace("-", "_").replace(" ", "_")
    if underscored in ALLOWED_CATEGORIES:
        return underscored
    raise ValueError(f"未知类别: {raw!r}")


def normalize_severity(raw: str) -> str:
    key = raw.strip().lower()
    if key in SEVERITY_RANK:
        return key
    if raw.strip() in SEVERITY_ALIASES:
        return SEVERITY_ALIASES[raw.strip()]
    if key in SEVERITY_ALIASES:
        return SEVERITY_ALIASES[key]
    raise ValueError(f"未知严重级别: {raw!r}")


def extract_json_object(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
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


class ChunkOutcome(BaseModel):
    chunk_id: str
    status: Literal["ok", "failed"]
    findings: list[Finding] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def parse_chunk(chunk_id: str, model_text: str) -> ChunkOutcome:
    notes: list[str] = []
    try:
        payload = json.loads(extract_json_object(model_text))
    except (ValueError, json.JSONDecodeError) as exc:
        return ChunkOutcome(
            chunk_id=chunk_id,
            status="failed",
            notes=[f"{chunk_id}: JSON 无法解析，这一块失败，不能当成没有问题：{exc}"],
        )
    if not isinstance(payload, dict):
        return ChunkOutcome(chunk_id=chunk_id, status="failed", notes=[f"{chunk_id}: JSON 顶层必须是对象，这一块失败"])
    raw_findings = payload.get("findings")
    if raw_findings is None:
        return ChunkOutcome(chunk_id=chunk_id, status="failed", notes=[f"{chunk_id}: 缺少 findings，这一块失败，不能当成没有问题"])
    if not isinstance(raw_findings, list):
        return ChunkOutcome(chunk_id=chunk_id, status="failed", notes=[f"{chunk_id}: findings 必须是数组，这一块失败"])

    kept: list[Finding] = []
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
                notes.append(f"{chunk_id} 第 {index} 条类别 {item['category']!r} 归一为 {category}")
            candidate = dict(item)
            candidate["category"] = category
            candidate["severity"] = severity
            candidate["chunk_id"] = chunk_id
            kept.append(Finding.model_validate(candidate))
        except (ValueError, ValidationError) as exc:
            notes.append(f"{chunk_id} 第 {index} 条未通过校验，已丢弃：{exc}")
    if not kept and not raw_findings:
        notes.append(f"{chunk_id}: findings 为空，表示这一块没有报告问题")
    return ChunkOutcome(chunk_id=chunk_id, status="ok", findings=kept, notes=notes)


def ground(finding: Finding) -> Literal["verified", "unverified_line", "dropped_hallucination"]:
    lines = DIFF_INDEX.get(finding.file_path)
    if lines is None:
        return "dropped_hallucination"
    if finding.line not in lines:
        return "unverified_line"
    return "verified"


def better(left: Finding, right: Finding, left_state: str, right_state: str) -> Finding:
    if left_state != right_state:
        return left if left_state == "verified" else right
    if SEVERITY_RANK[left.severity] != SEVERITY_RANK[right.severity]:
        return left if SEVERITY_RANK[left.severity] > SEVERITY_RANK[right.severity] else right
    left_len = len(left.title) + len(left.suggestion)
    right_len = len(right.title) + len(right.suggestion)
    if left_len != right_len:
        return left if left_len > right_len else right
    return left if left.chunk_id <= right.chunk_id else right


def dedup(items: list[tuple[Finding, str]]) -> tuple[list[tuple[Finding, str]], list[str]]:
    drops: list[str] = []
    exact: dict[tuple[str, int, str, str], tuple[Finding, str]] = {}
    for finding, state in items:
        key = (finding.file_path, finding.line, finding.category, state)
        if key not in exact:
            exact[key] = (finding, state)
            continue
        kept, kept_state = exact[key]
        winner = better(kept, finding, kept_state, state)
        loser = finding if winner is kept else kept
        exact[key] = (winner, kept_state)
        drops.append(
            f"精确键去重：保留 {winner.chunk_id}，丢掉 {loser.chunk_id}，"
            f"{finding.file_path}:{finding.line} {finding.category}"
        )

    ordered = sorted(exact.values(), key=lambda pair: (pair[0].file_path, pair[0].category, pair[1], pair[0].line))
    kept_rows: list[tuple[Finding, str]] = []
    for finding, state in ordered:
        merged = False
        for index, (prev, prev_state) in enumerate(kept_rows):
            same_group = (
                prev.file_path == finding.file_path
                and prev.category == finding.category
                and prev_state == state
            )
            if same_group and abs(prev.line - finding.line) <= NEARBY_LINE_WINDOW and prev.line != finding.line:
                winner = better(prev, finding, prev_state, state)
                loser = finding if winner is prev else prev
                kept_rows[index] = (winner, prev_state)
                drops.append(
                    f"邻近行去重：保留 {winner.chunk_id}:{winner.line}，丢掉 {loser.chunk_id}:{loser.line}，"
                    f"{finding.file_path} {finding.category}"
                )
                merged = True
                break
        if not merged:
            kept_rows.append((finding, state))
    return kept_rows, drops


def summarize(outcomes: list[ChunkOutcome]) -> dict[str, object]:
    notes: list[str] = []
    failed_chunks: list[str] = []
    grounded: list[tuple[Finding, str]] = []
    dropped_hallucinations: list[str] = []

    for outcome in outcomes:
        notes.extend(outcome.notes)
        if outcome.status == "failed":
            failed_chunks.append(outcome.chunk_id)
            continue
        for finding in outcome.findings:
            state = ground(finding)
            if state == "dropped_hallucination":
                dropped_hallucinations.append(
                    f"{finding.chunk_id} {finding.file_path}:{finding.line} {finding.category} 文件不在本次 Diff 中，已拦截"
                )
                continue
            grounded.append((finding, state))

    kept, drops = dedup(grounded)
    findings = [item for item, state in kept if state == "verified"]
    unverified = [item for item, state in kept if state == "unverified_line"]

    ok_count = sum(1 for outcome in outcomes if outcome.status == "ok")
    if not outcomes or ok_count == 0:
        status = "failed"
    elif failed_chunks:
        status = "partial"
    else:
        status = "completed"

    ranked = findings + unverified
    if status == "failed":
        overall_risk = "unknown"
    elif not ranked and failed_chunks:
        overall_risk = "unknown"
    elif not ranked:
        overall_risk = "none"
    else:
        overall_risk = max(ranked, key=lambda item: SEVERITY_RANK[item.severity]).severity

    if status == "completed" and not ranked:
        conclusion = "全部块都成功，并且没有留下问题。可以写「本次没有报告问题」。"
    elif status == "partial" and not ranked:
        conclusion = "有块失败，成功块也没有留下问题。不能写「没有问题」，只能写「结果不完整」。"
    elif status == "failed":
        conclusion = "全部块都失败。不能写「没有问题」。"
    elif status == "partial":
        conclusion = "已经留下问题，但还有块没审完。报告要同时写出问题和未完成的块。"
    else:
        conclusion = "全部块都成功，报告列出留下的问题。"

    return {
        "status": status,
        "overall_risk": overall_risk,
        "review_completed": status == "completed",
        "failed_chunks": failed_chunks,
        "findings": findings,
        "unverified_findings": unverified,
        "dropped_hallucinations": dropped_hallucinations,
        "dedup_drops": drops,
        "notes": notes,
        "conclusion": conclusion,
    }


def render_report(report: dict[str, object]) -> str:
    findings = report["findings"]
    unverified = report["unverified_findings"]
    assert isinstance(findings, list)
    assert isinstance(unverified, list)
    lines = [
        "# 代码审查报告",
        "",
        f"- 状态：{report['status']}",
        f"- 整体风险：{report['overall_risk']}",
        f"- 审查是否完整：{'是' if report['review_completed'] else '否'}",
        f"- 结论：{report['conclusion']}",
        "",
        "## 正式问题（位置已落到本次 Diff）",
    ]
    if findings:
        for item in findings:
            assert isinstance(item, Finding)
            lines.append(
                f"- {item.file_path}:{item.line} [{item.severity}] {item.category} — {item.title}。建议：{item.suggestion}（来自 {item.chunk_id}）"
            )
    else:
        lines.append("- （无）")
    lines.extend(["", "## 待人工复核（文件在 Diff 中，行号未命中）"])
    if unverified:
        for item in unverified:
            assert isinstance(item, Finding)
            lines.append(
                f"- {item.file_path}:{item.line} [{item.severity}] {item.category} — {item.title}（来自 {item.chunk_id}）"
            )
    else:
        lines.append("- （无）")
    lines.extend(["", "## 被拦截的文件幻觉"])
    dropped = report["dropped_hallucinations"]
    assert isinstance(dropped, list)
    lines.extend([f"- {row}" for row in dropped] or ["- （无）"])
    lines.extend(["", "## 去重记录"])
    drops = report["dedup_drops"]
    assert isinstance(drops, list)
    lines.extend([f"- {row}" for row in drops] or ["- （无）"])
    lines.extend(["", "## 失败的块"])
    failed = report["failed_chunks"]
    assert isinstance(failed, list)
    lines.extend([f"- {row}" for row in failed] or ["- （无）"])
    lines.extend(["", "## 单块处理记录"])
    notes = report["notes"]
    assert isinstance(notes, list)
    lines.extend([f"- {row}" for row in notes] or ["- （无）"])
    return "\n".join(lines)


FENCE = "```"

SIMULATED: list[tuple[str, str]] = [
    (
        "chunk-01",
        '{"chunk_id":"chunk-01","findings":[{"file_path":"src/main/java/demo/OrderController.java","line":42,"category":"SQL-Injection","severity":"高","title":"字符串拼接 SQL","suggestion":"改用预编译参数，不要把用户输入拼进语句"}]}',
    ),
    (
        "chunk-02",
        FENCE + """json
{"chunk_id":"chunk-02","findings":[{"file_path":"src/main/java/demo/OrderController.java","line":42,"category":"sql_injection","severity":"medium","title":"拼接 SQL","suggestion":"改参数"},{"file_path":"src/main/java/demo/OrderController.java","line":43,"category":"sql_injection","severity":"high","title":"执行拼接后的 SQL","suggestion":"同一处拼接的下一行"}]}
""" + FENCE,
    ),
    ("chunk-03", '{"chunk_id":"chunk-03","findings":[]}'),
    (
        "chunk-04",
        '{"chunk_id":"chunk-04","findings":[{"file_path":"src/main/java/demo/UserService.java","line":12,"category":"hardcoded_secret","severity":"critical","title":"代码里写了密钥","suggestion":"改从环境变量读取"},{"file_path":"src/main/java/demo/UserService.java","line":15,"category":"style_nit","severity":"low","title":"命名不够好看","suggestion":"换个名字"},{"file_path":"src/main/java/demo/OrderController.java","line":40,"category":"logic_error","severity":"medium","title":"分支条件可疑","suggestion":"核对旧文件一侧的行号"},{"file_path":"GhostDao.java","line":8,"category":"resource_leak","severity":"high","title":"连接没有关闭","suggestion":"使用 try-with-resources"}]}',
    ),
    ("chunk-05", '{"chunk_id":"chunk-05","findings":[{"file_path":"A.java","line":1,"category":"logic_error"}'),
]


def run_case(title: str, replies: list[tuple[str, str]]) -> None:
    print("=" * 60)
    print(title)
    outcomes = [parse_chunk(chunk_id, text) for chunk_id, text in replies]
    print(render_report(summarize(outcomes)))
    print()


def main() -> None:
    print("本地模拟：没有调用真实模型接口。")
    run_case("场景 A：多块汇总，其中一块 JSON 失败", SIMULATED)
    run_case(
        "场景 B：全部块成功，且都没有报告问题",
        [("chunk-empty-1", '{"findings":[]}'), ("chunk-empty-2", '{"findings":[]}')],
    )
    run_case(
        "场景 C：有块失败，成功块没有报告问题",
        [("chunk-empty-1", '{"findings":[]}'), ("chunk-broken", '{"findings":[')],
    )
    run_case(
        "场景 D：全部块都失败",
        [("chunk-broken-1", "不是 JSON"), ("chunk-broken-2", '{"findings":[')],
    )


if __name__ == "__main__":
    main()
~~~

### 5.3 本次实际运行结果

下面是编写本页时实际运行上面脚本得到的输出。退出码为 0。脚本打印了「本地模拟：没有调用真实模型接口。」

```text
本地模拟：没有调用真实模型接口。
============================================================
场景 A：多块汇总，其中一块 JSON 失败
# 代码审查报告

- 状态：partial
- 整体风险：critical
- 审查是否完整：否
- 结论：已经留下问题，但还有块没审完。报告要同时写出问题和未完成的块。

## 正式问题（位置已落到本次 Diff）
- src/main/java/demo/OrderController.java:42 [high] sql_injection — 字符串拼接 SQL。建议：改用预编译参数，不要把用户输入拼进语句（来自 chunk-01）
- src/main/java/demo/UserService.java:12 [critical] hardcoded_secret — 代码里写了密钥。建议：改从环境变量读取（来自 chunk-04）

## 待人工复核（文件在 Diff 中，行号未命中）
- src/main/java/demo/OrderController.java:40 [medium] logic_error — 分支条件可疑（来自 chunk-04）

## 被拦截的文件幻觉
- chunk-04 GhostDao.java:8 resource_leak 文件不在本次 Diff 中，已拦截

## 去重记录
- 精确键去重：保留 chunk-01，丢掉 chunk-02，src/main/java/demo/OrderController.java:42 sql_injection
- 邻近行去重：保留 chunk-01:42，丢掉 chunk-02:43，src/main/java/demo/OrderController.java sql_injection

## 失败的块
- chunk-05

## 单块处理记录
- chunk-01 第 0 条类别 'SQL-Injection' 归一为 sql_injection
- chunk-03: findings 为空，表示这一块没有报告问题
- chunk-04 第 1 条未通过校验，已丢弃：未知类别: 'style_nit'
- chunk-05: JSON 无法解析，这一块失败，不能当成没有问题：Expecting ',' delimiter: line 1 column 92 (char 91)

============================================================
场景 B：全部块成功，且都没有报告问题
# 代码审查报告

- 状态：completed
- 整体风险：none
- 审查是否完整：是
- 结论：全部块都成功，并且没有留下问题。可以写「本次没有报告问题」。

## 正式问题（位置已落到本次 Diff）
- （无）

## 待人工复核（文件在 Diff 中，行号未命中）
- （无）

## 被拦截的文件幻觉
- （无）

## 去重记录
- （无）

## 失败的块
- （无）

## 单块处理记录
- chunk-empty-1: findings 为空，表示这一块没有报告问题
- chunk-empty-2: findings 为空，表示这一块没有报告问题

============================================================
场景 C：有块失败，成功块没有报告问题
# 代码审查报告

- 状态：partial
- 整体风险：unknown
- 审查是否完整：否
- 结论：有块失败，成功块也没有留下问题。不能写「没有问题」，只能写「结果不完整」。

## 正式问题（位置已落到本次 Diff）
- （无）

## 待人工复核（文件在 Diff 中，行号未命中）
- （无）

## 被拦截的文件幻觉
- （无）

## 去重记录
- （无）

## 失败的块
- chunk-broken

## 单块处理记录
- chunk-empty-1: findings 为空，表示这一块没有报告问题
- chunk-broken: JSON 无法解析，这一块失败，不能当成没有问题：回复里找不到 JSON 对象

============================================================
场景 D：全部块都失败
# 代码审查报告

- 状态：failed
- 整体风险：unknown
- 审查是否完整：否
- 结论：全部块都失败。不能写「没有问题」。

## 正式问题（位置已落到本次 Diff）
- （无）

## 待人工复核（文件在 Diff 中，行号未命中）
- （无）

## 被拦截的文件幻觉
- （无）

## 去重记录
- （无）

## 失败的块
- chunk-broken-1
- chunk-broken-2

## 单块处理记录
- chunk-broken-1: JSON 无法解析，这一块失败，不能当成没有问题：回复里找不到 JSON 对象
- chunk-broken-2: JSON 无法解析，这一块失败，不能当成没有问题：回复里找不到 JSON 对象
```

对照着看：

- 场景 A 的状态是 `partial`，因为 `chunk-05` 失败。整体风险是 `critical`，来自已经留下的密钥问题。
- 场景 B 全部成功且没有问题，状态 `completed`，风险 `none`，结论允许写「本次没有报告问题」。
- 场景 C 成功块没有问题，但另一块失败，状态 `partial`，风险 `unknown`，结论明确说不能写「没有问题」。
- 场景 D 全部失败，状态 `failed`，风险 `unknown`。

## 6. 边界与踩坑

下面每条都是把单块结果接到汇总、再写成报告时会碰到的点。没有把它们写成某一次线上事故。

1. **失败块被改写成空数组。** 汇总层会以为这一块成功且没有问题。失败必须带着 `failed` 交过去。
2. **一块里有一条未知类别，就把整块标成失败。** 同一块里的其他合法条目会被一起丢掉。未知类别只丢那一条。
3. **先去重，再归一类别。** 别名对不上，重复条目会留下来。
4. **报告只打印正式问题。** 待复核、被拦截的幻觉、去重记录和失败块如果消失，读者会以为审查已经完整。
5. **部分失败且没有留下问题时，把风险写成 `none`。** `none` 的意思是「看完了，没有报告问题」。没看完时应该是 `unknown`。
6. **再调用一次模型来写总结。** 模型可能把 `partial` 说成「未发现明显问题」。最终报告用确定性代码生成。
7. **把 `verified` 当成结论正确。** 落地只说明位置对得上本次 Diff。问题是否属实，还要靠审查标准和人工复核。
8. **路径写法不一致。** `OrderController.java` 和 `src/main/java/demo/OrderController.java` 是两个字符串。今天示例要求 finding 使用与索引表相同的完整路径。
9. **成功块里的条目全部被当成幻觉拦截后，结论写成没有问题，却不列出拦截记录。** 这些条目不是本次 Diff 里确认的问题，但拦截记录必须留在报告里，方便人判断模型是不是在编文件名。
10. **把本地模拟回复当成模型已经审查过真实 Diff。** 今天的示例只确认这条串联管道和报告规则。

## 7. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 2 节，用自己的话写出单块交给汇总层的三种情况。
2. 阅读第 3 节，按顺序说出从解析到生成报告的步骤，并说明为什么最终报告不要再交给模型重写。
3. 阅读第 4 节，说明什么时候可以写「本次没有报告问题」。
4. 在虚拟环境中安装 Pydantic v2，运行第 5 节示例，按 5.3 的四个场景核对状态和结论。
5. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
6. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
7. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个本地可运行的脚本：
   - 能处理内置的多块模拟回复，先取出 JSON、归一已知别名、用 Pydantic 校验，再做行号落地和去重。
   - 成功块和失败块分开交给汇总。解析失败、缺少 `findings`、`findings` 不是数组时，这一块是失败，不能当成空的 `findings`。
   - 未知类别只丢弃该条并留下记录，同一块里的其他合法条目保留。
   - 文件不在 Diff 索引中的条目被拦截并记录；文件在、行号未命中的条目进入待复核。
   - 生成一份报告，至少包含：状态、整体风险、正式问题、待复核、被拦截记录、去重记录、失败的块。
   - 至少覆盖三个场景：全部成功且没有问题；部分失败且成功块没有问题；存在失败块且已经留下问题。全部失败可以作为第四个场景。
   - 部分失败或全部失败时，结论不能写成「没有问题」。
   - 运行时写明这是本地模拟，没有调用真实模型接口。
2. **工程规范。** 带类型标注。解析用 `json.loads`，校验用 Pydantic，不要用 `eval`。最终报告由 Python 代码生成，不要再调用模型改写结论。`.venv/` 和 `.env` 不被提交。作业文件里不出现密钥。
3. **边界处理。** 丢弃、拦截和去重掉的条目不能静默消失。空数组合法，表示这一块没有报告问题；它和解析失败不是同一种结果。一块里部分条目失败时，不要把整块标成失败。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. 单块结果交给汇总层时，成功且 `findings` 为空，和这一块解析失败，分别表示什么？如果把失败改写成空数组，最终报告会错在哪里？
2. 为什么最终审查报告要用确定性代码生成，而不是再让模型总结一次？
3. 什么情况下整体风险可以是 `none`？部分失败且没有留下问题时，为什么应该是 `unknown`？

## 编写时的验证记录

这一节只记录编写本页时实际跑过的结果。脚本没有调用真实模型。第 5.2 节代码与本次运行的脚本一致，退出码 0，输出见第 5.3 节。

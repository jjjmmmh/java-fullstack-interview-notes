# 第 2 周第 11 天：从 Diff 文件走到最终报告，命令行入口、跳过文件记账与退出码

- 日期：2026-12-27
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 2 周第 10 天](../day-10/README.md)

Day 7 已经能读 Unified Diff，并把锁文件、二进制文件和生成目录记成跳过。Day 8 到 Day 10 已经能把多块模拟审查结果归一、落地、去重，并写成最终报告。今天把这两头接起来：从一份本地 Diff 文件出发，先决定哪些文件送审，再把每一块的模拟回复走完 Day 10 的报告规则，最后同时给出给人看的 Markdown、给程序看的 JSON，以及一个退出码。

今天仍然不调用真实模型。每一块的「模型回复」是脚本按文件路径准备好的模拟文本。这样你能把入口、过滤和报告的交接看清楚，而不会把一次模型波动误当成管道错误。

## 今天结束时你手里有什么

1. 你能用大白话讲清命令行入口是什么：它是小工具对外的那扇门，负责读参数、读文件，并在输入不对时停下来。
2. 你能说明为什么 Day 7 跳过的文件必须出现在 Day 10 的最终报告里。
3. 你能区分三种停法：输入错误、审查不完整、审查完整但报告里可能仍有问题。
4. 你能说明 Markdown 和 JSON 为什么必须从同一份结构化结果生成。
5. 你读过并能运行今天的本地示例。它不访问网络。
6. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1 阶段（第 1–2 周：LLM 与 Prompt 基础，交付结构化「代码审查」小工具）的第 11 天。总览在 [学习线入口](../../README.md)。

**为什么今天做入口，而不是再加一种审查规则。** 前几天的示例把 Diff 和模拟回复写在脚本里面。人要使用这个小工具时，材料通常在磁盘上的一份 `.diff` 文件里。如果入口不检查文件是否存在、是否为空、是不是 Unified Diff，后面的报告可能建立在一份根本没读到的材料上。

**和前几天的关系。**

- Day 7：解析 Diff，过滤不宜送审的文件，并记账。今天沿用「跳过可以，但必须记账」。
- Day 9：别名归一，未知类别只丢一条，解析失败的块标记为失败。
- Day 10：失败块不能改写成空的 `findings`；部分失败时结论不能写成「没有问题」；最终报告由代码生成。

**边界。** 今天的行号索引从这份 Diff 现场算出来，不再使用 Day 10 示例里写死的索引表。今天按文件分块，一块对应一个送审文件，不重新展开 Day 7 的 Token 预算截断。示例没有调用真实模型接口。

## 2. 命令行入口是什么

**是什么。** 命令行入口是程序启动后最先执行的那一段。它看你在命令后面写了哪些参数，例如 `--diff-file sample.diff`，然后决定读哪个文件、用哪组模拟回复、报告写到哪里。

对照 Java：这很像 `main(String[] args)`。`args` 还不是业务结果。它只是告诉程序这次要处理哪一份输入。

**为什么要先检查输入。** 文件不存在、文件是空的、文件里没有 `diff --git`，这三件事都发生在审查开始之前。这时还没有「块」，也没有「模型回复」。如果程序继续往下走，并打印一份空报告，读者会以为审查做过了，只是没有发现问题。

今天把这类情况叫做**输入错误**，退出码定为 `2`。它和「审查做了，但没做完」不是同一件事。

**一个具体例子。**

```bash
python day11_example.py --diff-file sample.diff --out-dir out-file
python day11_example.py --scenario issues
python day11_example.py --diff-file no-such.diff
```

第一条从磁盘读 Diff。第二条使用脚本内置样例，方便没有现成 Diff 文件时先把流程跑通。第三条找不到文件，应该在审查前停止。

## 3. 跳过的文件为什么必须进入最终报告

**是什么。** 跳过，是程序决定不把这个文件送给审查。锁文件、二进制图片、`target/` 里的生成文件，常常属于这一类。跳过不等于这些文件已经检查过，并且没有问题。

**为什么报告里要留一栏。** Day 10 的报告已经分开写正式问题、待复核、拦截记录和失败块。如果跳过的文件不出现，读者只看到「本次没有报告问题」，会以为 Diff 里的每个文件都看过了。锁文件没被看，图片也没被看，这句话就说大了。

还有一种更极端的情况：Diff 里只有锁文件和生成文件，一个可审查的源码文件都没有。这时没有任何审查块。状态不能写成 `completed`，结论也不能写成「本次没有报告问题」。今天把这种状态叫做 `no_reviewable_files`，整体风险是 `unknown`，意思是：没有资格说风险是「没有」。

**边界。** 跳过的文件不进入行号索引。如果某条模拟意见指向一个被跳过的文件，今天按「不在本次可审查 Diff 中」拦截。这只说明它没有落在送审文件的有效行号上，不说明那个被跳过的文件本身没有问题。

## 4. 同一份结果，两种写法，再加一个退出码

流水线顺序固定：

1. 读取并检查 Diff 文件，或读取内置场景。
2. 解析每个文件，收集新文件一侧的行号。
3. 过滤。跳过的文件进入 `skipped_files`，其余文件各成一块。
4. 给每一块配上模拟回复。没有对应回复时，这一块失败，不能当成没有问题。
5. 解析 JSON，归一类别和严重级别，用 Pydantic 校验。
6. 用这份 Diff 算出来的行号做落地，再去重。
7. 决定状态、整体风险和结论。
8. 从同一份结果生成 Markdown 和 JSON。
9. 按状态给出退出码。

**为什么要 JSON。** Markdown 给人读。后面的程序，例如以后要把报告存档、统计或接到别的检查里，更适合读字段固定的 JSON。如果 Markdown 和 JSON 各算各的，两边可能一个写 `completed`，另一个写 `partial`。所以先得到一个结果对象，再分别排版。

**退出码是什么。** 退出码是程序结束时交给操作系统的一个整数。命令行里的后续步骤可以用它判断这次运行怎么结束。它不是报告正文。

今天约定：

| 退出码 | 意思 | 不能理解成 |
| --- | --- | --- |
| `0` | 审查完整，状态是 `completed` | 没有发现问题。完整审查仍然可能留下 high 问题 |
| `1` | 审查不完整：`partial`、`failed` 或 `no_reviewable_files` | 输入文件坏了 |
| `2` | 输入错误：没给文件、文件不存在、文件为空、不是 Unified Diff | 代码没有问题 |

**为什么 0 不能表示「没有问题」。** 退出码只有一个数字，装不下问题列表、跳过文件和失败块。调用方如果只看见 0 就放行，会漏掉报告里已经写明的问题。0 只说明：该看的块都得到了可解析的结果。问题在不在，要读报告。

## 5. 可运行的完整 Python 示例

### 5.1 运行前准备

在 `agent-study/` 下使用虚拟环境。需要 Pydantic v2：

```bash
python -m pip install "pydantic>=2"
```

把下面的示例保存为本地文件后运行。不要把虚拟环境或密钥提交进仓库。今天的示例不读取 API Key。

```bash
python day11_example.py --scenario issues --out-dir out-issues
python day11_example.py --scenario clean
python day11_example.py --scenario partial
python day11_example.py --scenario skipped-all
python day11_example.py --diff-file sample.diff --out-dir out-file
```

### 5.2 完整示例代码

~~~python
"""Day 11 本地示例：从一份 Unified Diff 走到最终审查报告。

不访问网络，不调用真实模型。每个待审查块对应的「模型回复」是脚本内置的模拟文本。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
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

LOCKFILE_NAMES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "pipfile.lock",
    "cargo.lock",
    "composer.lock",
    "go.sum",
}
SKIP_DIR_NAMES = {"dist", "build", "target", "node_modules", "out"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".zip", ".jar", ".class"}
HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

SAMPLE_DIFF = """diff --git a/src/main/java/demo/OrderController.java b/src/main/java/demo/OrderController.java
index 3333333..4444444 100644
--- a/src/main/java/demo/OrderController.java
+++ b/src/main/java/demo/OrderController.java
@@ -40,5 +41,6 @@ public class OrderController {
     public List<Order> search(String keyword) {
-        return repo.findAll();
+        String sql = "select * from orders where name = '" + keyword + "'";
+        return jdbc.query(sql);
     }
 }
diff --git a/src/main/java/demo/UserService.java b/src/main/java/demo/UserService.java
index 1111111..2222222 100644
--- a/src/main/java/demo/UserService.java
+++ b/src/main/java/demo/UserService.java
@@ -10,7 +10,8 @@ public class UserService {
     public User find(HttpServletRequest req) {
         String id = req.getParameter("id");
-        String sql = "select * from users where id = " + id;
+        String sql = "select * from users where id = ?";
         return jdbc.query(sql, id);
     }
 }
diff --git a/package-lock.json b/package-lock.json
index 5555555..6666666 100644
--- a/package-lock.json
+++ b/package-lock.json
@@ -1,3 +1,3 @@
 {
-  "lockfileVersion": 2
+  "lockfileVersion": 3
 }
diff --git a/assets/logo.png b/assets/logo.png
index aaaaaaa..bbbbbbb 100644
Binary files a/assets/logo.png and b/assets/logo.png differ
"""

LOCK_ONLY_DIFF = """diff --git a/package-lock.json b/package-lock.json
index 5555555..6666666 100644
--- a/package-lock.json
+++ b/package-lock.json
@@ -1,3 +1,3 @@
 {
-  "lockfileVersion": 2
+  "lockfileVersion": 3
 }
diff --git a/target/generated/Stub.java b/target/generated/Stub.java
new file mode 100644
index 0000000..9999999
--- /dev/null
+++ b/target/generated/Stub.java
@@ -0,0 +1,2 @@
+public class Stub {
+}
"""

REPLIES_NORMAL: dict[str, str] = {
    "src/main/java/demo/OrderController.java": json.dumps(
        {
            "findings": [
                {
                    "file_path": "src/main/java/demo/OrderController.java",
                    "line": 42,
                    "category": "SQL-Injection",
                    "severity": "high",
                    "title": "关键字被拼进 SQL",
                    "suggestion": "改成参数绑定",
                },
                {
                    "file_path": "src/main/java/demo/Missing.java",
                    "line": 3,
                    "category": "logic_error",
                    "severity": "low",
                    "title": "引用了本次 Diff 没有的文件",
                    "suggestion": "核对路径",
                },
            ]
        },
        ensure_ascii=False,
    ),
    "src/main/java/demo/UserService.java": json.dumps({"findings": []}, ensure_ascii=False),
}

REPLIES_PARTIAL: dict[str, str] = {
    "src/main/java/demo/OrderController.java": REPLIES_NORMAL["src/main/java/demo/OrderController.java"],
    "src/main/java/demo/UserService.java": "这一块没有给出 JSON",
}

REPLIES_CLEAN: dict[str, str] = {
    "src/main/java/demo/OrderController.java": json.dumps({"findings": []}, ensure_ascii=False),
    "src/main/java/demo/UserService.java": json.dumps({"findings": []}, ensure_ascii=False),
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


class SkippedFile(BaseModel):
    path: str
    reason: str


class Chunk(BaseModel):
    chunk_id: str
    path: str
    lines: set[int]


class InputError(Exception):
    """命令行输入不能开始审查。"""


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
    fence = chr(96) * 3
    if stripped.startswith(fence):
        lines = stripped.splitlines()
        if lines and lines[0].startswith(fence):
            lines = lines[1:]
        if lines and lines[-1].strip() == fence:
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start < 0 or end < 0 or end <= start:
        raise ValueError("回复里找不到 JSON 对象")
    return stripped[start : end + 1]


def strip_ab_prefix(path: str) -> str:
    if path.startswith("a/") or path.startswith("b/"):
        return path[2:]
    return path


def parse_git_paths(git_line: str) -> tuple[str, str]:
    prefix = "diff --git "
    if not git_line.startswith(prefix):
        return "", ""
    rest = git_line[len(prefix) :]
    if " b/" not in rest:
        return "", ""
    left, right = rest.split(" b/", 1)
    old_path = left[2:] if left.startswith("a/") else left
    return old_path, right


class FileDiff:
    def __init__(self, git_line: str) -> None:
        self.git_line = git_line
        self.old_path = ""
        self.new_path = ""
        self.is_binary = False
        self.is_deleted = False
        self.new_lines: set[int] = set()

    def path(self) -> str:
        if self.new_path and self.new_path != "/dev/null":
            return strip_ab_prefix(self.new_path)
        if self.old_path and self.old_path != "/dev/null":
            return strip_ab_prefix(self.old_path)
        old_path, new_path = parse_git_paths(self.git_line)
        return new_path or old_path or "(unknown)"


def parse_unified_diff(diff_text: str) -> list[FileDiff]:
    files: list[FileDiff] = []
    current: FileDiff | None = None
    new_cursor: int | None = None
    for raw in diff_text.splitlines():
        if raw.startswith("diff --git "):
            current = FileDiff(raw)
            files.append(current)
            new_cursor = None
            continue
        if current is None:
            continue
        if raw.startswith("Binary files ") or raw.startswith("GIT binary patch"):
            current.is_binary = True
            continue
        if raw.startswith("deleted file mode"):
            current.is_deleted = True
            continue
        if raw.startswith("--- "):
            current.old_path = raw[4:].strip()
            continue
        if raw.startswith("+++ "):
            current.new_path = raw[4:].strip()
            if current.new_path == "/dev/null":
                current.is_deleted = True
            continue
        header = HUNK_HEADER_RE.match(raw)
        if header:
            new_cursor = int(header.group(3))
            continue
        if new_cursor is None:
            continue
        if raw.startswith("\\"):
            continue
        if raw.startswith("-"):
            continue
        if raw.startswith("+") or raw.startswith(" ") or raw == "":
            current.new_lines.add(new_cursor)
            new_cursor += 1
    return files


def skip_reason(file_diff: FileDiff) -> str | None:
    path = file_diff.path()
    name = path.rsplit("/", 1)[-1].lower()
    parts = path.split("/")
    if file_diff.is_binary or Path(path).suffix.lower() in BINARY_SUFFIXES:
        return "二进制文件，不送审"
    if file_diff.is_deleted:
        return "文件被删除，新文件一侧没有可审查的行"
    if name in LOCKFILE_NAMES:
        return "锁文件，不送审"
    if any(part in SKIP_DIR_NAMES for part in parts[:-1]):
        return "生成目录中的文件，不送审"
    if name.endswith(".min.js") or name.endswith(".min.css"):
        return "压缩产物，不送审"
    return None


def split_reviewable(files: list[FileDiff]) -> tuple[list[Chunk], list[SkippedFile]]:
    chunks: list[Chunk] = []
    skipped: list[SkippedFile] = []
    for file_diff in files:
        reason = skip_reason(file_diff)
        path = file_diff.path()
        if reason is not None:
            skipped.append(SkippedFile(path=path, reason=reason))
            continue
        chunks.append(
            Chunk(
                chunk_id=f"chunk-{len(chunks) + 1:02d}",
                path=path,
                lines=set(file_diff.new_lines),
            )
        )
    return chunks, skipped


class ChunkOutcome(BaseModel):
    chunk_id: str
    path: str
    status: Literal["ok", "failed"]
    findings: list[Finding] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def parse_chunk(chunk: Chunk, model_text: str) -> ChunkOutcome:
    notes: list[str] = []
    try:
        payload = json.loads(extract_json_object(model_text))
    except (ValueError, json.JSONDecodeError) as exc:
        return ChunkOutcome(
            chunk_id=chunk.chunk_id,
            path=chunk.path,
            status="failed",
            notes=[f"{chunk.chunk_id} ({chunk.path}): JSON 无法解析，这一块失败，不能当成没有问题：{exc}"],
        )
    if not isinstance(payload, dict):
        return ChunkOutcome(
            chunk_id=chunk.chunk_id,
            path=chunk.path,
            status="failed",
            notes=[f"{chunk.chunk_id}: JSON 顶层必须是对象，这一块失败"],
        )
    raw_findings = payload.get("findings")
    if raw_findings is None:
        return ChunkOutcome(
            chunk_id=chunk.chunk_id,
            path=chunk.path,
            status="failed",
            notes=[f"{chunk.chunk_id}: 缺少 findings，这一块失败，不能当成没有问题"],
        )
    if not isinstance(raw_findings, list):
        return ChunkOutcome(
            chunk_id=chunk.chunk_id,
            path=chunk.path,
            status="failed",
            notes=[f"{chunk.chunk_id}: findings 不是数组，这一块失败"],
        )

    kept: list[Finding] = []
    for index, item in enumerate(raw_findings):
        if not isinstance(item, dict):
            notes.append(f"{chunk.chunk_id} 第 {index} 条不是对象，已丢弃")
            continue
        try:
            if "category" not in item or "severity" not in item:
                raise ValueError("缺少 category 或 severity")
            category = normalize_category(str(item["category"]))
            severity = normalize_severity(str(item["severity"]))
            if category != str(item["category"]).strip():
                notes.append(f"{chunk.chunk_id} 第 {index} 条类别 {item['category']!r} 归一为 {category}")
            candidate = dict(item)
            candidate["category"] = category
            candidate["severity"] = severity
            candidate["chunk_id"] = chunk.chunk_id
            kept.append(Finding.model_validate(candidate))
        except (ValueError, ValidationError) as exc:
            notes.append(f"{chunk.chunk_id} 第 {index} 条未通过校验，已丢弃：{exc}")
    if not raw_findings:
        notes.append(f"{chunk.chunk_id} ({chunk.path}): findings 为空，表示这一块没有报告问题")
    return ChunkOutcome(chunk_id=chunk.chunk_id, path=chunk.path, status="ok", findings=kept, notes=notes)


def ground(finding: Finding, index: dict[str, set[int]]) -> Literal["verified", "unverified_line", "dropped_hallucination"]:
    lines = index.get(finding.file_path)
    if lines is None:
        return "dropped_hallucination"
    if finding.line not in lines:
        return "unverified_line"
    return "verified"


def better(left: Finding, right: Finding) -> Finding:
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
        winner = better(kept, finding)
        loser = finding if winner is kept else kept
        exact[key] = (winner, kept_state)
        drops.append(
            f"精确键去重：保留 {winner.chunk_id}，丢掉 {loser.chunk_id}，{finding.file_path}:{finding.line} {finding.category}"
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
                winner = better(prev, finding)
                loser = finding if winner is prev else prev
                kept_rows[index] = (winner, prev_state)
                drops.append(
                    f"邻近行去重：保留 {winner.chunk_id}:{winner.line}，丢掉 {loser.chunk_id}:{loser.line}，{finding.file_path} {finding.category}"
                )
                merged = True
                break
        if not merged:
            kept_rows.append((finding, state))
    return kept_rows, drops


def finding_dict(finding: Finding, state: str) -> dict[str, object]:
    return {
        "chunk_id": finding.chunk_id,
        "file_path": finding.file_path,
        "line": finding.line,
        "category": finding.category,
        "severity": finding.severity,
        "title": finding.title,
        "suggestion": finding.suggestion,
        "grounding": state,
    }


def build_report(
    outcomes: list[ChunkOutcome],
    skipped: list[SkippedFile],
    index: dict[str, set[int]],
) -> dict[str, object]:
    notes: list[str] = []
    failed: list[str] = []
    grounded: list[tuple[Finding, str]] = []
    dropped: list[str] = []
    ok_count = 0

    for outcome in outcomes:
        notes.extend(outcome.notes)
        if outcome.status == "failed":
            failed.append(f"{outcome.chunk_id} ({outcome.path})")
            continue
        ok_count += 1
        for finding in outcome.findings:
            state = ground(finding, index)
            if state == "dropped_hallucination":
                dropped.append(
                    f"{finding.chunk_id} {finding.file_path}:{finding.line} {finding.category} 文件不在本次可审查 Diff 中，已拦截"
                )
                continue
            grounded.append((finding, state))

    kept, drops = dedup(grounded)
    verified = [finding_dict(item, state) for item, state in kept if state == "verified"]
    unverified = [finding_dict(item, state) for item, state in kept if state == "unverified_line"]

    if not outcomes:
        status = "no_reviewable_files"
    elif ok_count == len(outcomes):
        status = "completed"
    elif ok_count == 0:
        status = "failed"
    else:
        status = "partial"

    ranked = verified + unverified
    if ranked:
        risk = max((str(item["severity"]) for item in ranked), key=lambda name: SEVERITY_RANK[name])
    elif status == "completed":
        risk = "none"
    else:
        risk = "unknown"

    if status == "no_reviewable_files":
        conclusion = "没有可审查的源码文件。跳过的文件没有被审查，不能写成本次没有问题。"
    elif status == "failed":
        conclusion = "全部待审查块都失败了，不能写成本次没有问题。"
    elif status == "partial" and not ranked:
        conclusion = "结果不完整。成功的块没有留下问题，但仍有块失败，不能写成本次没有问题。"
    elif status == "partial":
        conclusion = "结果不完整。下面列出已经留下的问题，以及失败的块。"
    elif not ranked:
        conclusion = "本次没有报告问题。"
    else:
        conclusion = "审查完成，下面列出留下的问题。"

    return {
        "status": status,
        "overall_risk": risk,
        "review_complete": status == "completed",
        "conclusion": conclusion,
        "verified_findings": verified,
        "unverified_findings": unverified,
        "dropped_hallucinations": dropped,
        "dedup_records": drops,
        "failed_chunks": failed,
        "skipped_files": [item.model_dump() for item in skipped],
        "chunk_notes": notes,
        "simulated": True,
    }


def render_markdown(report: dict[str, object]) -> str:
    def lines_of(items: object, empty: str) -> list[str]:
        rows = items if isinstance(items, list) else []
        if not rows:
            return [f"- {empty}"]
        rendered: list[str] = []
        for item in rows:
            if isinstance(item, dict) and "file_path" in item and "line" in item:
                rendered.append(
                    f"- {item['file_path']}:{item['line']} [{item['severity']}] {item['category']} {item['title']}"
                )
            elif isinstance(item, dict) and "path" in item:
                rendered.append(f"- {item['path']}：{item['reason']}")
            else:
                rendered.append(f"- {item}")
        return rendered

    parts = [
        "# 代码审查报告",
        "",
        "说明：本次使用本地模拟回复，没有调用真实模型接口。",
        "",
        f"- 状态：{report['status']}",
        f"- 整体风险：{report['overall_risk']}",
        f"- 审查是否完整：{'是' if report['review_complete'] else '否'}",
        f"- 结论：{report['conclusion']}",
        "",
        "## 正式问题（位置已落到本次 Diff）",
        *lines_of(report["verified_findings"], "无"),
        "",
        "## 待人工复核（文件在 Diff 中，行号未命中）",
        *lines_of(report["unverified_findings"], "无"),
        "",
        "## 被拦截的文件幻觉",
        *lines_of(report["dropped_hallucinations"], "无"),
        "",
        "## 去重记录",
        *lines_of(report["dedup_records"], "无"),
        "",
        "## 失败的块",
        *lines_of(report["failed_chunks"], "无"),
        "",
        "## 跳过的文件",
        *lines_of(report["skipped_files"], "无"),
        "",
        "## 单块处理记录",
        *lines_of(report["chunk_notes"], "无"),
        "",
    ]
    return "\n".join(parts)


def exit_code_for(report: dict[str, object]) -> int:
    if report["status"] == "completed":
        return 0
    return 1


def load_diff(path: Path) -> str:
    if not path.exists():
        raise InputError(f"找不到 Diff 文件：{path}")
    if not path.is_file():
        raise InputError(f"Diff 路径不是文件：{path}")
    text = path.read_text(encoding="utf-8")
    if text.strip() == "":
        raise InputError(f"Diff 文件是空的：{path}")
    if "diff --git " not in text:
        raise InputError(f"文件里没有 Unified Diff 的 diff --git 头：{path}")
    return text


def review_diff(diff_text: str, replies: dict[str, str]) -> dict[str, object]:
    files = parse_unified_diff(diff_text)
    if not files:
        raise InputError("没有解析出任何文件")
    chunks, skipped = split_reviewable(files)
    index = {chunk.path: set(chunk.lines) for chunk in chunks}
    outcomes: list[ChunkOutcome] = []
    for chunk in chunks:
        model_text = replies.get(chunk.path)
        if model_text is None:
            outcomes.append(
                ChunkOutcome(
                    chunk_id=chunk.chunk_id,
                    path=chunk.path,
                    status="failed",
                    notes=[f"{chunk.chunk_id} ({chunk.path}): 没有对应的模拟回复，这一块失败，不能当成没有问题"],
                )
            )
            continue
        outcomes.append(parse_chunk(chunk, model_text))
    return build_report(outcomes, skipped, index)


def scenario_bundle(name: str) -> tuple[str, dict[str, str]]:
    if name == "issues":
        return SAMPLE_DIFF, REPLIES_NORMAL
    if name == "clean":
        return SAMPLE_DIFF, REPLIES_CLEAN
    if name == "partial":
        return SAMPLE_DIFF, REPLIES_PARTIAL
    if name == "skipped-all":
        return LOCK_ONLY_DIFF, {}
    raise InputError(f"未知场景：{name}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Day 11：从 Diff 文件生成结构化审查报告（本地模拟）")
    parser.add_argument("--diff-file", type=Path, help="本地 Unified Diff 文件")
    parser.add_argument(
        "--scenario",
        choices=["issues", "clean", "partial", "skipped-all"],
        help="使用内置样例。不传 --diff-file 时必须指定场景",
    )
    parser.add_argument("--out-dir", type=Path, help="把 report.md 和 report.json 写到这个目录")
    args = parser.parse_args(argv)

    print("本地模拟：没有调用真实模型接口。")
    try:
        if args.diff_file is not None:
            diff_text = load_diff(args.diff_file)
            replies = REPLIES_NORMAL
            if args.scenario == "clean":
                replies = REPLIES_CLEAN
            elif args.scenario == "partial":
                replies = REPLIES_PARTIAL
        elif args.scenario is not None:
            diff_text, replies = scenario_bundle(args.scenario)
        else:
            raise InputError("请提供 --diff-file，或用 --scenario 选择内置样例")
        report = review_diff(diff_text, replies)
    except InputError as exc:
        print(f"输入错误：{exc}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("输入错误：Diff 文件不是 UTF-8 文本", file=sys.stderr)
        return 2

    markdown = render_markdown(report)
    print(markdown)
    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        (args.out_dir / "report.md").write_text(markdown, encoding="utf-8")
        (args.out_dir / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"已写入 {args.out_dir / 'report.md'} 和 {args.out_dir / 'report.json'}")
    code = exit_code_for(report)
    print(f"退出码：{code}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
~~~

### 5.3 本次实际运行结果

编写本页时，在 Python 3.13.5 和 Pydantic v2 下实际运行了上面的脚本。没有调用真实模型接口。

**场景 issues。** 退出码 0。状态 `completed`，整体风险 `high`。正式问题是 `src/main/java/demo/OrderController.java:42` 的 `sql_injection`。模拟回复里的类别 `SQL-Injection` 被归一成 `sql_injection`。`src/main/java/demo/Missing.java` 被拦截。跳过的文件是 `package-lock.json`（锁文件）和 `assets/logo.png`（二进制文件）。`UserService.java` 这一块的 `findings` 为空，记录里写明这一块没有报告问题。

**场景 clean。** 退出码 0。状态 `completed`，整体风险 `none`，结论是「本次没有报告问题。」跳过的锁文件和二进制文件仍然列在「跳过的文件」里。

**场景 partial。** 退出码 1。状态 `partial`，整体风险 `high`，审查是否完整为否。正式问题仍然保留 OrderController 第 42 行。失败的块是 `chunk-02 (src/main/java/demo/UserService.java)`，原因是回复里找不到 JSON 对象。结论写的是结果不完整，没有写成没有问题。

**场景 skipped-all。** 退出码 1。状态 `no_reviewable_files`，整体风险 `unknown`。跳过的文件是 `package-lock.json` 和 `target/generated/Stub.java`。结论是没有可审查的源码文件，不能写成本次没有问题。

**从文件读取。** 把内置样例 Diff 写成 `sample.diff` 后，用 `--diff-file sample.diff` 运行，结果与场景 issues 相同，退出码 0，并写出 `report.md` 和 `report.json`。JSON 里的 `status` 是 `completed`，`overall_risk` 是 `high`，`simulated` 是 `true`。

**输入错误。** 下面三次都在标准错误里写出输入错误，退出码都是 2：

- `--diff-file no-such.diff`：找不到 Diff 文件。
- 空文件：Diff 文件是空的。
- 内容为 `hello` 的文本：文件里没有 Unified Diff 的 `diff --git` 头。

## 6. 边界与踩坑

下面每条都是把 Diff 文件接到最终报告时会碰到的点。没有把它们写成某一次线上事故。

1. **文件不存在时仍打印一份空报告。** 空报告看起来像「审过了，没有问题」。输入错误应在审查前停止，退出码用 2。
2. **跳过的文件不记账。** 报告会显得每个文件都检查过。
3. **全部文件都被跳过时，状态写成 completed，风险写成 none。** 没有任何源码被审查，不能说没有问题。
4. **退出码 0 被当成没有问题。** 0 只表示审查完整。high 问题仍然可以留在报告里。
5. **Markdown 和 JSON 分开计算。** 两边的状态可能不一致。先得到一份结果，再分别输出。
6. **行号索引继续用上一天写死的表。** 换了一份 Diff，旧表里的行号会对不上。索引要从当前 Diff 的新文件一侧计算。
7. **某一块没有模拟回复时，跳过这一块。** 没回复不等于没问题。这一块应记为失败。
8. **把本地模拟回复当成模型已经审查过真实 Diff。** 今天确认的是入口、过滤记账、报告和退出码的交接。
9. **被跳过的文件后来出现在 finding 里，却被写成正式问题。** 它不在可审查索引里，应拦截并留下记录。

## 7. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 2 节，用自己的话说明命令行入口负责什么，以及哪些情况属于输入错误。
2. 阅读第 3 节，说明跳过的文件为什么必须出现在最终报告里。
3. 阅读第 4 节，说出退出码 0、1、2 各自表示什么，并说明为什么 0 不等于没有发现问题。
4. 在虚拟环境中安装 Pydantic v2，运行第 5 节示例，按 5.3 核对四个场景和三种输入错误。
5. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
6. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
7. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个本地可运行的命令行脚本：
   - 能从 `--diff-file` 读取本地 Unified Diff，也能用内置场景演示。
   - 能解析 Diff，过滤锁文件、二进制文件和生成目录，并把跳过的文件写进报告。
   - 行号索引来自当前 Diff，而不是一份与输入无关的写死表格。
   - 对每个送审块使用模拟回复，先解析、归一并用 Pydantic 校验，再做行号落地和去重。
   - 失败块不能被当成空的 `findings`。没有对应模拟回复的块也算失败。
   - 同时生成 Markdown 报告和 JSON 报告，两者来自同一份结果。报告至少包含：状态、整体风险、正式问题、待复核、被拦截记录、去重记录、失败的块、跳过的文件。
   - 至少覆盖：审查完整且留下问题；审查完整且没有报告问题；部分失败；全部文件被跳过。
   - 文件不存在、文件为空、内容不是 Unified Diff 时，不生成「没有问题」的报告，并以退出码 2 结束。
   - 审查完整时退出码为 0；审查不完整时退出码为 1。退出码 0 不表示没有发现问题。
   - 运行时写明这是本地模拟，没有调用真实模型接口。
2. **工程规范。** 带类型标注。解析用 `json.loads`，校验用 Pydantic，不要用 `eval`。最终报告由 Python 代码生成。`.venv/` 和 `.env` 不被提交。作业文件里不出现密钥。
3. **边界处理。** 跳过、丢弃、拦截和去重掉的内容不能静默消失。空数组合法，表示这一块没有报告问题；它和解析失败不是同一种结果。全部文件被跳过时，不能写成 `completed` 加「没有问题」。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. 为什么跳过的文件必须写进最终报告？如果 Diff 里的文件全部被跳过，为什么不能写「本次没有报告问题」？
2. Markdown 报告和 JSON 报告为什么要从同一份结构化结果生成？
3. 退出码 0 能不能理解成「没有发现问题」？输入错误和审查不完整为什么要使用不同的退出码？

## 编写时的验证记录

这一节只记录编写本页时实际跑过的结果。脚本没有调用真实模型。第 5.2 节代码与本次运行的脚本一致。四个场景、从文件读取，以及三种输入错误的退出码和结论见第 5.3 节。

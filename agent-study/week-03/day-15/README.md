# 第 3 周第 15 天：RAG 是什么，以及文档怎样变成带来源的切块

- 日期：2026-12-31
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 2 周第 14 天](../week-02/day-14/README.md)

前两周做的是「代码审查小工具」：输入一段 Diff，输出一份字段固定、可以核对的审查报告。今天开始第 3 周，也开始第 2 阶段：完整 RAG 搜索系统。这一阶段最后要交付的是「企业知识库 Agent」的第一版。

今天只走这条链路的前半段：

```text
文档解析 → 清洗 → 分块
```

Embedding、向量库、混合检索和生成，放到后面几天。今天不调用模型，也不需要 API Key。

## 今天结束时你手里有什么

1. 你能用大白话说明 RAG 是什么，以及它为什么不是「把整本手册塞进一次提问」。
2. 你能说明解析、清洗、分块各自做什么，以及每一步失败时为什么要记账。
3. 你能说明一块文字为什么必须带上来源：文件名，Markdown 的标题路径，或者 PDF 的页码。
4. 你能说明字符预算不是 Token 预算，今天的切块也还不是检索。
5. 你读过并能运行今天的本地示例，包括 `--self-check`。
6. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 3 周第 15 天，第 2 阶段（第 3–4 周：完整 RAG 搜索系统）的第一天。总览在 [学习线入口](../../README.md)。

**为什么从解析开始。** 知识库问答要先有「可以查的资料」。资料如果还是一整份 PDF，或者标题、页码、来源都丢了，后面的向量检索即使跑起来，也说不清答案来自哪一段。

**和前两周的关系。**

- Day 2 讲过 Token 和上下文窗口。今天会再次用到：窗口装不下整库文档，所以要先切块。
- Day 7 按 Diff 的文件和 Hunk 分块。今天分的是知识库文档，单位变成标题、页和字符预算。
- Day 14 要求交付物可以核对。今天同样要求：跳过的文件要留下原因，切块要能指回原文。

**边界。** 今天不做 Embedding，不选 Milvus、Qdrant 或 Chroma，也不生成回答。自检通过，只说明解析和切块符合今天写下的约定。

## 2. RAG 是什么，为什么要先处理文档

**是什么。** RAG 是 Retrieval-Augmented Generation，检索增强生成。可以把它想成开卷考试：

1. 先从你自己的资料里找出和问题相关的几段。这一步叫检索。
2. 把这几段放进本次请求。
3. 再让模型根据这些段落组织回答。这一步叫生成。

模型本身没有你公司的请假制度。它可能根据训练时见过的相似文字，写出一段听起来合理、但和你们制度不一致的话。RAG 的目的，是让回答有机会依据你提供的原文，并且事后能指出依据是哪一段。

**为什么不能把整份资料每次都放进 Prompt。**

- 上下文窗口有上限。文档一多，整库放不进去。
- 即使放得进去，无关段落也会挤占位置，费用和干扰都会上升。
- 文档会更新。如果回答不能指回某一段，你很难判断它用的是新内容还是旧内容。

**一个具体例子。** 员工问：「入职满一年有几天年假？」知识库里有一份《请假制度》。如果检索找到「年假」那一节，模型可以据此回答。如果这一节在切块时被切断，或者来源丢了，后面就很难核对答案。

**边界。** 检索到相关段落，不等于回答一定正确。模型仍可能漏看、改写错，或者引用了不该给这个用户看的文档。权限过滤和失败兜底是后面几天的内容。今天先保证：资料被拆开之后，每一块还知道自己从哪里来。

## 3. 解析：先把文件变成文字

**是什么。** 解析是把文件里的内容取出来，变成程序能继续处理的文字。Markdown 和 PDF 的取法不一样。

**Markdown。** Markdown 本身就是文本。解析时主要识别结构：

- `#`、`##` 开头的行通常是标题。
- 三个反引号包起来的是代码块。代码块里的 `#` 不是标题。
- 空行常常分隔段落。

**PDF。** PDF 是按页面排版的文件，里面不一定存着可以直接复制的文字。

- 文字型 PDF：页面里有文字绘制指令，解析器有机会抽出文字。
- 扫描件：页面往往是图片。看起来有字，抽出来却可能是空的。这种情况要记下来，不能当成「这份文档没有内容」。
- 中文 PDF 还依赖字体编码。今天的教学解析器只演示未压缩、内容是 ASCII 括号字符串的简单 PDF。它不是通用 PDF 库。真正处理中文 PDF 时，应使用专门的解析库，并检查抽出的文字是否乱码。

**为什么解析失败要单独记账。** 如果抽不出文字却继续往下走，后面的切块列表是空的。空列表很容易被误读成「知识库里没有相关规定」。其实只是这一份文件没有被读出来。

## 4. 清洗：去掉干扰，但不要洗掉含义

**是什么。** 清洗是把不影响含义的噪声去掉，让后面的切块更稳定。今天只做两件小事：

1. 去掉每行末尾多余的空白。
2. 把连续多个空行收成一个空行。

**为什么要克制。** 清洗不是改写。下面这些内容看起来乱，但可能有含义：

- 代码块里的缩进和符号。
- 表格里的分隔线。
- 标题文字本身。

如果为了「干净」把标题删掉，切块就失去了标题路径。页眉页脚在真实 PDF 里经常重复出现，后面可以再处理；今天的示例不假装已经识别了页眉页脚。

## 5. 分块：切小，但留下路标

**是什么。** 分块是把长文档切成较短的片段。每一片后面可以单独做 Embedding，也可以被检索命中。

今天的切法分两层：

1. Markdown 先按标题切开。同一节的文字尽量留在一起，并记下标题路径，例如 `请假制度 / 年假`。
2. 如果某一节仍然超过字符预算，再按字符窗口切开。相邻两块保留一小段重叠。

**为什么要重叠。** 一句话如果正好落在切口上，前一块只有前半句，后一块只有后半句。重叠让切口附近的文字在相邻块里再出现一次，降低「关键句被切断后两边都不完整」的机会。重叠不是越大越好。重叠如果大于或等于块大小，窗口可能无法向前推进。

**为什么要留下路标。** 一块至少应能回答：

- 它来自哪个文件。
- 它属于哪个标题路径，或者 PDF 的哪一页。
- 它在这一节里从哪个字符位置开始。

这些路标以后用来做引用溯源。今天还不生成带引用的答案，但路标要从现在开始留下。

**字符不是 Token。** Token 是模型读写文本时的计量单位。字符是人看到的字。同样一段中文，字符数和 Token 数通常不一样。今天用字符数当切块预算，只是为了在不调用模型的情况下把切块跑通。以后做 Embedding 时，还要按那个模型的限制重新检查长度。

## 6. 可运行的完整 Python 示例

### 6.1 运行前准备

这个示例只用 Python 标准库，不需要 Pydantic，也不需要 API Key。

在 `agent-study/` 下使用已有虚拟环境即可。把下面的示例保存为本地文件，例如 `day15_example.py`。它只用于阅读和运行，不是作业提交路径。作业仍然放在 [homework/](homework/)。

```bash
python day15_example.py --demo
python day15_example.py --self-check
python day15_example.py --file missing.md
python day15_example.py --demo --size 40 --overlap 40
```

### 6.2 完整示例代码

下面的代码与编写本页时实际运行的脚本一致。

~~~python
"""Day 15 本地示例：把 Markdown 和文字型 PDF 解析、清洗，再切成带来源的块。

今天不做 Embedding，也不写入向量库。
字符数不是 Token 数。这里的预算只是切块用的字符上限。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Chunk:
    chunk_id: str
    source: str
    kind: str
    heading_path: str
    page: int | None
    start_char: int
    text: str
    char_count: int
    truncated_overlap: bool


@dataclass
class Skipped:
    source: str
    reason: str


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def clean_text(text: str) -> str:
    """去掉行尾空白，把连续空行收成一个空行。不改代码含义，也不删除标题文字。"""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    cleaned: list[str] = []
    blank = False
    for line in lines:
        if line == "":
            if not blank and cleaned:
                cleaned.append("")
            blank = True
            continue
        cleaned.append(line)
        blank = False
    return "\n".join(cleaned).strip()


HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE = re.compile(r"^(\x60{3,}|~{3,})")


def split_markdown_sections(text: str) -> list[tuple[str, str]]:
    """按标题切开。代码块里的 # 不当成标题。"""
    sections: list[tuple[str, str]] = []
    path: list[str] = []
    current_heading = "(文首)"
    buf: list[str] = []
    in_fence = False
    fence_mark = ""

    def flush() -> None:
        body = "\n".join(buf).strip()
        if body:
            sections.append((current_heading, body))

    for line in text.split("\n"):
        fence = FENCE.match(line)
        if fence:
            mark = fence.group(1)[0]
            if not in_fence:
                in_fence = True
                fence_mark = mark
            elif mark == fence_mark:
                in_fence = False
                fence_mark = ""
            buf.append(line)
            continue
        heading = None if in_fence else HEADING.match(line)
        if heading:
            flush()
            buf = [line]
            level = len(heading.group(1))
            title = heading.group(2).strip()
            path = path[: level - 1]
            path.append(title)
            current_heading = " / ".join(path)
            continue
        buf.append(line)
    flush()
    return sections


def chunk_text(text: str, size: int, overlap: int) -> list[tuple[int, str, bool]]:
    if size <= 0:
        raise ValueError("块大小必须大于 0")
    if overlap < 0 or overlap >= size:
        raise ValueError("重叠必须大于等于 0，并且小于块大小")
    if len(text) <= size:
        return [(0, text, False)]
    pieces: list[tuple[int, str, bool]] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        pieces.append((start, text[start:end], False))
        if end == len(text):
            break
        start = end - overlap
    return pieces


def chunks_from_markdown(source: str, text: str, size: int, overlap: int) -> list[Chunk]:
    cleaned = clean_text(text)
    chunks: list[Chunk] = []
    index = 1
    for heading, body in split_markdown_sections(cleaned):
        for start, piece, _ in chunk_text(body, size, overlap):
            chunks.append(
                Chunk(
                    chunk_id=f"md-{Path(source).stem}-{index:03d}",
                    source=source,
                    kind="markdown",
                    heading_path=heading,
                    page=None,
                    start_char=start,
                    text=piece,
                    char_count=len(piece),
                    truncated_overlap=overlap > 0 and len(body) > size,
                )
            )
            index += 1
    return chunks


PDF_STRING = re.compile(rb"\((?:\\.|[^\\)])*\)")


def extract_pdf_pages(data: bytes) -> list[str]:
    """只处理未压缩、使用括号字符串的简单文字 PDF。

    这不是完整的 PDF 解析器。压缩流、字体编码映射和扫描件都不在这里还原。
    """
    if not data.startswith(b"%PDF"):
        raise ValueError("文件开头不是 %PDF，不能按 PDF 解析")
    pages: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        stream = match.group(1)
        if b"BT" not in stream:
            continue
        texts: list[str] = []
        for raw in PDF_STRING.findall(stream):
            inner = raw[1:-1]
            inner = inner.replace(rb"\(", b"(").replace(rb"\)", b")").replace(rb"\\", b"\\")
            texts.append(inner.decode("latin-1"))
        pages.append(clean_text("\n".join(texts)))
    return pages


def chunks_from_pdf(source: str, data: bytes, size: int, overlap: int) -> tuple[list[Chunk], list[Skipped]]:
    pages = extract_pdf_pages(data)
    chunks: list[Chunk] = []
    skipped: list[Skipped] = []
    if not pages or all(page == "" for page in pages):
        skipped.append(Skipped(source, "没有抽出文字。可能是扫描件、压缩内容流，或这份教学解析器读不懂的 PDF。"))
        return chunks, skipped
    index = 1
    for page_no, page in enumerate(pages, start=1):
        if page == "":
            skipped.append(Skipped(f"{source}#page={page_no}", "这一页没有抽出文字"))
            continue
        for start, piece, _ in chunk_text(page, size, overlap):
            chunks.append(
                Chunk(
                    chunk_id=f"pdf-{Path(source).stem}-{index:03d}",
                    source=source,
                    kind="pdf",
                    heading_path="",
                    page=page_no,
                    start_char=start,
                    text=piece,
                    char_count=len(piece),
                    truncated_overlap=overlap > 0 and len(page) > size,
                )
            )
            index += 1
    return chunks, skipped


SAMPLE_MD = """# 请假制度

公司内部说明，供知识库练习。

## 年假

员工入职满一年后，每年有 5 天年假。
年假需要提前申请。

下面这段在代码块里，里面的井号不是标题：

\x60\x60\x60text
# 这不是标题
print("leave")
\x60\x60\x60

## 病假

病假需要提交证明。证明的格式以人事通知为准。
"""


def build_sample_pdf(lines: list[str]) -> bytes:
    """生成一份未压缩的单页文字 PDF，只含 ASCII。"""
    content_lines = ["BT", "/F1 12 Tf", "72 720 Td"]
    for i, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if i:
            content_lines.append("0 -18 Td")
        content_lines.append(f"({escaped}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{i} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def load_source(path: Path, size: int, overlap: int) -> tuple[list[Chunk], list[Skipped]]:
    if not path.exists():
        return [], [Skipped(str(path), "文件不存在")]
    data = path.read_bytes()
    if len(data) == 0:
        return [], [Skipped(str(path), "文件是空的")]
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown", ".txt"}:
        text = data.decode("utf-8")
        if clean_text(text) == "":
            return [], [Skipped(str(path), "清洗后没有剩下文字")]
        return chunks_from_markdown(str(path), text, size, overlap), []
    if suffix == ".pdf":
        return chunks_from_pdf(str(path), data, size, overlap)
    return [], [Skipped(str(path), f"暂不处理的扩展名：{suffix or '(无)'}")]


def print_report(chunks: list[Chunk], skipped: list[Skipped]) -> None:
    print(f"切块数量：{len(chunks)}")
    print(f"跳过数量：{len(skipped)}")
    for item in skipped:
        print(f"- 跳过 {item.source}：{item.reason}")
    for chunk in chunks:
        page = "-" if chunk.page is None else str(chunk.page)
        preview = chunk.text.replace("\n", " / ")
        if len(preview) > 60:
            preview = preview[:60] + "…"
        print(
            f"- {chunk.chunk_id} | {chunk.kind} | 标题={chunk.heading_path or '-'} | 页={page} | 字符={chunk.char_count} | {preview}"
        )


def self_check(size: int, overlap: int) -> int:
    print("自检开始：这里检查的是解析、清洗和切块约定，不是检索效果。")
    failures = 0

    md_chunks = chunks_from_markdown("leave.md", SAMPLE_MD, size, overlap)
    headings = [c.heading_path for c in md_chunks]
    ok = any(h.endswith("年假") for h in headings) and not any(h.endswith("这不是标题") for h in headings)
    print(f"- 代码块里的井号不当标题：{'通过' if ok else '失败'}")
    failures += 0 if ok else 1

    ok = all(c.source == "leave.md" and c.chunk_id for c in md_chunks) and len(md_chunks) >= 2
    print(f"- Markdown 切块保留来源：{'通过' if ok else '失败'}")
    failures += 0 if ok else 1

    pdf = build_sample_pdf(["Leave policy", "Annual leave is 5 days after one year."])
    pdf_chunks, pdf_skipped = chunks_from_pdf("leave.pdf", pdf, size, overlap)
    ok = len(pdf_chunks) >= 1 and pdf_chunks[0].page == 1 and "Annual leave" in pdf_chunks[0].text and not pdf_skipped
    print(f"- 文字型 PDF 能抽出第 1 页文字：{'通过' if ok else '失败'}")
    failures += 0 if ok else 1

    empty_chunks, empty_skipped = chunks_from_pdf("scan.pdf", b"%PDF-1.4\n% no text\n", size, overlap)
    ok = not empty_chunks and len(empty_skipped) == 1
    print(f"- 抽不出文字的 PDF 记为跳过，而不是空知识：{'通过' if ok else '失败'}")
    failures += 0 if ok else 1

    try:
        chunk_text("abc", 10, 10)
        ok = False
    except ValueError:
        ok = True
    print(f"- 重叠不小于块大小时拒绝切块：{'通过' if ok else '失败'}")
    failures += 0 if ok else 1

    if failures:
        print(f"自检失败：{failures} 项不符合约定。")
        return 1
    print("自检通过：以上场景符合这份解析与切块约定。")
    print("这不说明以后检索一定能找到正确答案。")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Day 15：解析、清洗并切分 Markdown 与文字型 PDF")
    parser.add_argument("--demo", action="store_true", help="运行内置 Markdown 和 PDF 样例")
    parser.add_argument("--file", type=Path, help="要解析的一个文件")
    parser.add_argument("--size", type=int, default=80, help="每块最多多少个字符")
    parser.add_argument("--overlap", type=int, default=10, help="相邻块重叠多少个字符")
    parser.add_argument("--json-out", type=Path, help="把切块结果写成 JSON")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()

    if args.self_check:
        return self_check(args.size, args.overlap)

    try:
        if args.demo:
            chunks = chunks_from_markdown("leave.md", SAMPLE_MD, args.size, args.overlap)
            pdf_chunks, skipped = chunks_from_pdf(
                "leave.pdf",
                build_sample_pdf(["Leave policy", "Annual leave is 5 days after one year."]),
                args.size,
                args.overlap,
            )
            chunks.extend(pdf_chunks)
        elif args.file:
            chunks, skipped = load_source(args.file, args.size, args.overlap)
        else:
            parser.print_help()
            return 2
    except ValueError as exc:
        print(f"输入错误：{exc}")
        return 2
    except UnicodeDecodeError:
        print("输入错误：文本文件不是 UTF-8。")
        return 2

    print_report(chunks, skipped)
    if args.json_out:
        payload = {
            "chunk_size_chars": args.size,
            "overlap_chars": args.overlap,
            "note": "字符数不是 Token 数。今天没有做 Embedding。",
            "chunks": [asdict(c) for c in chunks],
            "skipped": [asdict(s) for s in skipped],
            "input_digest": sha256_text(json.dumps([asdict(c) for c in chunks], ensure_ascii=False)),
        }
        args.json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写出 {args.json_out}")
    if not chunks and skipped:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
~~~

### 6.3 本次实际运行结果

编写本页时，在 Python 3.13.5 下实际运行了上面的脚本。没有调用模型接口。

**内置演示。** `python day15_example.py --demo` 的实际输出如下，退出码 0：

```text
切块数量：5
跳过数量：0
- md-leave-001 | markdown | 标题=请假制度 | 页=- | 字符=22 | # 请假制度 /  / 公司内部说明，供知识库练习。
- md-leave-002 | markdown | 标题=请假制度 / 年假 | 页=- | 字符=80 | ## 年假 /  / 员工入职满一年后，每年有 5 天年假。 / 年假需要提前申请。 /  / 下面这段在代码块里，里面…
- md-leave-003 | markdown | 标题=请假制度 / 年假 | 页=- | 字符=24 | 这不是标题 / print("leave") / ```
- md-leave-004 | markdown | 标题=请假制度 / 病假 | 页=- | 字符=29 | ## 病假 /  / 病假需要提交证明。证明的格式以人事通知为准。
- pdf-leave-001 | pdf | 标题=- | 页=1 | 字符=51 | Leave policy / Annual leave is 5 days after one year.
```

「年假」这一节超过了默认的 80 个字符，所以被切成 `md-leave-002` 和 `md-leave-003`。第二块从重叠处开始，开头是「这不是标题」，代码块的开头反引号留在了上一块。这说明：按字符切开时，代码块也可能被切断。标题识别避开了代码块里的 `#`，但切块窗口本身不会自动保护代码块完整。

PDF 样例是程序生成的未压缩 ASCII 文字页，抽出了第 1 页的 `Leave policy` 和 `Annual leave is 5 days after one year.`。这不能推广成「任意 PDF 都能这样抽出文字」。

**自检。** `python day15_example.py --self-check` 的实际输出如下，退出码 0：

```text
自检开始：这里检查的是解析、清洗和切块约定，不是检索效果。
- 代码块里的井号不当标题：通过
- Markdown 切块保留来源：通过
- 文字型 PDF 能抽出第 1 页文字：通过
- 抽不出文字的 PDF 记为跳过，而不是空知识：通过
- 重叠不小于块大小时拒绝切块：通过
自检通过：以上场景符合这份解析与切块约定。
这不说明以后检索一定能找到正确答案。
```

**文件不存在。** `python day15_example.py --file missing.md` 的实际输出如下，退出码 1：

```text
切块数量：0
跳过数量：1
- 跳过 missing.md：文件不存在
```

**重叠参数不合法。** `python day15_example.py --demo --size 40 --overlap 40` 的实际输出如下，退出码 2：

```text
输入错误：重叠必须大于等于 0，并且小于块大小
```

**空文件和不支持的扩展名。** 空的 `empty.md` 记为「文件是空的」，退出码 1。`note.bin` 记为「暂不处理的扩展名：.bin」，退出码 1。

## 7. 边界与踩坑

下面每条都是开始做文档切块时会碰到的点。没有把它们写成某一次线上事故。

1. **把 RAG 理解成把全文塞进 Prompt。** RAG 先检索相关片段，再让模型根据这些片段回答。
2. **解析失败后得到空列表，却说知识库没有相关内容。** 抽不出文字要留下跳过原因。
3. **把扫描件当成文字型 PDF。** 页面上看得到字，不代表解析器抽得出字。
4. **把今天的教学 PDF 解析器当成通用库。** 它只处理未压缩的简单 ASCII 文字流。
5. **清洗时删掉标题或代码。** 清洗只去掉不影响含义的空白。
6. **代码块里的 `#` 被当成新标题。** 判断标题前，要知道当前是否在代码块里。
7. **切块后不保留文件名、标题路径或页码。** 后面无法做引用溯源。
8. **按字符切开后，以为代码块一定完整。** 本次运行里，年假一节的代码块就被切到了两块里。
9. **把字符预算当成 Token 预算。** 两者不是同一个计量单位。
10. **重叠大于或等于块大小。** 窗口可能停在原地。示例会把这种情况当成输入错误。
11. **自检通过就说检索效果合格。** 今天还没有做检索。

## 8. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 2 节，用自己的话说明 RAG 是什么，以及为什么不把整库文档每次都放进 Prompt。
2. 阅读第 3 节到第 5 节，说明解析、清洗、分块各自做什么，以及切块为什么要带来源。
3. 运行第 6 节示例，按 6.3 核对演示、自检、文件不存在和非法重叠。
4. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
5. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
6. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个本地可运行的命令行脚本：
   - 能解析至少一种 Markdown 文本，并按标题得到切块。
   - 能处理一种 PDF 文字抽取，或者明确说明你用的解析方式及其限制。抽不出文字时要记账，不能当成文档本来就是空的知识。
   - 清洗只处理空白这类噪声，不删除标题。
   - 每个切块保留来源文件名，以及标题路径或页码。
   - 超长段落按预算切开时，说明预算是字符还是 Token。
   - 重叠不小于块大小时，明确拒绝，而不是死循环。
   - 提供一次自检，或在笔记中写出你实际跑过的场景对照。
   - 默认演示不依赖真实密钥，也不要求今天完成 Embedding。
2. **工程规范。** 带类型标注。不要用 `eval`。`.venv/` 和 `.env` 不被提交。作业文件里不出现密钥。
3. **边界处理。** 文件不存在、文件为空、不支持的类型，要有明确结果。代码块里的 `#` 不应被当成标题。跳过的文件不能从记录里消失。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. RAG 是什么？为什么不把整份知识库每次都放进一次提问？
2. 切块时为什么要保留文件名、标题路径或页码？丢掉这些信息以后会怎样？
3. 抽不出文字的 PDF 为什么不能记成「这份文档没有内容」？字符预算为什么不能直接当成 Token 预算？

## 编写时的验证记录

这一节只记录编写本页时实际跑过的结果。没有调用真实模型。第 6.2 节代码与本次运行的脚本一致。各场景和自检结果见第 6.3 节。

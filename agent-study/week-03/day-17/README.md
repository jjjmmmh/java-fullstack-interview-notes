# 第 3 周第 17 天：向量库是什么，以及怎样保存带来源的向量并做 Top-K 检索

- 日期：2027-01-02
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 3 周第 16 天](../day-16/README.md)

昨天把切块变成了可以比较的向量，但比较是在内存里当场做完的。程序一结束，这些向量就没了。今天接着做下一步：把向量和它的来源一起存起来，下次还能按问题取出最接近的几条。

今天走的是这条链路里的向量库：

```text
文档解析 → 清洗 → 分块 → Embedding → 向量库
```

混合检索、Rerank 和生成放到后面几天。今天的示例不调用模型，也不需要 API Key，更不要求安装 Milvus、Qdrant 或 Chroma。

## 今天结束时你手里有什么

1. 你能用大白话说明向量库是什么，以及它和「把向量放在一个 Python 列表里」差在哪里。
2. 你能说出一条向量记录至少要保存哪些东西：编号、向量、原文、来源，以及生成向量的规则和维度。
3. 你能说明 Top-K 是什么：按相似度取出最接近的 K 条，而不是把整库都交给后面的步骤。
4. 你能区分三件容易混在一起的产品：Milvus、Qdrant、Chroma。今天只讲它们各自适合什么，不部署它们。
5. 你读过并能运行今天的本地示例，包括写入、重新加载、Top-K、按来源过滤、重复编号和自检。
6. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 3 周第 17 天，第 2 阶段（第 3–4 周：完整 RAG 搜索系统）的第三天。总览在 [学习线入口](../../README.md)。

**为什么向量算出来之后还要存。** Day 16 已经能比较问题和切块谁更接近。如果每次提问都重新把全部文档变成向量，文档一多就会又慢又重复。向量库负责把已经算好的向量保存下来，并在提问时找出最接近的几条。

**和昨天的关系。**

- Day 16 要求文档切块和用户问题使用同一个 Embedding 规则。今天保存向量时，要把这个规则的名字和维度一起记下。
- Day 15 和 Day 16 都要求保留文件名、标题路径或页码。今天写入向量库时，这些来源仍然不能丢掉。后面回答要引用原文，靠的就是这些来源。
- 今天还没有做关键词检索，也没有把向量检索和关键词检索合在一起。先把「存进去、再按向量取出来」讲清楚。

## 2. 向量库是什么

**是什么。** 向量库可以先理解成一个专门存放「数字名片」的柜子。

每一格里不只放那串数字，还放这串数字对应的原文和来源。提问时，程序把问题也变成同一规则下的向量，再请这个柜子找出方向最接近的几格。

普通数据库更擅长按确定条件查找，例如「文件名等于请假制度.md」。向量库更擅长按「像不像」查找，例如「和这个问题的向量方向接近的记录」。两种查找解决的不是同一个问题。

**为什么需要它。** 如果向量只活在一次运行的内存里，有三个麻烦：

1. 程序退出后，向量消失，下次要全部重算。
2. 向量和来源如果分开放，容易对不上：找到了一个向量，却不知道它来自哪份文件。
3. 切块变多以后，需要一种固定的写入、读取和按相似度取前几条的办法，而不是每次手写一遍循环。

**一个具体例子。** 昨天的三块是：

```text
c1  请假制度.md  请假制度 / 年假  入职满一年的员工，每年有 5 天年假。
c2  请假制度.md  请假制度 / 病假  病假需要提交医院证明。
c3  报销制度.md  报销制度 / 交通  市内交通费按实际票据报销。
```

今天把它们连同向量一起写入一个本地 JSON 文件。下一次运行时先读这个文件，再拿问题「入职满一年有几天年假？」去找最接近的记录。找到的结果仍然带着 `请假制度.md` 和 `请假制度 / 年假`。

**边界。** 向量库负责保存和按相似度取出记录。它不负责生成回答，也不负责判断这段文字是否真的回答了问题。今天的本地 JSON 文件是教学替身，用来看清这些约定，不是已经部署好的向量数据库服务。

## 3. 一条记录里要放下什么

**是什么。** 一条记录是「一个切块在库里的完整身份」。

今天至少保存这些字段：

| 字段 | 它回答的问题 |
| --- | --- |
| `chunk_id` | 这是哪一块。同一个编号不能悄悄变成两条 |
| `vector` | 这一块的数字名片 |
| `text` | 这一块的原文，方便核对检索结果 |
| `source` | 来自哪个文件 |
| `heading` | 标题路径或页码这类位置 |
| `model` | 这串向量是哪个规则或模型生成的 |
| `dim` | 这串向量有多少维 |

库本身也记下 `model` 和 `dim`。读取时如果某条记录的模型和库声明的模型不一致，或者向量长度和声明的维度不一致，就不能继续拿它检索。

**为什么编号要稳定。** 以后文档更新时，要能找到「还是这一块」并覆盖它。如果每次写入都生成一个新编号，旧向量会留在库里，检索时可能同时命中新旧两份内容。今天先约定：同一个 `chunk_id` 默认拒绝重复写入；只有显式要求覆盖时，才替换原来那一条。文档更新的完整流程放到后面几天。

**边界。** 保存了来源，不等于已经做了引用溯源。引用溯源还要在最终回答里指出用了哪一段。今天只保证检索结果能指回原文位置。

## 4. Top-K：只取出最接近的几条

**是什么。** K 是你希望拿回来的条数。Top-K 就是按相似度从高到低排好以后，只留下最前面的 K 条。

可以把它想成从柜子里抽出最像的几张卡片，而不是把整个柜子搬到桌上。

**为什么不把全部结果都留下。** 后面要把检索到的片段放进模型的上下文。片段太多，会挤占上下文，也会把不太相关的文字一起送进去。先限制条数，是为了给后面的组装留出预算。

**K 比库里的记录还多时。** 不能为了凑够 K 条而编造记录。有几条就返回几条，并说明实际返回的条数少于请求的 K。

**K 不合法时。** K 小于或等于 0 没有意义。这时应当明确拒绝，而不是返回空结果，让人误以为库里没有内容。

**边界。** Top-K 保证的是「在当前排序里最靠前的几条」，不保证这几条都能回答问题。Day 16 已经看到，教学向量可能因为共同用字或哈希碰撞，把不太相关的切块排到前面。向量库不会自动纠正这种排序。

## 5. Milvus、Qdrant、Chroma 分别适合什么

**是什么。** 这三个都是真正的向量数据库或向量检索库。今天的 JSON 文件只是把它们要遵守的基本约定缩小到本机文件上。

可以先这样区分，不必今天安装：

- **Chroma**：适合先在本机把「写入向量、带上元数据、再按相似度查询」这条链路跑通。上手路径短，适合学习阶段先看到完整过程。
- **Qdrant**：适合用容器较快地部署一个向量服务。按元数据过滤的写法比较直观，后面做来源过滤或权限过滤时方便对照。
- **Milvus**：适合做成独立的向量服务。数据量和过滤条件上来之后，仍然方便讲清集合、索引和过滤。作品集模板按 Milvus 来写；如果你实际选用 Qdrant 或 Chroma，简历和架构图写你真正用的那一个。

**为什么今天不直接上其中一个。** 安装和启动服务会把注意力从「一条记录要保存什么、查询时要核对什么」移开。先用标准库把约定跑通，后面再换成其中一个真实产品时，这些约定仍然成立：同一模型、固定维度、来源不丢、重复编号有明确处理、Top-K 不编造结果。

**边界。** 今天没有启动这三个产品中的任何一个，所以不能根据今天的运行结果评价它们的速度、容量或检索质量。按来源文件名过滤，也还不是权限过滤。权限过滤要判断当前用户能不能看这份文档，放到后面几天。

## 6. 可运行的完整 Python 示例

### 6.1 运行前准备

这个示例只用 Python 标准库，不需要安装向量数据库，也不需要 API Key。

在 `agent-study/` 下使用已有虚拟环境即可。把下面的示例保存为本地文件，例如 `day17_example.py`。它只用于阅读和运行，不是作业提交路径。作业仍然放在 [homework/](homework/)。

```bash
python day17_example.py --build
python day17_example.py --query '入职满一年有几天年假？' --top-k 2
python day17_example.py --query '入职满一年有几天年假？' --top-k 10
python day17_example.py --query '入职满一年有几天年假？' --source '报销制度.md' --top-k 3
python day17_example.py --show
python day17_example.py --self-check
python day17_example.py --query '   '
python day17_example.py --query '年假' --top-k 0
python day17_example.py --query '年假' --query-model another-model
python day17_example.py --add-updated-annual
python day17_example.py --add-updated-annual --replace
```

`--build` 会在当前目录写出 `day17_store.json`。后面的查询会重新读取这个文件，用来说明向量不是只留在上一次运行的内存里。

### 6.2 完整示例代码

```python
#!/usr/bin/env python3
"""Day 17 教学示例：把带来源的向量存进一个本地小库，再按问题取出最接近的几条。

这里的「向量库」是一个 JSON 文件加上按余弦相似度排序的查找。
它用来讲清记录、来源、模型和维度，不是 Milvus、Qdrant 或 Chroma。
向量仍然是 Day 16 的字符特征教学替身，不是训练过的 Embedding 模型。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

DIM = 32
MODEL_NAME = "teaching-char-ngram-v1"


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    source: str
    heading: str
    text: str


CHUNKS: tuple[Chunk, ...] = (
    Chunk("c1", "请假制度.md", "请假制度 / 年假", "入职满一年的员工，每年有 5 天年假。"),
    Chunk("c2", "请假制度.md", "请假制度 / 病假", "病假需要提交医院证明。"),
    Chunk("c3", "报销制度.md", "报销制度 / 交通", "市内交通费按实际票据报销。"),
)


class StoreError(ValueError):
    """这条记录或这次查询不能按当前库的约定处理。"""


def normalize_text(text: str) -> str:
    return "".join(text.split())


def features(text: str) -> list[str]:
    compact = normalize_text(text)
    if not compact:
        raise StoreError("文本去掉空白后是空的，不能生成向量")
    grams = list(compact)
    grams.extend(compact[i : i + 2] for i in range(len(compact) - 1))
    return grams


def bucket(feature: str, dim: int) -> int:
    digest = hashlib.sha256(feature.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % dim


def embed(text: str, dim: int = DIM) -> list[float]:
    if dim <= 0:
        raise StoreError("向量维度必须大于 0")
    vector = [0.0] * dim
    for feature in features(text):
        vector[bucket(feature, dim)] += 1.0
    length = math.sqrt(sum(value * value for value in vector))
    if length == 0.0:
        raise StoreError("得到的是零向量，不能拿来比较方向")
    return [value / length for value in vector]


def cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise StoreError(f"维度不一致：{len(left)} 和 {len(right)}，不能比较")
    if not left:
        raise StoreError("空向量不能比较")
    left_len = math.sqrt(sum(value * value for value in left))
    right_len = math.sqrt(sum(value * value for value in right))
    if left_len == 0.0 or right_len == 0.0:
        raise StoreError("零向量没有方向，不能计算余弦相似度")
    dot = sum(a * b for a, b in zip(left, right))
    return dot / (left_len * right_len)


def empty_store(dim: int = DIM, model: str = MODEL_NAME) -> dict[str, object]:
    if dim <= 0:
        raise StoreError("向量维度必须大于 0")
    if not model.strip():
        raise StoreError("必须记下生成向量的规则名称")
    return {"model": model, "dim": dim, "records": []}


def records_of(store: dict[str, object]) -> list[dict[str, object]]:
    records = store.get("records")
    if not isinstance(records, list):
        raise StoreError("库文件里的 records 不是列表")
    checked: list[dict[str, object]] = []
    for item in records:
        if not isinstance(item, dict):
            raise StoreError("库文件里有一条记录不是对象")
        checked.append(item)
    return checked


def add_chunk(store: dict[str, object], chunk: Chunk, replace: bool = False) -> str:
    model = store.get("model")
    dim = store.get("dim")
    if not isinstance(model, str) or not isinstance(dim, int):
        raise StoreError("库缺少模型名称或维度")
    vector = embed(chunk.text, dim)
    record = {
        "chunk_id": chunk.chunk_id,
        "source": chunk.source,
        "heading": chunk.heading,
        "text": chunk.text,
        "model": model,
        "dim": dim,
        "vector": vector,
    }
    records = records_of(store)
    for index, existing in enumerate(records):
        if existing.get("chunk_id") == chunk.chunk_id:
            if not replace:
                raise StoreError(f"chunk_id {chunk.chunk_id} 已经在库里。要覆盖请显式使用 --replace")
            records[index] = record
            store["records"] = records
            return "replaced"
    records.append(record)
    store["records"] = records
    return "added"


def save_store(path: Path, store: dict[str, object]) -> None:
    path.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_store(path: Path) -> dict[str, object]:
    if not path.exists():
        raise StoreError(f"找不到库文件：{path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StoreError(f"库文件不是合法 JSON：{exc}") from exc
    if not isinstance(data, dict):
        raise StoreError("库文件的顶层必须是对象")
    model = data.get("model")
    dim = data.get("dim")
    if not isinstance(model, str) or not model.strip():
        raise StoreError("库文件没有记下模型名称")
    if not isinstance(dim, int) or dim <= 0:
        raise StoreError("库文件的维度不合法")
    for record in records_of(data):
        vector = record.get("vector")
        if not isinstance(vector, list) or len(vector) != dim:
            raise StoreError(f"记录 {record.get('chunk_id')} 的向量维度和库声明的维度不一致")
        if record.get("model") != model:
            raise StoreError(f"记录 {record.get('chunk_id')} 的模型和库声明的模型不一致")
        for key in ("chunk_id", "source", "heading", "text"):
            if not isinstance(record.get(key), str) or not str(record.get(key)).strip():
                raise StoreError(f"记录缺少来源字段：{key}")
    return data


def search(
    store: dict[str, object],
    query: str,
    top_k: int,
    query_model: str = MODEL_NAME,
    source: str | None = None,
) -> list[tuple[float, dict[str, object]]]:
    if top_k <= 0:
        raise StoreError("top_k 必须大于 0")
    model = store.get("model")
    dim = store.get("dim")
    if not isinstance(model, str) or not isinstance(dim, int):
        raise StoreError("库缺少模型名称或维度")
    if query_model != model:
        raise StoreError(f"问题使用的规则是 {query_model}，库里的规则是 {model}，不能放在一起检索")
    query_vector = embed(query, dim)
    scored: list[tuple[float, dict[str, object]]] = []
    for record in records_of(store):
        if source is not None and record.get("source") != source:
            continue
        vector = record.get("vector")
        if not isinstance(vector, list):
            raise StoreError("记录里的向量不是列表")
        numbers = [float(value) for value in vector]
        scored.append((cosine(query_vector, numbers), record))
    scored.sort(key=lambda item: (-item[0], str(item[1].get("chunk_id"))))
    return scored[:top_k]


def print_hits(query: str, hits: list[tuple[float, dict[str, object]]], top_k: int, stored: int) -> None:
    print(f"问题：{query}")
    print(f"库中记录数：{stored}")
    print(f"请求的 top_k：{top_k}")
    print("说明：这是本地 JSON 教学库，向量是字符特征替身，不是训练过的 Embedding 模型，也不是 Milvus / Qdrant / Chroma。")
    if stored == 0:
        print("库是空的，没有可检索的记录。这不等于「知识库里没有相关规定」。")
        return
    if not hits:
        print("按当前来源条件，没有留下任何记录。这不等于整库都没有相关内容。")
        return
    if len(hits) < top_k:
        print(f"符合条件的记录只有 {len(hits)} 条，少于 top_k={top_k}，因此只返回这些记录。")
    for score, record in hits:
        print(
            f"- {score:.4f}  {record.get('chunk_id')}  "
            f"{record.get('source')}  {record.get('heading')}"
        )
        print(f"  原文：{record.get('text')}")
    print("分数只表示在这个教学向量规则下的方向接近程度，不表示这条记录一定能回答问题。")


def build_demo_store(path: Path) -> dict[str, object]:
    store = empty_store()
    for chunk in CHUNKS:
        add_chunk(store, chunk)
    save_store(path, store)
    return store


def self_check() -> int:
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "store.json"
        store = build_demo_store(path)
        loaded = load_store(path)
        if len(records_of(loaded)) != 3:
            failures.append("写入后再读出的记录数不是 3")
        first = records_of(loaded)[0]
        if first.get("source") != "请假制度.md" or first.get("heading") != "请假制度 / 年假":
            failures.append("重新加载后丢失了来源")

        hits = search(loaded, "入职满一年有几天年假？", 2)
        if not hits or hits[0][1].get("chunk_id") != "c1":
            failures.append("年假问题的第一名应是 c1")
        if len(hits) != 2:
            failures.append("top_k=2 时应返回 2 条")

        all_hits = search(loaded, "入职满一年有几天年假？", 10)
        if len(all_hits) != 3:
            failures.append("top_k 大于记录数时，应返回全部 3 条，而不是报错或补空记录")

        filtered = search(loaded, "入职满一年有几天年假？", 3, source="报销制度.md")
        if len(filtered) != 1 or filtered[0][1].get("source") != "报销制度.md":
            failures.append("按来源过滤后应只留下报销制度.md 的记录")

        try:
            add_chunk(loaded, CHUNKS[0], replace=False)
            failures.append("重复 chunk_id 在未允许覆盖时应当被拒绝")
        except StoreError:
            pass

        updated = Chunk("c1", "请假制度.md", "请假制度 / 年假", "入职满一年的员工，每年有 10 天年假。")
        add_chunk(loaded, updated, replace=True)
        save_store(path, loaded)
        reloaded = load_store(path)
        c1 = next(item for item in records_of(reloaded) if item.get("chunk_id") == "c1")
        if c1.get("text") != updated.text:
            failures.append("显式覆盖后，重新加载的 c1 仍是旧文本")
        if len(records_of(reloaded)) != 3:
            failures.append("覆盖同一 chunk_id 后不应多出一条记录")

        try:
            search(reloaded, "年假", 1, query_model="another-model")
            failures.append("问题规则和库规则不一致时应当拒绝检索")
        except StoreError:
            pass

        try:
            search(reloaded, "   ", 1)
            failures.append("空白问题应当被拒绝")
        except StoreError:
            pass

        try:
            search(reloaded, "年假", 0)
            failures.append("top_k=0 应当被拒绝")
        except StoreError:
            pass

        empty = empty_store()
        if search(empty, "年假", 3):
            failures.append("空库检索不应返回记录")

    if failures:
        print("自检未通过：")
        for item in failures:
            print(f"- {item}")
        return 1
    print("写入后再读出，来源仍在：通过")
    print("年假问题的第一名是 c1，top_k=2 返回 2 条：通过")
    print("top_k 大于记录数时返回全部记录：通过")
    print("按来源过滤只留下指定文件：通过")
    print("重复 chunk_id 默认拒绝，显式覆盖后不增加记录：通过")
    print("模型不一致、空白问题、top_k 不合法都被拒绝：通过")
    print("空库检索返回空结果：通过")
    print("自检通过：以上场景符合这份本地教学库约定。")
    print("这不说明 Milvus、Qdrant 或 Chroma 已经部署，也不说明真实语义检索合格。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Day 17 本地教学向量库示例")
    parser.add_argument("--store", default="day17_store.json", help="教学库 JSON 文件路径")
    parser.add_argument("--build", action="store_true", help="写入三块示例切块")
    parser.add_argument("--query", help="要检索的问题")
    parser.add_argument("--top-k", type=int, default=2, help="返回最接近的几条")
    parser.add_argument("--source", help="只在这个来源文件名里检索")
    parser.add_argument("--query-model", default=MODEL_NAME, help="生成问题向量时声明的规则名称")
    parser.add_argument("--replace", action="store_true", help="允许覆盖已有 chunk_id")
    parser.add_argument("--add-updated-annual", action="store_true", help="用更新后的年假文本写入 c1")
    parser.add_argument("--self-check", action="store_true", help="运行本地自检")
    parser.add_argument("--show", action="store_true", help="列出库里的记录，不检索")
    args = parser.parse_args(argv)
    path = Path(args.store)

    if args.self_check:
        return self_check()

    try:
        if args.build:
            store = build_demo_store(path)
            print(f"已写入 {len(records_of(store))} 条记录：{path}")
            print(f"模型：{store['model']}  维度：{store['dim']}")
            print("说明：这是本地 JSON 教学库，不是 Milvus / Qdrant / Chroma。")
            return 0

        store = load_store(path)

        if args.add_updated_annual:
            action = add_chunk(
                store,
                Chunk("c1", "请假制度.md", "请假制度 / 年假", "入职满一年的员工，每年有 10 天年假。"),
                replace=args.replace,
            )
            save_store(path, store)
            print(f"c1 已{ '覆盖' if action == 'replaced' else '写入' }。当前记录数：{len(records_of(store))}")
            return 0

        if args.show:
            print(f"库文件：{path}")
            print(f"模型：{store['model']}  维度：{store['dim']}  记录数：{len(records_of(store))}")
            for record in records_of(store):
                print(f"- {record.get('chunk_id')}  {record.get('source')}  {record.get('heading')}")
                print(f"  原文：{record.get('text')}")
            return 0

        if args.query is None:
            print("请使用 --build、--query、--show 或 --self-check", file=sys.stderr)
            return 2

        hits = search(store, args.query, args.top_k, args.query_model, args.source)
        print_hits(args.query, hits, args.top_k, len(records_of(store)))
        return 0
    except StoreError as exc:
        print(f"输入错误：{exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

```

### 6.3 本次实际运行结果

下面是编写本页时，用上面这份脚本实际跑出来的输出。没有调用真实 Embedding 模型，也没有启动 Milvus、Qdrant 或 Chroma。

**写入三块示例切块。** `python day17_example.py --build` 的实际输出如下，退出码 0：

```text
已写入 3 条记录：day17_store.json
模型：teaching-char-ngram-v1  维度：32
说明：这是本地 JSON 教学库，不是 Milvus / Qdrant / Chroma。
```

**重新加载后取 Top-2。** `python day17_example.py --query '入职满一年有几天年假？' --top-k 2` 的实际输出如下，退出码 0：

```text
问题：入职满一年有几天年假？
库中记录数：3
请求的 top_k：2
说明：这是本地 JSON 教学库，向量是字符特征替身，不是训练过的 Embedding 模型，也不是 Milvus / Qdrant / Chroma。
- 0.9036  c1  请假制度.md  请假制度 / 年假
  原文：入职满一年的员工，每年有 5 天年假。
- 0.4346  c2  请假制度.md  请假制度 / 病假
  原文：病假需要提交医院证明。
分数只表示在这个教学向量规则下的方向接近程度，不表示这条记录一定能回答问题。
```

这是一次新的进程。它从 `day17_store.json` 读出 3 条记录，再排序。第一名是年假切块，分数 0.9036，和 Day 16 当场比较的结果一致。来源文件名和标题路径都还在。第三名没有出现，因为这次只要前 2 条。

**K 大于记录数。** `python day17_example.py --query '入职满一年有几天年假？' --top-k 10` 的实际输出如下，退出码 0：

```text
问题：入职满一年有几天年假？
库中记录数：3
请求的 top_k：10
说明：这是本地 JSON 教学库，向量是字符特征替身，不是训练过的 Embedding 模型，也不是 Milvus / Qdrant / Chroma。
符合条件的记录只有 3 条，少于 top_k=10，因此只返回这些记录。
- 0.9036  c1  请假制度.md  请假制度 / 年假
  原文：入职满一年的员工，每年有 5 天年假。
- 0.4346  c2  请假制度.md  请假制度 / 病假
  原文：病假需要提交医院证明。
- 0.3704  c3  报销制度.md  报销制度 / 交通
  原文：市内交通费按实际票据报销。
分数只表示在这个教学向量规则下的方向接近程度，不表示这条记录一定能回答问题。
```

库里只有 3 条，所以返回 3 条，并写明少于请求的 10 条。没有补出空记录。

**按来源文件名过滤。** `python day17_example.py --query '入职满一年有几天年假？' --source '报销制度.md' --top-k 3` 的实际输出如下，退出码 0：

```text
问题：入职满一年有几天年假？
库中记录数：3
请求的 top_k：3
说明：这是本地 JSON 教学库，向量是字符特征替身，不是训练过的 Embedding 模型，也不是 Milvus / Qdrant / Chroma。
符合条件的记录只有 1 条，少于 top_k=3，因此只返回这些记录。
- 0.3704  c3  报销制度.md  报销制度 / 交通
  原文：市内交通费按实际票据报销。
分数只表示在这个教学向量规则下的方向接近程度，不表示这条记录一定能回答问题。
```

过滤之后只剩报销切块。它的分数是 0.3704，明显低于未过滤时年假切块的 0.9036。这说明「被返回」只表示它是当前条件下最接近的记录，不表示它回答了年假问题。这个过滤也只是按文件名筛选，不是权限判断。

**查看库里现有记录。** `python day17_example.py --show` 的实际输出如下，退出码 0：

```text
库文件：day17_store.json
模型：teaching-char-ngram-v1  维度：32  记录数：3
- c1  请假制度.md  请假制度 / 年假
  原文：入职满一年的员工，每年有 5 天年假。
- c2  请假制度.md  请假制度 / 病假
  原文：病假需要提交医院证明。
- c3  报销制度.md  报销制度 / 交通
  原文：市内交通费按实际票据报销。
```

**自检。** `python day17_example.py --self-check` 的实际输出如下，退出码 0：

```text
写入后再读出，来源仍在：通过
年假问题的第一名是 c1，top_k=2 返回 2 条：通过
top_k 大于记录数时返回全部记录：通过
按来源过滤只留下指定文件：通过
重复 chunk_id 默认拒绝，显式覆盖后不增加记录：通过
模型不一致、空白问题、top_k 不合法都被拒绝：通过
空库检索返回空结果：通过
自检通过：以上场景符合这份本地教学库约定。
这不说明 Milvus、Qdrant 或 Chroma 已经部署，也不说明真实语义检索合格。
```

**空白问题。** `python day17_example.py --query '   '` 的实际输出如下，退出码 2：

```text
输入错误：文本去掉空白后是空的，不能生成向量
```

**Top-K 不合法。** `python day17_example.py --query '年假' --top-k 0` 的实际输出如下，退出码 2：

```text
输入错误：top_k 必须大于 0
```

**问题声明了另一个向量规则。** `python day17_example.py --query '年假' --query-model another-model` 的实际输出如下，退出码 2：

```text
输入错误：问题使用的规则是 another-model，库里的规则是 teaching-char-ngram-v1，不能放在一起检索
```

**重复编号，默认不覆盖。** `python day17_example.py --add-updated-annual` 的实际输出如下，退出码 2：

```text
输入错误：chunk_id c1 已经在库里。要覆盖请显式使用 --replace
```

随后再执行 `python day17_example.py --show`，c1 的原文仍是「入职满一年的员工，每年有 5 天年假。」，记录数仍是 3。

**显式覆盖同一编号。** `python day17_example.py --add-updated-annual --replace` 的实际输出如下，退出码 0：

```text
c1 已覆盖。当前记录数：3
```

再执行 `python day17_example.py --show`，实际输出如下，退出码 0：

```text
库文件：day17_store.json
模型：teaching-char-ngram-v1  维度：32  记录数：3
- c1  请假制度.md  请假制度 / 年假
  原文：入职满一年的员工，每年有 10 天年假。
- c2  请假制度.md  请假制度 / 病假
  原文：病假需要提交医院证明。
- c3  报销制度.md  报销制度 / 交通
  原文：市内交通费按实际票据报销。
```

c1 的原文变成了 10 天年假，记录数没有变成 4。

**库文件不存在。** `python day17_example.py --store missing.json --query '年假'` 的实际输出如下，退出码 2：

```text
输入错误：找不到库文件：missing.json
```

**没有指定要做什么。** `python day17_example.py` 没有标准输出，标准错误是下面这一行，退出码 2：

```text
请使用 --build、--query、--show 或 --self-check
```

## 7. 边界与踩坑

下面每条都是开始保存向量时会碰到的点。没有把它们写成某一次线上事故。

1. **把向量库当成会回答问题的系统。** 它保存向量，并按相似度取出记录。生成回答是后面的步骤。
2. **只保存向量，不保存来源。** 找到一条记录后，无法指出它来自哪个文件、哪个标题或哪一页。
3. **不记录模型和维度。** 以后无法判断库里的向量还能不能和当前问题的向量一起比较。
4. **同一个切块重复写入，却每次都新增一条。** 旧内容会留在库里，检索结果可能同时出现新旧两份。
5. **Top-K 大于现有记录时，为了凑数补空结果。** 有几条就返回几条，并说明数量不足。
6. **把 Top-K 的结果当成已经相关。** 排序靠前只说明在当前向量规则下更接近。按来源过滤后，剩下的记录分数也可能很低。
7. **把按文件名过滤说成权限过滤。** 文件名相同，不代表当前用户有权查看。权限要按用户和文档的授权关系判断。
8. **把今天的 JSON 教学库说成已经用了 Milvus、Qdrant 或 Chroma。** 今天没有部署这些产品。
9. **把教学字符向量的排序当成语义检索效果。** 它仍然主要反映用字是否相近，并会受哈希碰撞影响。
10. **库是空的，或者库文件不存在，却输出「没有相关规定」。** 空库和找不到文件是存储状态，不是对知识内容的结论。
11. **自检通过就说向量检索已经可以上线。** 今天的自检只核对这份本地教学约定。

## 8. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 2 节，用自己的话说明向量库是什么，以及为什么向量算出来之后还要保存。
2. 阅读第 3 节和第 4 节，说明一条记录要保存哪些字段，以及 Top-K 是什么。
3. 阅读第 5 节，用自己的话区分 Chroma、Qdrant 和 Milvus 各自适合的起步方式。不要求今天安装它们。
4. 运行第 6 节示例，按 6.3 核对写入、重新加载后的 Top-2、K 大于记录数、来源过滤、自检、空白问题、非法 Top-K、模型不一致、重复编号和显式覆盖。
5. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
6. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
7. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个本地可运行的命令行脚本：
   - 能把至少两块带来源的文字变成向量，并保存到文件或你选用的本地向量库。
   - 重新运行时能读回这些记录，而不是只在内存里比较一次。
   - 能按问题做 Top-K 检索，结果保留 `chunk_id`、来源文件名，以及标题路径或页码。
   - 保存时记下生成向量的规则名称和维度。
   - 说明你用的是本地教学库，还是 Chroma、Qdrant、Milvus 中的某一个。如果是教学库，要写明它不是这些产品。
   - 提供一次自检，或在笔记中写出你实际跑过的场景对照。
   - 默认演示不依赖真实密钥。
2. **工程规范。** 带类型标注。不要用 `eval`。`.venv/` 和 `.env` 不被提交。作业文件里不出现密钥。
3. **边界处理。** 空白问题、Top-K 不合法、重复 `chunk_id`、问题规则和库中规则不一致，要有明确结果。Top-K 大于现有记录数时，不能编造记录。库为空或库文件不存在时，不能写成「知识库没有相关内容」。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. 向量库是什么？为什么切块变成向量之后，还要把向量和来源一起保存？
2. 一条向量记录为什么要同时保存 `chunk_id`、来源、模型名称和维度？同一个 `chunk_id` 被再次写入时，为什么不能悄悄多出一条？
3. Top-K 是什么？返回了 K 条结果，为什么不等于这 K 条都能回答问题？今天的 JSON 教学库为什么不能说成已经部署了 Milvus、Qdrant 或 Chroma？

## 编写时的验证记录

这一节只记录编写本页时实际跑过的结果。没有调用真实 Embedding 模型，也没有启动 Milvus、Qdrant 或 Chroma。第 6.2 节代码与本次运行的脚本一致。各场景和自检结果见第 6.3 节。

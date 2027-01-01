# 第 3 周第 16 天：Embedding 是什么，以及怎样把切块变成可以比较的向量

- 日期：2027-01-01
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 3 周第 15 天](../day-15/README.md)

昨天把文档变成了带来源的切块。今天接着做下一步：把每一块文字变成一串数字，这样程序才能比较「问题和哪一块更接近」。

今天走的是这条链路里的 Embedding：

```text
文档解析 → 清洗 → 分块 → Embedding → 向量库
```

向量库、混合检索和生成放到后面几天。今天的示例不调用模型，也不需要 API Key。

## 今天结束时你手里有什么

1. 你能用大白话说明 Embedding 是什么，以及它为什么不是「把文字翻译成另一种语言」。
2. 你能说明向量、维度、余弦相似度分别是什么。
3. 你能说明：文档切块和用户问题必须用同一个 Embedding 模型来变向量，否则分数不能放在一起比。
4. 你能说明教学用的字符向量和训练过的 Embedding 模型不是一回事，以及相似度高不等于这块一定能回答问题。
5. 你读过并能运行今天的本地示例，包括 `--self-check`。
6. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 3 周第 16 天，第 2 阶段（第 3–4 周：完整 RAG 搜索系统）的第二天。总览在 [学习线入口](../../README.md)。

**为什么切块之后还要做 Embedding。** 昨天的切块是文字。文字可以给人看，但程序要在很多块里找出「和这个问题意思接近」的几块，需要一种可以计算远近的表示。Embedding 就是把一段文字变成一串固定长度的数字。

**和昨天的关系。**

- Day 15 要求每个切块保留文件名、标题路径或页码。今天给切块加上向量时，这些来源不能丢掉。
- Day 15 说过字符预算不是 Token 预算。今天再补一句：向量的维度也不是字符数，更不是 Token 数。
- 今天还没有把向量存进 Milvus、Qdrant 或 Chroma。先把「向量从哪来、分数怎么读」讲清楚。

## 2. Embedding 是什么

**是什么。** Embedding 可以先理解成：给一段文字发一张「数字名片」。

这张名片是一串数字，例如 32 个数，或者某个模型规定的几百、几千个数。这串数字叫向量。向量里有几个数，就说它是几维。

两段文字如果被同一个规则变成了向量，就可以比较这两串数字的方向。方向越接近，通常表示这两段文字在这个规则下越相似。

**为什么需要它。** 如果只做关键词匹配，问题和原文必须出现相同的字。员工问「年假有几天」，制度里写的也是「年假」，关键词能对上。如果制度写的是「带薪休假」，字面对不上，关键词就可能漏掉。训练过的 Embedding 模型会尽量让意思接近的说法，在向量空间里也靠近一些。

**一个具体例子。** 昨天的年假切块是：

```text
入职满一年的员工，每年有 5 天年假。
```

员工问：「入职满一年有几天年假？」如果两边都变成向量，就可以算出一个相似度，再和其他切块的相似度比较，看谁排在前面。

**边界。** Embedding 只负责把文字变成向量。它不负责生成回答，也不负责判断这个用户有没有权限看这份文档。相似度也不是「答对的概率」。

## 3. 余弦相似度：比较的是方向，不是长短

**是什么。** 余弦相似度看两个向量的方向有多接近。

可以把它想成两支箭头：

- 箭头指向差不多同一个方向，余弦相似度接近 1。
- 箭头互相垂直，接近 0。
- 箭头方向相反，接近 -1。

它不太关心箭头有多长。一段文字重复写两遍，长度可能变，但方向可以仍然接近。所以比较文本向量时，常用余弦相似度，而不是直接比较每个数字的大小。

**怎么算。** 两个向量 `a` 和 `b` 的余弦相似度是：

```text
余弦相似度 = (a 和 b 的点积) / (a 的长度 × b 的长度)
```

点积是对应位置的数字相乘，再全部加起来。长度是每个数字平方后相加，再开平方。

**为什么要先处理零向量。** 如果一个向量里全是 0，它没有方向，长度也是 0。这时分母是 0，不能计算余弦相似度。空白文本如果被做成了零向量，就要明确拒绝，而不是给出一个看起来正常的分数。

**边界。**

- 今天的教学向量每个格子都是出现次数，不会是负数，所以余弦相似度落在 0 到 1 之间。训练过的模型给出的向量可以有负数，分数也可以低于 0。
- 不同问题的分数不能直接当成同一把尺子上的「及格线」。0.6 在一个问题里可能已经排第一，在另一个问题里可能排第三。
- 分数高，只说明在这个向量规则下方向接近。它不保证这块文字回答了问题。

## 4. 同一个模型，才能把分数放在一起比

**是什么。** 向量是某个规则算出来的。这个规则可能是今天的教学哈希，也可能是一个真实的 Embedding 模型。

**为什么必须同一个规则。** 如果文档用模型 A 变成 768 维，问题用模型 B 变成 1024 维，两边的维度不同，对应位置对不上，不能计算余弦相似度。即使维度碰巧相同，两个模型的每个位置含义也不是一回事，算出来的分数没有可比性。

所以保存向量时，至少要一起记下：

- 用的是哪个 Embedding 规则或模型。
- 向量有多少维。
- 这段向量对应哪一个切块，以及这个切块的来源。

以后换模型，旧向量不能和新问题的向量混在一起检索。需要用新模型把文档重新变成向量。

**查询和文档的写法也可能不同。** 有的 Embedding 模型会区分「这是文档」和「这是问题」，两边要按该模型的说明来调用。今天的教学替身不区分这两种输入，问题和切块走同一套字符特征。不要把这一点直接套到每一个真实模型上。

## 5. 今天的教学向量：能跑通比较，但不能当成语义模型

**是什么。** 真实 Embedding 模型通常要下载模型，或者调用需要密钥的接口。为了今天能在本机直接运行，示例用一个教学替身：

1. 去掉空白。
2. 取出每个字符，以及相邻的两个字符。
3. 用稳定的哈希，把每个特征放进固定数量的格子。今天默认是 32 维。
4. 格子里记下这个特征出现了几次。
5. 把整串数字除以它的长度，让向量长度变成 1。

稳定的哈希很重要。Python 自带的 `hash()` 在不同进程里可能给出不同结果。示例用 `hashlib.sha256`，同一段文字重复运行会得到同一串向量。

**为什么叫替身。** 它比较的是用字是否相近，不是训练出来的语义。两句话意思接近，但几乎没有共同的字，它不会因为「意思相近」就给出高分。

**哈希碰撞。** 格子只有 32 个，不同的字可能被放进同一个格子。两个本来无关的特征，会因为撞进同一格，让分数变高。维度越小，这种碰撞越容易发生。真实模型不是靠这种字符计数来表示意思，但「分数接近」仍然需要回到原文核对。

## 6. 可运行的完整 Python 示例

### 6.1 运行前准备

这个示例只用 Python 标准库，不需要安装 Embedding 模型，也不需要 API Key。

在 `agent-study/` 下使用已有虚拟环境即可。把下面的示例保存为本地文件，例如 `day16_example.py`。它只用于阅读和运行，不是作业提交路径。作业仍然放在 [homework/](homework/)。

```bash
python day16_example.py --demo
python day16_example.py --query '带薪休假有几天？'
python day16_example.py --query '病假要交什么？'
python day16_example.py --self-check
python day16_example.py --query '   '
python day16_example.py --demo --dim 0
```

### 6.2 完整示例代码

```python
#!/usr/bin/env python3
"""Day 16 教学示例：把切块变成向量，并用余弦相似度比较。

这里的向量是本地教学替身：把字符和相邻两个字，稳定地放进固定数量的格子。
它不是训练过的 Embedding 模型，也不能理解没有共同用字的同义说法。
"""

from __future__ import annotations

import argparse
import hashlib
import math
import sys
from dataclasses import dataclass


DIM = 32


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


class EmbedError(ValueError):
    """输入不能做成可比较的向量。"""


def normalize_text(text: str) -> str:
    return "".join(text.split())


def features(text: str) -> list[str]:
    compact = normalize_text(text)
    if not compact:
        raise EmbedError("文本去掉空白后是空的，不能生成向量")
    grams = list(compact)
    grams.extend(compact[i : i + 2] for i in range(len(compact) - 1))
    return grams


def bucket(feature: str, dim: int) -> int:
    digest = hashlib.sha256(feature.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % dim


def embed(text: str, dim: int = DIM) -> list[float]:
    if dim <= 0:
        raise EmbedError("向量维度必须大于 0")
    vector = [0.0] * dim
    for feature in features(text):
        vector[bucket(feature, dim)] += 1.0
    length = math.sqrt(sum(value * value for value in vector))
    if length == 0.0:
        raise EmbedError("得到的是零向量，不能拿来比较方向")
    return [value / length for value in vector]


def cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise EmbedError(f"维度不一致：{len(left)} 和 {len(right)}，不能比较")
    if not left:
        raise EmbedError("空向量不能比较")
    left_len = math.sqrt(sum(value * value for value in left))
    right_len = math.sqrt(sum(value * value for value in right))
    if left_len == 0.0 or right_len == 0.0:
        raise EmbedError("零向量没有方向，不能计算余弦相似度")
    dot = sum(a * b for a, b in zip(left, right))
    return dot / (left_len * right_len)


def rank(query: str, chunks: tuple[Chunk, ...] = CHUNKS, dim: int = DIM) -> list[tuple[float, Chunk]]:
    query_vector = embed(query, dim)
    scored: list[tuple[float, Chunk]] = []
    for chunk in chunks:
        score = cosine(query_vector, embed(chunk.text, dim))
        scored.append((score, chunk))
    scored.sort(key=lambda item: (-item[0], item[1].chunk_id))
    return scored


def format_score(score: float) -> str:
    return f"{score:.4f}"


def print_rank(query: str, dim: int = DIM) -> None:
    print(f"问题：{query}")
    print(f"教学向量维度：{dim}")
    print("说明：这是字符特征的教学替身，不是训练过的 Embedding 模型。")
    for score, chunk in rank(query, dim=dim):
        print(
            f"- {format_score(score)}  {chunk.chunk_id}  "
            f"{chunk.source}  {chunk.heading}"
        )
        print(f"  原文：{chunk.text}")


def self_check() -> int:
    failures: list[str] = []

    same = cosine(embed("入职满一年的员工，每年有 5 天年假。"), embed("入职满一年的员工，每年有 5 天年假。"))
    if abs(same - 1.0) > 1e-9:
        failures.append(f"相同文本的余弦相似度应为 1，实际 {same}")

    ranked = rank("入职满一年有几天年假？")
    if ranked[0][1].chunk_id != "c1":
        failures.append(f"年假问题的第一名应是 c1，实际 {ranked[0][1].chunk_id}")
    if ranked[0][1].source != "请假制度.md" or ranked[0][1].heading != "请假制度 / 年假":
        failures.append("排序结果丢失了来源文件名或标题路径")

    paraphrase = rank("带薪休假有几天？")
    annual = next(score for score, chunk in paraphrase if chunk.chunk_id == "c1")
    direct = ranked[0][0]
    if not annual < direct:
        failures.append("没有共同用字的近义问法，教学向量不应比原问法更接近年假块")

    try:
        embed("   \n")
        failures.append("空白文本应当被拒绝")
    except EmbedError:
        pass

    try:
        cosine([1.0, 0.0], [1.0, 0.0, 0.0])
        failures.append("维度不一致应当被拒绝")
    except EmbedError:
        pass

    try:
        cosine([0.0, 0.0], [1.0, 0.0])
        failures.append("零向量应当被拒绝")
    except EmbedError:
        pass

    again = embed("入职满一年的员工，每年有 5 天年假。")
    if again != embed("入职满一年的员工，每年有 5 天年假。"):
        failures.append("同一段文本两次生成的向量不一致")

    if failures:
        print("自检未通过：")
        for item in failures:
            print(f"- {item}")
        return 1

    print("相同文本的余弦相似度为 1：通过")
    print("年假问题排在第一的是带来源的年假切块：通过")
    print("「带薪休假」没有因为意思相近就被教学向量判成更接近：通过")
    print("空白文本、维度不一致、零向量都被拒绝：通过")
    print("同一文本重复生成的向量一致：通过")
    print("自检通过：以上场景符合这份教学向量约定。")
    print("这不说明真实 Embedding 模型的检索效果合格。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Day 16 教学向量示例")
    parser.add_argument("--demo", action="store_true", help="用内置问题和切块做一次排序")
    parser.add_argument("--query", help="要比较的问题")
    parser.add_argument("--self-check", action="store_true", help="运行本地自检")
    parser.add_argument("--dim", type=int, default=DIM, help="教学向量的维度")
    args = parser.parse_args(argv)

    if args.self_check:
        return self_check()

    query = args.query
    if args.demo and query is None:
        query = "入职满一年有几天年假？"
    if query is None:
        print("请使用 --demo、--query 或 --self-check", file=sys.stderr)
        return 2

    try:
        print_rank(query, args.dim)
    except EmbedError as exc:
        print(f"输入错误：{exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### 6.3 本次实际运行结果

下面是编写本页时，用上面这份脚本实际跑出来的输出。没有调用真实 Embedding 模型。

**演示：问题和原文用字接近。** `python day16_example.py --demo` 的实际输出如下，退出码 0：

```text
问题：入职满一年有几天年假？
教学向量维度：32
说明：这是字符特征的教学替身，不是训练过的 Embedding 模型。
- 0.9036  c1  请假制度.md  请假制度 / 年假
  原文：入职满一年的员工，每年有 5 天年假。
- 0.4346  c2  请假制度.md  请假制度 / 病假
  原文：病假需要提交医院证明。
- 0.3704  c3  报销制度.md  报销制度 / 交通
  原文：市内交通费按实际票据报销。
```

第一名是年假切块，分数 0.9036。来源文件名 `请假制度.md` 和标题路径 `请假制度 / 年假` 都还在。

**近义问法：字面差得比较多。** `python day16_example.py --query '带薪休假有几天？'` 的实际输出如下，退出码 0：

```text
问题：带薪休假有几天？
教学向量维度：32
说明：这是字符特征的教学替身，不是训练过的 Embedding 模型。
- 0.4679  c1  请假制度.md  请假制度 / 年假
  原文：入职满一年的员工，每年有 5 天年假。
- 0.4326  c3  报销制度.md  报销制度 / 交通
  原文：市内交通费按实际票据报销。
- 0.2446  c2  请假制度.md  请假制度 / 病假
  原文：病假需要提交医院证明。
```

年假切块仍然排第一，但分数从 0.9036 降到 0.4679。它和报销切块的 0.4326 已经很接近。这次核对共同特征时，「带薪休假有几天？」和报销切块没有共同的字符或相邻两字，报销切块仍得到 0.4326，这来自不同特征撞进了同一个格子。不能因为第一名碰巧还是年假，就说这个教学向量理解了「带薪休假」和「年假」是近义说法。

**用字碰撞会排错。** `python day16_example.py --query '病假要交什么？'` 的实际输出如下，退出码 0：

```text
问题：病假要交什么？
教学向量维度：32
说明：这是字符特征的教学替身，不是训练过的 Embedding 模型。
- 0.5921  c3  报销制度.md  报销制度 / 交通
  原文：市内交通费按实际票据报销。
- 0.5329  c2  请假制度.md  请假制度 / 病假
  原文：病假需要提交医院证明。
- 0.4460  c1  请假制度.md  请假制度 / 年假
  原文：入职满一年的员工，每年有 5 天年假。
```

这个问题按人的理解更接近病假切块。实际第一名却是交通报销切块。核对后可以看到：

- 问题和病假切块有共同特征：`交`、`假`、`病`、`病假`、`要`。
- 问题和报销切块真正共同的字只有 `交`。报销原文里的「交通」含有这个字。
- 其余抬高报销分数的重合，来自不同特征落入同一个哈希格子。例如问题里的「什」和报销切块里的「内」「据」落在同一格。

所以这次排序不能解释成「报销规定回答了病假问题」。它说明教学向量会受共同用字和哈希碰撞影响。

**自检。** `python day16_example.py --self-check` 的实际输出如下，退出码 0：

```text
相同文本的余弦相似度为 1：通过
年假问题排在第一的是带来源的年假切块：通过
「带薪休假」没有因为意思相近就被教学向量判成更接近：通过
空白文本、维度不一致、零向量都被拒绝：通过
同一文本重复生成的向量一致：通过
自检通过：以上场景符合这份教学向量约定。
这不说明真实 Embedding 模型的检索效果合格。
```

**空白问题。** `python day16_example.py --query '   '` 的实际输出如下，退出码 2：

```text
问题：   
教学向量维度：32
说明：这是字符特征的教学替身，不是训练过的 Embedding 模型。
输入错误：文本去掉空白后是空的，不能生成向量
```

**维度参数不合法。** `python day16_example.py --demo --dim 0` 的实际输出如下，退出码 2：

```text
问题：入职满一年有几天年假？
教学向量维度：0
说明：这是字符特征的教学替身，不是训练过的 Embedding 模型。
输入错误：向量维度必须大于 0
```

**没有指定要做什么。** `python day16_example.py` 没有标准输出，标准错误是下面这一行，退出码 2：

```text
请使用 --demo、--query 或 --self-check
```

另外，在编写时直接调用了比较函数：32 维向量和 16 维向量比较时，得到「维度不一致：32 和 16，不能比较」。零向量和普通向量比较时，得到「零向量没有方向，不能计算余弦相似度」。这两项也包含在自检里。

## 7. 边界与踩坑

下面每条都是开始做 Embedding 时会碰到的点。没有把它们写成某一次线上事故。

1. **把 Embedding 当成生成回答。** 它只把文字变成向量，供后面比较远近。
2. **文档和问题使用不同的 Embedding 模型。** 维度不同就不能比；维度碰巧相同，分数也没有共同含义。
3. **换了模型，却继续使用旧向量。** 旧向量要按新模型重新生成。
4. **向量和切块来源分开保存后对不上。** 每个向量都要能指回文件名，以及标题路径或页码。
5. **把余弦相似度当成正确率。** 它比较的是方向。分数高不等于这块能回答问题。
6. **把今天的教学向量当成语义模型。** 它主要反映用字是否相近，并且会受哈希碰撞影响。本次「病假要交什么？」就把报销切块排到了病假切块前面。
7. **空白文本生成零向量后仍去计算相似度。** 零向量没有方向，应当拒绝。
8. **用 Python 的 `hash()` 做特征编号。** 不同进程里结果可能不稳定，同一文本会得到不同向量。
9. **自检通过就说检索效果合格。** 今天的自检只核对这份教学约定。向量库和真实检索还没有开始。
10. **只保存向量，不记录模型和维度。** 以后无法判断这批向量还能不能和当前问题的向量一起比较。

## 8. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 2 节，用自己的话说明 Embedding 是什么，以及向量和维度是什么。
2. 阅读第 3 节和第 4 节，说明余弦相似度比较的是什么，以及为什么文档和问题必须用同一个 Embedding 规则。
3. 运行第 6 节示例，按 6.3 核对演示、近义问法、病假问题排错、自检、空白问题和非法维度。
4. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
5. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
6. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个本地可运行的命令行脚本：
   - 能把至少两块带来源的文字变成固定维度的向量。
   - 能对一个问题生成同样规则下的向量，并按余弦相似度排序。
   - 排序结果保留每个切块的来源文件名，以及标题路径或页码。
   - 说明你用的是教学向量，还是某个真实 Embedding 模型。如果是教学向量，要写明它不能代表语义理解。
   - 同一段文字重复生成的向量应当一致。
   - 提供一次自检，或在笔记中写出你实际跑过的场景对照。
   - 默认演示不依赖真实密钥，也不要求今天接入向量库。
2. **工程规范。** 带类型标注。不要用 `eval`。`.venv/` 和 `.env` 不被提交。作业文件里不出现密钥。
3. **边界处理。** 空白文本、维度不一致、零向量、维度参数不合法，要有明确结果，不能给出一个假装正常的相似度。问题和切块如果不是同一套规则生成的，不能拿来排序。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. Embedding 是什么？为什么切块之后还要把文字变成向量？
2. 余弦相似度比较的是什么？为什么文档切块和用户问题必须用同一个 Embedding 模型？
3. 今天的教学向量为什么不能当成训练过的语义模型？相似度高为什么不等于这块一定能回答问题？

## 编写时的验证记录

这一节只记录编写本页时实际跑过的结果。没有调用真实 Embedding 模型。第 6.2 节代码与本次运行的脚本一致。各场景和自检结果见第 6.3 节。

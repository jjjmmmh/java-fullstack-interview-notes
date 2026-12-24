# 第 2 周第 8 天：多块代码审查结果聚合、去重、Diff 行号落地校验与部分失败降级（Map-Reduce 审查汇总）

- 日期：2026-12-24
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 1 周第 7 天](../../week-01/day-07/README.md)

Day 7 已经能把一份多文件 Unified Diff 解析出来，过滤不宜送审的文件，再按 Hunk 和 Token 预算切成多块。拆块解决了「一次请求装不下」的问题。今天要处理拆完之后立刻出现的四件工程事：各块结果是散的；相邻块可能把同一个问题报两遍；模型可能编造本次 Diff 里没有的文件或行号；某一块超时或校验失败时，整份报告既不能崩掉，也不能假装全部通过。今天把这些收成一条 Map-Reduce 审查汇总流水线：各块继续独立审查，汇总、落地校验、去重和降级交给确定性的 Python 代码。

## 今天结束时你手里有什么

1. 你能用大白话讲清：Day 7 分块之后，为什么还会出现结果分散、跨块重复报错、幻觉文件/行号、部分块失败这 4 个工程难题。
2. 你能画出 Map-Reduce 审查汇总流水线，并说明 Reduce 为什么优先用确定性 Python 代码，而不是再把各块结果丢给 LLM 做二次总结。
3. 你能基于 `dict[str, set[int]]` 的 Diff 索引表，把每条 finding 分成 `verified`、`unverified_line`、`dropped_hallucination`，并讲清「行号合法不等于审查结论正确」。
4. 你能设计确定性去重键 `(file_path, line, category)` 和行号邻近桶，并在碰撞时保留更严重、信息更完整的条目。
5. 你能在部分块失败时把整体状态标成 `partial`，保留成功块结果，显式记录 `failed_chunks`，并且不宣称「无问题」。
6. 你读过并能运行今天的本地模拟示例。它不访问网络，跑完会打印校验、去重、汇总和降级后的报告。
7. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1 阶段（第 1–2 周：LLM 与 Prompt 基础，交付结构化「代码审查」小工具）的第 8 天，也是第 2 周的第一天。总览在 [学习线入口](../../README.md)。这一阶段的交付物仍是那个结构化的代码审查小工具：输入代码或 diff，输出符合 Schema 的审查意见。

**为什么今天先做汇总，而不是先接 RAG。** Day 7 把一份大 Diff 切成了模型吃得下的块。切完之后，程序手里是一叠「这一块自己的 JSON」。读报告的人要的是一份能定位、能去重、能看出哪些块没审完的总表。如果这一步还没写对，后面即使检索到了跨文件上下文，汇总层仍会把重复评论、钉错位置的评论和失败块搅在一起。

**后面几天怎么用到今天。** 第 2 周会继续把审查小工具补完整。只看 Diff，模型看不见没改动的调用方、配置和父类。第 3–4 周的 RAG 会从仓库里检索相关片段，补上跨文件上下文。今天先把「多块结果怎样收成一份说得清的报告」写对。后面检索回来的片段，最终仍要落到今天这种可校验、可去重、失败时说得清的汇总层。

**边界。** 今天不实现 RAG，也不重新发明 Day 7 的 Diff 解析器。今天的示例直接内置一份 Day 7 风格的 Diff 索引，以及一组模拟的多块 finding。编写本页时没有配置可用的模型服务，因此没有真实模型回复可记录。示例里的 finding、超时和幻觉文件名，都是脚本内置样例，用来把流水线跑清楚。

## 2. 承上启下：分块解决了装不下，也带来了 4 个新难题

把 Day 7 想成「把一份很长的材料拆成几次都能送进去的阅读」。今天处理的是「几次阅读的答卷怎么收成一份成绩单」。

| Day 7 已经做到的事 | 今天要补上的缺口 |
| --- | --- |
| 解析 Unified Diff，行号按新文件（`+` 侧）计算 | 模型报回来的文件名和行号，还要对照这份 Diff 再验一遍 |
| 过滤 lockfile 等文件，并写入 `skipped_files` | 汇总报告继续显式记账：幻觉条目、去重丢弃、失败块都不能静默消失 |
| 按文件、Hunk、Token 预算切块 | 切完之后，各块 finding 要合并、去重、定级 |
| 单文件失败走该文件的 fallback | 多块场景下，部分块失败时整体状态是 `partial`，成功块的结果要留下 |

**难题 1：结果分散。** 5 个 Chunk 会得到 5 份 JSON。调用方、评论机器人和后续统计，要读的是一份总报告。如果只把 5 份 JSON 打印在日志里，后面每一步都要自己再合并一次。

**难题 2：跨块重复报错。** 同一个文件被拆成相邻两块时，两块都能看见同一处 SQL 拼接的上下文。模型很容易在两块里各报一次。读报告的人会以为有两个问题。对照 Java：两个线程各自往同一个 `List` 里 `add` 同一条业务记录，列表不去重，页面上就会出现两条一样的告警。

**难题 3：模型编造不存在的文件或行号。** Day 2 讲过幻觉：模型可以写出读起来很像真的内容。审查场景里，常见形态是：报了一个本次 Diff 没有改过的文件；或者文件名对了，行号却钉在没有变更的那一行。评论如果按这个位置跳转，开发者会打开错误的地方。

**难题 4：部分块超时或校验失败。** Day 6 讲过超时和明确失败兜底。Day 7 把单文件失败收成该文件的 `fallback`。多块之后，失败的单位变成 Chunk。5 块里有 1 块超时，另外 4 块的结果仍然有用。整次任务直接崩溃，会丢掉已经审完的部分。把失败块悄悄当成「没有发现问题」，报告会写成整份通过。

**一个具体例子。** 今天内置样例里有 4 块：`chunk-01` 和 `chunk-02` 都审 `OrderController.java`，`chunk-03` 审 `UserService.java`，`chunk-04` 审 `PaymentService.java` 并且模拟超时失败。成功块交回来的 finding 里，同时有合法条目、重复条目、偏移行号和幻觉文件名。Reduce 要把它们收成一份 `partial` 报告。

## 3. Map-Reduce 审查汇总流水线

### 3.1 Map 和 Reduce 分别是什么

**是什么。** Map-Reduce 是一种先拆开做、再汇总的处理方式。放到今天的审查工具里：

- **Map（映射）**：每一块 Diff 独立送审。一块的输入是这一块的路径、Hunk 和截断标记。一块的输出是这一块自己的结构化 finding，或者一次明确失败。各块之间这时先不互相改对方的结果。
- **Reduce（汇总）**：把所有块的结果收成一份报告。这一步做落地校验、丢掉幻觉文件、去重、统计失败块、给出整体状态和风险等级。

对照 Java：Map 像把一份大列表切成几段，每段交给一个任务去处理，得到局部 `List<Finding>`。Reduce 像主线程把这些局部列表收上来，做校验、去重，再写成一个 `ReviewReport` DTO。

**为什么先 Map 再 Reduce。** 分块已经决定了「每次只看一块」。如果 Map 阶段就让模型看见全部块的结果，上下文窗口又会回到 Day 7 之前的问题。各块先独立完成，Reduce 再处理结构化字段，窗口压力留在单块审查里。

### 3.2 流水线顺序

```text
Day 7：解析 Diff，得到 dict[str, set[int]] 行号索引，并切成多个 Chunk
        |
        v
Map：各块独立审查
  成功 -> 该块 findings（仍是模型或模拟输出，尚未落地）
  失败 -> 记录 chunk_id、文件列表、失败原因
        |
        v
Reduce 第 1 步：Pydantic 校验每条 finding 的字段
        |
        v
Reduce 第 2 步：行号落地校验 Grounding
  verified / unverified_line / dropped_hallucination
        |
        v
Reduce 第 3 步：确定性去重
  精确键 (file_path, line, category)
  再按行号邻近桶合并
        |
        v
Reduce 第 4 步：整体风险定级 + 部分失败降级
  有失败块 -> status=partial，写入 failed_chunks
  绝不能在有失败块时宣称「无问题」
        |
        v
一份 AggregatedReport
```

顺序固定。先校验字段，再核对位置，再去重，最后定级。如果先去重再落地，一条幻觉 finding 可能因为文件名碰巧和另一条重复，被卷进「保留更完整的那条」，幻觉就被洗成了正式问题。

### 3.3 为什么 Reduce 优先用确定性 Python 代码，而不是再调一次 LLM

**是什么。** 确定性代码的意思是：同样的输入，每次都走出同样的分支，得到同样的字段。`file_path` 在不在索引表里、`line` 在不在那个 `set` 里、两条 finding 的去重键是否相等，这些判断不需要模型发挥。

**为什么不要把各块 JSON 再交给模型写一段「总评」。**

1. **汇总规则必须可复查。** 去重键、行号集合、失败块列表，都是程序里的明确规则。面试和排障时，你要能指着代码说：这条为什么留下，那条为什么丢掉。再让模型总结一次，留下和丢掉的理由会变成一段自然语言，下次还可能换一种说法。
2. **二次总结会引入新的幻觉。** 模型做总评时，可能补上各块原文里没有的文件名，也可能把 `partial` 写成「整体看起来没有大问题」。Day 2 讲过：没有材料支撑的句子，读起来也可以很通顺。
3. **失败状态会被说软。** 一块超时是硬事实。确定性代码会把 `status` 写成 `partial`，并把 `failed_chunks` 留下来。模型总评更容易写成「其余部分未发现明显问题」，读的人会漏看失败块。
4. **成本和稳定性。** 各块已经为审查付过一次模型调用。Reduce 做的是集合运算和字段比较，用 Python 就能完成。再调一次模型，会多一次超时、截断和 Schema 失败的机会。Day 4 和 Day 6 已经说明：模型输出仍要校验，失败仍要兜底。Reduce 如果再引入一次模型调用，等于给汇总层又加了一处会失败的外部依赖。

**模型还可以做什么。** 单块审查仍然可以交给模型，因为「这段 Diff 有没有 SQL 拼接」需要理解代码。Reduce 处理的是已经结构化的 finding：位置在不在、是否重复、失败了几块、最高严重级别是什么。这些是程序的工作。

**边界。** 确定性 Reduce 保证的是汇总规则稳定。它不保证 Map 阶段的审查意见正确。模型可以把一处正常的日志打印标成 `high`，只要文件和行号落在 Diff 里，今天的落地校验仍会标成 `verified`。结论对不对，要靠审查标准、后续评测和人工复核。

## 4. Diff 索引表与行号落地校验（Grounding）

### 4.1 索引表是什么

**是什么。** Grounding 在这里的意思是「落地」：模型说的位置，要能在本次真实材料里找到对应的钉子。Day 7 解析 Unified Diff 之后，程序已经能按新文件（`+` 侧）数出每个文件里出现过的行号。今天把这份结果收成一张索引表：

```text
dict[str, set[int]]
```

- **键 `str`**：文件路径，例如 `src/main/java/demo/OrderController.java`。
- **值 `set[int]`**：这个文件在本次 Diff 里，新文件一侧出现过的有效行号。上下文行和新增行都可以进入这个集合。删除行在新文件里已经不存在，不进入这个集合。

对照 Java：这很像 `Map<String, Set<Integer>>`。查一个路径，拿到这个文件允许钉评论的行号集合。`contains` 一次就能判断行号在不在。

今天示例内置的索引表是：

| 文件 | `+` 侧有效行号 |
| --- | --- |
| `src/main/java/demo/OrderController.java` | 20, 21, 22, 23, 41, 42, 43, 44, 45 |
| `src/main/java/demo/UserService.java` | 10, 11, 12, 13, 14, 15, 16, 17 |
| `src/main/java/demo/PaymentService.java` | 20, 21, 22, 23 |

`GhostDao.java` 不在这张表里。`OrderController.java` 的第 40 行也不在这个文件的行号集合里。Day 7 的例子里，SQL 拼接落在新文件第 42 行；第 40 行是旧文件一侧的位置，不能直接当成今天的有效 `+` 侧行号。

**为什么索引只收本次 Diff 的行号。** 今天的审查输入是这一份变更。模型如果评论一个没改过的文件，或者评论一行没出现在本次变更窗口里的代码，程序至少要知道：这条意见没有钉在本次 Diff 的钉子上。它可能是模型记错了位置，也可能是在评论窗口外面的旧代码。两种情况都不能直接当成「本次变更引入的问题」。

### 4.2 三种落地结果

对每条已经通过字段校验的 finding，按下面的顺序判断：

1. **`file_path` 不在索引表的键里。** 标成 `dropped_hallucination`。文件都不在本次 Diff 中，这条按幻觉拦截，丢弃并计数。它不进入正式问题列表，但要出现在 `dropped_hallucinations` 里，避免静默消失。
2. **文件在表里，但 `line` 不在该文件的 `set[int]` 里。** 标成 `unverified_line`。文件确实是这次改过的，行号却没有命中变更行。可能是模型数错了行，也可能是它在评论附近的旧代码。今天的策略是降级保留，放进 `unverified_findings`，供人工复核。
3. **文件在表里，并且 `line` 命中该文件的有效行号。** 标成 `verified`。位置落到了本次 Diff 的变更行上。它可以进入正式问题列表，后面再参与去重和定级。

| 状态 | 判断 | 报告里怎么处理 |
| --- | --- | --- |
| `verified` | 文件在本次 Diff 中，行号命中 `+` 侧有效行号 | 进入 `findings`，参与去重和风险定级 |
| `unverified_line` | 文件在本次 Diff 中，行号未命中变更行 | 进入 `unverified_findings`，降级保留，供人工复核 |
| `dropped_hallucination` | 文件不在本次 Diff 中 | 进入 `dropped_hallucinations`，拦截丢弃并计数 |

**一个具体例子。** 内置样例里：

- `OrderController.java` 第 42 行、`sql_injection`：文件和行号都命中，落地为 `verified`。
- `OrderController.java` 第 40 行：文件在 Diff 里，40 不在 `{20, 21, 22, 23, 41, 42, 43, 44, 45}` 中，落地为 `unverified_line`。
- `UserService.java` 第 99 行：文件在 Diff 里，99 不在该文件的行号集合里，同样是 `unverified_line`。
- `GhostDao.java` 第 8 行：文件不在索引表里，落地为 `dropped_hallucination`。

### 4.3 边界：行号合法不等于审查结论正确

**是什么。** `verified` 只回答一个问题：这条 finding 的文件和行号，能不能在本次 Diff 的索引表里对上。它没有回答另外三个问题：

1. 这一行真的有模型所说的缺陷吗？
2. 严重级别标成 `high` 或 `critical` 是否恰当？
3. 修改建议能不能直接用？

模型完全可以指着第 42 行，给出一条位置正确、结论错误的意见。例如把一次正常的参数绑定说成 SQL 注入。落地校验会放行这条 finding，因为它钉在了真实变更行上。后面的人工复核、静态检查和评测，才继续判断结论本身。

**为什么仍然要做落地校验。** 位置错误的评论，开发者连核对的起点都没有。先把「文件是编的」和「行号没钉上」分开，报告才能决定丢弃还是留给人看。位置核对是入场检查，类似 Java 里先做 Bean Validation：字段格式对了，只说明这份 DTO 可以进入后续业务，不说明业务结论已经正确。

**另外几条边界。**

- 索引表只覆盖本次 Diff 出现过的 `+` 侧行号。它不知道仓库里这个文件一共有多少行。第 99 行对 `UserService.java` 来说，今天只能判定「没命中本次变更行」。
- 路径必须和索引表的键一致。`OrderController.java` 和 `src/main/java/demo/OrderController.java` 在程序里是两个不同的字符串。今天示例要求 finding 使用与索引表相同的路径。作业里如果要做路径归一化，先把规则写清楚，再查表。
- 落地校验依赖 Day 7 的行号计算。如果上游按旧文件行号建索引，后面每条 `verified` 都会钉错地方。

## 5. 确定性去重（Deduplication）

### 5.1 为什么会重复报

**相邻 Hunk。** Day 7 在单文件超预算时按 Hunk 切块。`OrderController.java` 的两个 Hunk 可能分别进入 `chunk-01` 和 `chunk-02`。第二块的模型有时仍会评论第一块已经报过的第 42 行，因为它在文件头或提示里看到了同一个路径。

**同一处问题被拆成邻近两行。** 第 42 行在拼 SQL，第 43 行在执行这条 SQL。两块模型可能一个钉 42、一个钉 43。对人来说这是同一处问题，对精确行号来说这是两个键。

**类别写法不一致。** 一块写 `sql_injection`，另一块写 `SQL-Injection`。如果不先归一化，去重键会对不上，重复条目会留下来。

对照 Java：两个 `Finding` 对象如果只比较内存地址，内容相同也不会相等。你要先定义业务上的相等键，再放进 `Map` 或 `Set`。今天的去重键就是这个业务键。

### 5.2 去重键和邻近桶

今天分两步。

**第一步：精确键。**

```text
(file_path, line, category)
```

- `file_path`：同一文件才可能是同一处问题。
- `line`：同一行。
- `category`：同一类问题。比较前先归一化：去掉首尾空白，转成小写，把空格和连字符收成下划线。于是 `SQL-Injection` 和 `sql_injection` 会变成同一个类别。

两条 finding 的精确键相同，就是一次碰撞。

**第二步：行号邻近桶。** 精确键处理完之后，把「同一文件、同一类别、同一落地状态」的条目按行号排序。如果后一条的行号与当前桶里最后一条的行号相差不超过窗口，就放进同一个邻近桶。今天示例的窗口是 2。第 42 行和第 43 行会进入同一桶；第 42 行和第 40 行如果落地状态不同，不会被这一步并掉。

**为什么邻近桶还要带上落地状态。** `verified` 的第 42 行和 `unverified_line` 的第 40 行，处理方式不同。一条可以进入正式列表，一条要留给人复核。如果只按行号邻近合并，留给人看的那条可能被正式条目吞掉，人工复核的入口就没了。

### 5.3 碰撞时留哪一条

碰撞之后只留一条。比较规则按顺序：

1. **优先保留 `verified`。** 位置已经落到变更行上的条目，比行号未命中的条目更适合进入正式列表。
2. **再保留更严重的级别。** 顺序是 `critical` > `high` > `medium` > `low`。同一处问题被一块标成 `high`、另一块标成 `medium` 时，留下 `high`。
3. **严重级别相同，再保留信息更完整的一条。** 今天用 `reason` 和 `suggestion` 的字符长度之和当作完整度。写得更具体的原因和建议留下。
4. **仍然打平，保留 `chunk_id` 字典序更小的那条。** 这样同样的输入每次都会留下同一条，去重结果稳定。

被丢掉的条目写入 `dedup_drops`，记下保留的 `chunk_id`、丢掉的 `chunk_id`、文件、行号、类别和命中的规则。去重可以减少重复展示，账还是要留下。

**一个具体例子。** 内置样例里：

- `chunk-01` 报 `OrderController.java` 第 42 行 `sql_injection`，级别 `high`，原因和建议都更完整。
- `chunk-02` 报同一文件第 42 行 `SQL-Injection`，级别 `medium`，文字更短。精确键碰撞后，留下 `chunk-01` 那条。
- `chunk-02` 还报了第 43 行 `sql_injection`。它和留下的第 42 行同文件、同类别、同为 `verified`，行号相差 1，进入邻近桶后被合并。

**边界。** 去重键是工程近似。同一行上如果真有两类不同问题，类别不同，两条都会留下。邻近窗口是 2 还是 5，要按你的评论习惯来定。窗口太大，两处真正不同的问题可能被并成一条。今天先把规则写死，并在报告里留下 `nearby_line_window`。

## 6. 整体风险定级与部分失败降级（Partial Failure）

### 6.1 整体风险怎么定

**是什么。** 风险定级是在去重之后，看留下来的 finding 里最高的严重级别。今天的顺序仍是 `critical` > `high` > `medium` > `low`。正式列表 `findings` 和待复核列表 `unverified_findings` 都参与比较，因为行号没钉准的条目仍可能是真问题，只是位置还要人看。

- 全部块成功，且没有留下任何 finding：`overall_risk` 为 `none`。
- 留下了 finding：`overall_risk` 等于其中最高的严重级别。
- 部分块失败，且成功块没有留下 finding：`overall_risk` 为 `unknown`。这时既没有足够材料说「有问题」，也没有资格说「没问题」。
- 全部块都失败：整体状态是 `failed`，`overall_risk` 为 `unknown`，`has_issues` 为空。

内置样例里，`UserService.java` 第 12 行留下了 `critical` 的 `hardcoded_secret`，所以 `overall_risk` 是 `critical`。这个等级来自成功块已经交回的结果。它和「还有一块没审完」同时成立。

### 6.2 部分失败时整体状态是 partial

**是什么。** Partial Failure（部分失败）指：一次由多块组成的任务里，有的块成功，有的块失败。今天的规则是：

- 全部块成功：`status=completed`，`review_completed=true`。
- 至少一块成功、至少一块失败：`status=partial`，`review_completed=false`。
- 全部块失败：`status=failed`，`review_completed=false`。

失败块写入 `failed_chunks`。每条至少包含：

- `chunk_id`
- 该块覆盖的文件列表 `files`
- 失败原因：`error_type` 和 `error_message`

成功块已经通过校验、落地和去重的结果继续保留。`chunk-04` 超时，不影响 `chunk-01` 到 `chunk-03` 里已经留下的 finding。

**为什么不能整次崩溃。** 另外几块的审查已经做完。直接退出，调用方拿不到这些结果，也看不到究竟是哪一块失败。Day 7 的单文件 fallback 已经练过同一原则：局部失败要隔离。

**为什么不能静默忽略失败块，再宣称「无问题」。** 失败块覆盖的文件这次没有审完。成功块即使一条 finding 都没有，也只说明「已经返回的那些块暂时没留下问题」。`PaymentService.java` 在内置样例里根本没有审查结果。如果报告写 `has_issues=false`，读的人会以为整个变更都看过了。今天的硬规则是：

- 只要存在失败块，`status` 不能是 `completed`。
- `review_completed` 必须是 `false`。
- `has_issues` 不能写成 `false`。成功块留下了问题，就写成 `true`；成功块没留下问题，就写成空值 `null`，表示这次给不出「无问题」的结论。
- `summary` 必须写明存在失败块，不能宣称本次审查无问题。

对照 Java：批量调用 5 个下游服务，1 个超时。你可以返回已经成功的 4 份结果，同时把失败的那一个放进错误列表。你不能把这次批量调用的总状态写成全部成功。

**边界。** `partial` 表示报告不完整，不表示成功块的 finding 作废。读报告的人要同时看三处：留下的问题、待复核的偏移行号、失败块列表。失败原因今天用内置样例里的 `timeout` 来演示。真实系统里，超时、Schema 校验失败、重试耗尽，都可以成为 `error_type`。Day 6 的分类方式可以继续用，今天先保证失败被记账。

## 7. 可运行的完整 Python 示例

### 7.1 运行前准备

示例需要 Pydantic v2。先激活虚拟环境，再安装：

```bash
python -m pip install pydantic
```

系统自带的 `python3` 如果还没装 Pydantic，脚本会提示先安装，然后退出码 1。请在已安装依赖的解释器里运行。本示例不调用模型接口，也不读取 `LLM_API_KEY`。

把下面的代码保存成文件后执行：

```bash
python3 你保存的示例.py
```

脚本会先打印本地模拟说明，再打印 Diff 索引表、各块状态，最后打印 Reduce 汇总报告。

### 7.2 完整示例代码

下面这份脚本把 Schema 校验、落地、去重、定级和部分失败降级放在同一个文件里。内置样例覆盖：合法条目、重复条目、幻觉文件名、偏移行号、失败块。

~~~python
"""第 2 周第 8 天示例：多块审查结果聚合、去重、行号落地校验与部分失败降级。

本脚本不调用真实模型。内置一组模拟的 Diff 索引和多块审查 finding，
用来把校验 → 去重 → 汇总 → 降级报告跑清楚。

运行：
  python3 本文件.py
"""

from __future__ import annotations

import sys
from typing import Any, Literal

try:
    from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
except ImportError:
    print(
        "当前解释器里没有 pydantic 包。请先激活虚拟环境，再执行：python -m pip install pydantic",
        file=sys.stderr,
    )
    raise SystemExit(1) from None


Severity = Literal["low", "medium", "high", "critical"]
GroundingStatus = Literal["verified", "unverified_line", "dropped_hallucination"]
ChunkStatus = Literal["ok", "failed"]
ReportStatus = Literal["completed", "partial", "failed"]

SEVERITY_RANK: dict[str, int] = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}

NEARBY_LINE_WINDOW = 2


class RawFinding(BaseModel):
    """单块模型（或本地模拟）交回来的一条审查意见。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    file_path: str = Field(min_length=1)
    line: int = Field(ge=1)
    category: str = Field(min_length=1)
    severity: Severity
    reason: str = Field(min_length=1)
    suggestion: str = Field(min_length=1)

    @field_validator("file_path", "category", "reason", "suggestion")
    @classmethod
    def strip_text(cls, value: str) -> str:
        text = value.strip()
        if text == "":
            raise ValueError("字段去掉空白后不能为空")
        return text

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "_").replace("-", "_")


class ChunkReviewResult(BaseModel):
    """Map 阶段：一块 Diff 的审查结果，成功或失败都要记账。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    chunk_id: str = Field(min_length=1)
    files: list[str] = Field(min_length=1)
    status: ChunkStatus
    findings: list[RawFinding] = Field(default_factory=list)
    error_type: str | None = None
    error_message: str | None = None

    @field_validator("files")
    @classmethod
    def strip_files(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item.strip()]
        if not cleaned:
            raise ValueError("files 不能为空")
        return cleaned


class GroundedFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_path: str
    line: int
    category: str
    severity: Severity
    reason: str
    suggestion: str
    chunk_id: str
    grounding: GroundingStatus
    grounding_note: str


class FailedChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    files: list[str]
    error_type: str
    error_message: str


class DroppedFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_path: str
    line: int
    category: str
    chunk_id: str
    reason: str


class DedupDrop(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kept_chunk_id: str
    dropped_chunk_id: str
    file_path: str
    line: int
    category: str
    rule: str


class AggregatedReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ReportStatus
    review_completed: bool
    overall_risk: str
    has_issues: bool | None
    summary: str
    findings: list[GroundedFinding]
    unverified_findings: list[GroundedFinding]
    dropped_hallucinations: list[DroppedFinding]
    dedup_drops: list[DedupDrop]
    failed_chunks: list[FailedChunk]
    stats: dict[str, Any]


# Day 7 解析 Unified Diff 之后，可以得到每个文件在新文件（+ 侧）上的有效行号集合。
# 今天的示例直接内置这份索引，不再重新解析 diff 文本。
SAMPLE_DIFF_INDEX: dict[str, set[int]] = {
    "src/main/java/demo/OrderController.java": {20, 21, 22, 23, 41, 42, 43, 44, 45},
    "src/main/java/demo/UserService.java": {10, 11, 12, 13, 14, 15, 16, 17},
    "src/main/java/demo/PaymentService.java": {20, 21, 22, 23},
}


SAMPLE_CHUNK_PAYLOADS: list[dict[str, Any]] = [
    {
        "chunk_id": "chunk-01",
        "files": ["src/main/java/demo/OrderController.java"],
        "status": "ok",
        "findings": [
            {
                "file_path": "src/main/java/demo/OrderController.java",
                "line": 42,
                "category": "sql_injection",
                "severity": "high",
                "reason": "search 方法把 keyword 直接拼进 SQL 字符串，外部输入可以改写查询条件。",
                "suggestion": "改成占位符参数绑定，不要拼接用户输入。",
            }
        ],
    },
    {
        "chunk_id": "chunk-02",
        "files": ["src/main/java/demo/OrderController.java"],
        "status": "ok",
        "findings": [
            {
                "file_path": "src/main/java/demo/OrderController.java",
                "line": 42,
                "category": "SQL-Injection",
                "severity": "medium",
                "reason": "SQL 拼接。",
                "suggestion": "改参数化查询。",
            },
            {
                "file_path": "src/main/java/demo/OrderController.java",
                "line": 43,
                "category": "sql_injection",
                "severity": "high",
                "reason": "同一处 SQL 拼接的下一行仍在执行拼接后的语句。",
                "suggestion": "整段查询改成参数绑定，并复查调用链。",
            },
            {
                "file_path": "src/main/java/demo/OrderController.java",
                "line": 40,
                "category": "sql_injection",
                "severity": "low",
                "reason": "模型把问题钉在了本次 Diff 没有改动的第 40 行。",
                "suggestion": "人工核对该行是否真有问题，以及行号是否数错。",
            },
        ],
    },
    {
        "chunk_id": "chunk-03",
        "files": ["src/main/java/demo/UserService.java"],
        "status": "ok",
        "findings": [
            {
                "file_path": "src/main/java/demo/UserService.java",
                "line": 12,
                "category": "hardcoded_secret",
                "severity": "critical",
                "reason": "示例把数据库口令写进了源码常量。",
                "suggestion": "口令改到环境变量或密钥服务，源码里只留配置名。",
            },
            {
                "file_path": "src/main/java/demo/UserService.java",
                "line": 99,
                "category": "missing_auth",
                "severity": "medium",
                "reason": "模型给出的行号偏离了本次变更窗口。",
                "suggestion": "人工确认第 99 行是否存在，以及是否属于这次修改。",
            },
            {
                "file_path": "src/main/java/demo/GhostDao.java",
                "line": 8,
                "category": "sql_injection",
                "severity": "high",
                "reason": "模型编造了一个本次 Diff 里不存在的文件。",
                "suggestion": "这条不能进入正式问题列表。",
            },
        ],
    },
    {
        "chunk_id": "chunk-04",
        "files": ["src/main/java/demo/PaymentService.java"],
        "status": "failed",
        "findings": [],
        "error_type": "timeout",
        "error_message": "该块审查超时，没有拿到可通过 Schema 校验的结果。",
    },
]


def parse_chunks(payloads: list[dict[str, Any]]) -> list[ChunkReviewResult]:
    chunks: list[ChunkReviewResult] = []
    for index, payload in enumerate(payloads, start=1):
        try:
            chunk = ChunkReviewResult.model_validate(payload)
        except ValidationError as exc:
            details = "；".join(
                f"{'.'.join(str(part) for part in err['loc']) or '(root)'}: {err['msg']}"
                for err in exc.errors()
            )
            raise ValueError(f"第 {index} 块模拟结果没有通过 Schema 校验：{details}") from None
        if chunk.status == "ok" and (chunk.error_type or chunk.error_message):
            raise ValueError(f"{chunk.chunk_id} 标记为 ok，却带着失败原因。")
        if chunk.status == "failed":
            if not chunk.error_type or not chunk.error_message:
                raise ValueError(f"{chunk.chunk_id} 失败时必须写明 error_type 和 error_message。")
            if chunk.findings:
                raise ValueError(f"{chunk.chunk_id} 失败时 findings 必须为空，避免把半截结果当成成功。")
        chunks.append(chunk)
    return chunks


def ground_finding(
    finding: RawFinding,
    *,
    chunk_id: str,
    diff_index: dict[str, set[int]],
) -> GroundedFinding:
    allowed_lines = diff_index.get(finding.file_path)
    if allowed_lines is None:
        return GroundedFinding(
            file_path=finding.file_path,
            line=finding.line,
            category=finding.category,
            severity=finding.severity,
            reason=finding.reason,
            suggestion=finding.suggestion,
            chunk_id=chunk_id,
            grounding="dropped_hallucination",
            grounding_note="文件不在本次 Diff 索引里，按幻觉拦截并丢弃。",
        )
    if finding.line in allowed_lines:
        return GroundedFinding(
            file_path=finding.file_path,
            line=finding.line,
            category=finding.category,
            severity=finding.severity,
            reason=finding.reason,
            suggestion=finding.suggestion,
            chunk_id=chunk_id,
            grounding="verified",
            grounding_note="文件和 + 侧行号都落在本次 Diff 的有效行号集合里。",
        )
    return GroundedFinding(
        file_path=finding.file_path,
        line=finding.line,
        category=finding.category,
        severity=finding.severity,
        reason=finding.reason,
        suggestion=finding.suggestion,
        chunk_id=chunk_id,
        grounding="unverified_line",
        grounding_note="文件在本次 Diff 中，但行号没有命中变更行。降级保留，供人工复核。",
    )


def completeness_score(finding: GroundedFinding) -> int:
    return len(finding.reason) + len(finding.suggestion)


def is_better(candidate: GroundedFinding, incumbent: GroundedFinding) -> bool:
    candidate_verified = 1 if candidate.grounding == "verified" else 0
    incumbent_verified = 1 if incumbent.grounding == "verified" else 0
    if candidate_verified != incumbent_verified:
        return candidate_verified > incumbent_verified
    candidate_rank = SEVERITY_RANK[candidate.severity]
    incumbent_rank = SEVERITY_RANK[incumbent.severity]
    if candidate_rank != incumbent_rank:
        return candidate_rank > incumbent_rank
    candidate_len = completeness_score(candidate)
    incumbent_len = completeness_score(incumbent)
    if candidate_len != incumbent_len:
        return candidate_len > incumbent_len
    return candidate.chunk_id < incumbent.chunk_id


def exact_dedup_key(finding: GroundedFinding) -> tuple[str, int, str]:
    return (finding.file_path, finding.line, finding.category)


def deduplicate(
    findings: list[GroundedFinding],
    *,
    nearby_window: int,
) -> tuple[list[GroundedFinding], list[DedupDrop]]:
    drops: list[DedupDrop] = []
    exact_kept: dict[tuple[str, int, str], GroundedFinding] = {}
    for finding in findings:
        key = exact_dedup_key(finding)
        current = exact_kept.get(key)
        if current is None:
            exact_kept[key] = finding
            continue
        if is_better(finding, current):
            drops.append(
                DedupDrop(
                    kept_chunk_id=finding.chunk_id,
                    dropped_chunk_id=current.chunk_id,
                    file_path=finding.file_path,
                    line=finding.line,
                    category=finding.category,
                    rule="exact_key(file_path, line, category)",
                )
            )
            exact_kept[key] = finding
        else:
            drops.append(
                DedupDrop(
                    kept_chunk_id=current.chunk_id,
                    dropped_chunk_id=finding.chunk_id,
                    file_path=finding.file_path,
                    line=finding.line,
                    category=finding.category,
                    rule="exact_key(file_path, line, category)",
                )
            )

    grouped: dict[tuple[str, str, str], list[GroundedFinding]] = {}
    for finding in exact_kept.values():
        grouped.setdefault(
            (finding.file_path, finding.category, finding.grounding),
            [],
        ).append(finding)

    kept: list[GroundedFinding] = []
    for group in grouped.values():
        ordered = sorted(group, key=lambda item: (item.line, item.chunk_id))
        cluster: list[GroundedFinding] = []
        for finding in ordered:
            if not cluster:
                cluster = [finding]
                continue
            if finding.line - cluster[-1].line <= nearby_window:
                cluster.append(finding)
                continue
            winner = cluster[0]
            for item in cluster[1:]:
                if is_better(item, winner):
                    winner = item
            kept.append(winner)
            for item in cluster:
                if item is winner:
                    continue
                drops.append(
                    DedupDrop(
                        kept_chunk_id=winner.chunk_id,
                        dropped_chunk_id=item.chunk_id,
                        file_path=item.file_path,
                        line=item.line,
                        category=item.category,
                        rule=f"nearby_line_bucket(window={nearby_window})",
                    )
                )
            cluster = [finding]
        if cluster:
            winner = cluster[0]
            for item in cluster[1:]:
                if is_better(item, winner):
                    winner = item
            kept.append(winner)
            for item in cluster:
                if item is winner:
                    continue
                drops.append(
                    DedupDrop(
                        kept_chunk_id=winner.chunk_id,
                        dropped_chunk_id=item.chunk_id,
                        file_path=item.file_path,
                        line=item.line,
                        category=item.category,
                        rule=f"nearby_line_bucket(window={nearby_window})",
                    )
                )

    kept.sort(key=lambda item: (item.file_path, item.line, item.category, item.chunk_id))
    return kept, drops


def highest_risk(findings: list[GroundedFinding]) -> str | None:
    if not findings:
        return None
    return max(findings, key=lambda item: SEVERITY_RANK[item.severity]).severity


def aggregate_report(
    *,
    chunks: list[ChunkReviewResult],
    diff_index: dict[str, set[int]],
    nearby_window: int = NEARBY_LINE_WINDOW,
) -> AggregatedReport:
    failed_chunks: list[FailedChunk] = []
    grounded_kept: list[GroundedFinding] = []
    dropped_hallucinations: list[DroppedFinding] = []
    raw_finding_count = 0

    for chunk in chunks:
        if chunk.status == "failed":
            failed_chunks.append(
                FailedChunk(
                    chunk_id=chunk.chunk_id,
                    files=list(chunk.files),
                    error_type=chunk.error_type or "unknown",
                    error_message=chunk.error_message or "该块审查失败。",
                )
            )
            continue
        for finding in chunk.findings:
            raw_finding_count += 1
            grounded = ground_finding(finding, chunk_id=chunk.chunk_id, diff_index=diff_index)
            if grounded.grounding == "dropped_hallucination":
                dropped_hallucinations.append(
                    DroppedFinding(
                        file_path=grounded.file_path,
                        line=grounded.line,
                        category=grounded.category,
                        chunk_id=grounded.chunk_id,
                        reason=grounded.grounding_note,
                    )
                )
                continue
            grounded_kept.append(grounded)

    deduped, dedup_drops = deduplicate(grounded_kept, nearby_window=nearby_window)
    verified = [item for item in deduped if item.grounding == "verified"]
    unverified = [item for item in deduped if item.grounding == "unverified_line"]

    ok_chunks = sum(1 for chunk in chunks if chunk.status == "ok")
    failed_count = len(failed_chunks)
    if failed_count == 0:
        status: ReportStatus = "completed"
    elif ok_chunks == 0:
        status = "failed"
    else:
        status = "partial"

    review_completed = status == "completed"
    risk_source = verified + unverified
    top_risk = highest_risk(risk_source)

    if status == "failed":
        overall_risk = "unknown"
        has_issues: bool | None = None
    elif status == "partial":
        overall_risk = top_risk or "unknown"
        # 有失败块时，即使成功块暂时没留下问题，也不能写成「无问题」。
        has_issues = True if risk_source else None
    else:
        overall_risk = top_risk or "none"
        has_issues = len(risk_source) > 0

    summary_parts = [
        f"共 {len(chunks)} 块，成功 {ok_chunks} 块，失败 {failed_count} 块。",
        f"原始 finding {raw_finding_count} 条。",
        f"拦截幻觉文件 {len(dropped_hallucinations)} 条。",
        f"去重丢弃 {len(dedup_drops)} 条。",
        f"保留 verified {len(verified)} 条，unverified_line {len(unverified)} 条。",
    ]
    if status == "partial":
        summary_parts.append(
            "存在失败块。已保留成功块的结果，并记录 failed_chunks。"
            "整份报告状态是 partial，不能宣称本次审查无问题。"
        )
    elif status == "failed":
        summary_parts.append("全部块都失败。没有可汇总的审查结论，不能宣称无问题。")
    elif has_issues:
        summary_parts.append("全部块都成功返回。下面的问题列表仍需人工确认审查结论是否正确。")
    else:
        summary_parts.append("全部块都成功返回，且没有留下待处理 finding。行号落地只说明位置对得上 Diff。")

    if unverified:
        summary_parts.append("存在行号未命中变更行的条目，已降级保留，供人工复核。")

    stats = {
        "chunks_total": len(chunks),
        "chunks_ok": ok_chunks,
        "chunks_failed": failed_count,
        "raw_findings": raw_finding_count,
        "dropped_hallucinations": len(dropped_hallucinations),
        "dedup_drops": len(dedup_drops),
        "verified_findings": len(verified),
        "unverified_line_findings": len(unverified),
        "nearby_line_window": nearby_window,
        "files_in_diff_index": len(diff_index),
    }
    return AggregatedReport(
        status=status,
        review_completed=review_completed,
        overall_risk=overall_risk,
        has_issues=has_issues,
        summary="".join(summary_parts),
        findings=verified,
        unverified_findings=unverified,
        dropped_hallucinations=dropped_hallucinations,
        dedup_drops=dedup_drops,
        failed_chunks=failed_chunks,
        stats=stats,
    )


def print_diff_index(diff_index: dict[str, set[int]]) -> None:
    print("Diff 索引表 dict[str, set[int]]（只收录本次变更的 + 侧行号）：")
    for path in sorted(diff_index):
        lines = ", ".join(str(line) for line in sorted(diff_index[path]))
        print(f"  {path}: {{{lines}}}")
    print()


def main() -> None:
    print("当前为本地模拟汇总，未调用真实模型接口")
    print("流水线：Map（各块独立审查，本示例用内置模拟结果）→ Reduce（确定性 Python 汇总）")
    print()
    print_diff_index(SAMPLE_DIFF_INDEX)

    try:
        chunks = parse_chunks(SAMPLE_CHUNK_PAYLOADS)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None

    print("Map 阶段各块状态：")
    for chunk in chunks:
        if chunk.status == "ok":
            print(f"  [ok] {chunk.chunk_id} files={chunk.files} findings={len(chunk.findings)}")
        else:
            print(
                f"  [failed] {chunk.chunk_id} files={chunk.files} "
                f"error_type={chunk.error_type}：{chunk.error_message}"
            )
    print()

    report = aggregate_report(chunks=chunks, diff_index=SAMPLE_DIFF_INDEX)
    print("Reduce 汇总报告：")
    print(report.model_dump_json(indent=2, ensure_ascii=False))

    if report.status != "partial":
        print("内置样例预期整体状态为 partial。", file=sys.stderr)
        raise SystemExit(1)
    if report.review_completed:
        print("存在失败块时 review_completed 必须为 false。", file=sys.stderr)
        raise SystemExit(1)
    if report.has_issues is False:
        print("存在失败块时不能把 has_issues 写成 false。", file=sys.stderr)
        raise SystemExit(1)
    if not report.failed_chunks:
        print("失败块必须写入 failed_chunks。", file=sys.stderr)
        raise SystemExit(1)
    if report.stats["dropped_hallucinations"] < 1:
        print("内置样例应拦截至少 1 条幻觉文件。", file=sys.stderr)
        raise SystemExit(1)
    if report.stats["unverified_line_findings"] < 2:
        print("内置样例应留下至少 2 条 unverified_line。", file=sys.stderr)
        raise SystemExit(1)
    if report.stats["verified_findings"] < 1:
        print("内置样例应留下至少 1 条 verified。", file=sys.stderr)
        raise SystemExit(1)
    if report.stats["dedup_drops"] < 1:
        print("内置样例应去掉至少 1 条重复 finding。", file=sys.stderr)
        raise SystemExit(1)

    print()
    print("本地模拟汇总结束。上面的 finding 是脚本内置样例，没有调用真实接口。")
    print("行号 verified 只说明位置落在本次 Diff 的 + 侧行号集合里，不等于审查结论正确。")


if __name__ == "__main__":
    main()
~~~

读运行结果时，按这个顺序核对：

1. 第一行是「当前为本地模拟汇总，未调用真实模型接口」。
2. 索引表里有 `OrderController.java`、`UserService.java`、`PaymentService.java`，没有 `GhostDao.java`。
3. `chunk-01` 到 `chunk-03` 是 `ok`，`chunk-04` 是 `failed`，失败原因里能看到 `timeout`。
4. 汇总报告的 `status` 是 `partial`，`review_completed` 是 `false`，`has_issues` 是 `true`，`overall_risk` 是 `critical`。
5. `findings` 里能看到 `OrderController.java` 第 42 行的 `verified` 条目，以及 `UserService.java` 第 12 行的 `verified` 条目。第 42 行留下的是 `chunk-01` 那条更严重、信息更完整的意见。
6. `unverified_findings` 里能看到 `OrderController.java` 第 40 行，以及 `UserService.java` 第 99 行。
7. `dropped_hallucinations` 里能看到 `GhostDao.java`。
8. `dedup_drops` 里能看到第 42 行的精确键去重，以及第 43 行的邻近桶去重。
9. `failed_chunks` 里能看到 `chunk-04`、`PaymentService.java` 和失败原因。
10. `summary` 写明存在失败块，不能宣称本次审查无问题。

脚本末尾还会自己核对上述关键结果。核对失败时退出码 1。样例 finding 是脚本内置的演示数据，没有调用真实接口。

## 8. 边界与踩坑

下面每条都是把多块审查结果收成一份报告时会直接碰到的点。没有把它们写成某一次线上事故。

1. **把各块 JSON 再交给模型写总评，当作 Reduce。** 汇总规则要可复查。去重、落地和失败记账用确定性代码完成。模型继续负责单块审查。
2. **先去重，再做落地校验。** 幻觉文件名可能和某条重复规则缠在一起。先落地，再去重。
3. **文件不在本次 Diff 里，仍把 finding 留在正式列表。** 这种条目按 `dropped_hallucination` 拦截，并计数。
4. **文件在 Diff 里、行号没命中，直接丢弃。** 今天把它们标成 `unverified_line`，降级保留，供人工复核。行号可能数错，问题本身仍可能存在。
5. **把 `verified` 理解成「这条审查意见正确」。** `verified` 只说明文件和 `+` 侧行号落在本次 Diff 索引里。
6. **去重前不归一化 `category`。** `SQL-Injection` 和 `sql_injection` 会被当成两类问题，重复条目去不掉。
7. **邻近桶把 `verified` 和 `unverified_line` 并成一条。** 待复核条目会被正式条目吞掉。邻近合并先限制在同一落地状态里。
8. **碰撞时随便留先到的那条。** 先比落地状态，再比严重级别，再比信息完整度，最后用 `chunk_id` 保证稳定。
9. **一块失败就让整个进程退出。** 成功块的结果要留下。失败块写入 `failed_chunks`。
10. **失败块被跳过后，报告写成「无问题」。** 有失败块时，状态是 `partial` 或 `failed`，`has_issues` 不能写成 `false`。
11. **路径写法不一致仍直接查表。** 索引表的键和 finding 的 `file_path` 必须是同一套路径。
12. **把本地模拟 finding 当成模型已经审过真实 PR。** 今天的示例用来确认汇总管道。它没有调用真实模型接口。

## 9. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 2 节，用自己的话列出分块之后的 4 个工程难题。
2. 阅读第 3 节，画出 Map → 校验 → 落地 → 去重 → 定级 / 降级 的顺序，并说明为什么 Reduce 不用再调一次 LLM。
3. 对照第 4 节的索引表，手工判断内置样例里 4 条典型 finding 分别属于 `verified`、`unverified_line` 还是 `dropped_hallucination`。
4. 在虚拟环境中安装 Pydantic v2。运行今天的示例，按第 7.2 节的 10 条核对结果。
5. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
6. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
7. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个本地可运行的「多块审查结果汇总」脚本：
   - 内置或接收一份 `dict[str, set[int]]` Diff 索引，以及多块审查结果。
   - 用 Pydantic 校验每条 finding 的字段。
   - 对每条 finding 做行号落地校验，区分 `verified`、`unverified_line`、`dropped_hallucination`。
   - 幻觉文件拦截丢弃并计数；行号未命中的条目降级保留，供人工复核。
   - 用确定性规则去重。至少实现归一化去重键 `(file_path, line, category)`；碰撞时保留更严重或信息更完整的条目。行号邻近桶可以作为加分实现，做了就要在报告里写明窗口。
   - 部分块失败时，整体状态为 `partial`，保留成功块结果，并在 `failed_chunks` 里记录 `chunk_id`、文件列表和失败原因。
   - 有失败块时，不能宣称「无问题」，`has_issues` 不能写成 `false`。
   - 内置样例至少覆盖：合法条目、重复条目、幻觉文件名、偏移行号、失败块。运行后打印完整的校验 → 去重 → 汇总 → 降级报告。
   - 本作业以本地模拟数据为主，不要求调用真实模型接口。
2. **工程规范。** 带类型标注。解析和校验使用 Pydantic，不要用 `eval`。`.venv/` 和 `.env` 不被提交。本课程的忽略规则在 [`agent-study/.gitignore`](../../.gitignore)。虚拟环境放在 `agent-study/` 下面。作业文件里不出现密钥。
3. **边界处理。** 索引表为空、某块缺少 `chunk_id`、finding 缺字段、失败块没有写原因时，给出能读懂的说明。路径不在索引表中的 finding 不能进入正式问题列表。有失败块时，`review_completed` 为 `false`，`failed_chunks` 不能省略。去重和丢弃都要留下记录，不能静默消失。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. 为什么多块审查的 Reduce 汇总优先用确定性 Python 代码，而不是再调一次 LLM？
2. 行号落地校验如何区分 `verified` / `unverified_line` / `dropped_hallucination`，它的能力边界是什么？
3. 5 个 Chunk 里 1 个失败时，为什么既不能整次崩溃、也不能静默忽略后宣称「无问题」？

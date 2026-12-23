# 第 1 周第 7 天：第 1 周收官实战：Git Diff 解析、文件过滤分块与 Token 预算控制（代码审查小工具 v1）

- 日期：2026-12-23
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 1 周第 6 天](../day-06/README.md)

Day 1 把 Python 工程和一次 API 请求做扎实。Day 2 讲清 Token 和上下文窗口。Day 3 把审查任务拆成可检查的 Prompt。Day 4 用 Pydantic 验收 JSON。Day 5 让程序带着 ReAct 护栏去查证。Day 6 把低温度、安全模板、指数退避和明确失败兜底接上。这六块积木已经能审查「你贴进来的那 10 行代码」。真实代码审查的第一道工程门槛比这更靠前：输入通常不是一小段方法，而是一份多文件的 Unified Git Diff。今天把六块积木串起来，做出代码审查小工具 v1：先读懂 diff，再过滤、分块、按预算送审，最后汇总成一份说得清跳过、截断和局部失败的报告。

## 今天结束时你手里有什么

1. 你能用大白话讲清 Unified Diff 里 `diff --git`、`---` / `+++`、Hunk 头 `@@ -旧行,行数 +新行,行数 @@`，以及 `+`、`-`、上下文行各自表示什么。
2. 你能说明：审查报告里的行号必须按新文件（`+` 侧）计算，以及按旧文件行号会在哪里对不上。
3. 你能按三步预处理管道处理一份多文件 diff：过滤并显式记录 `skipped_files`，按文件再按 Hunk 分块，单个 Hunk 仍超预算时显式截断并标记 `truncated=True`。
4. 你能写出 Token 预算公式：模型总上下文窗口 − System Prompt − 输出预留（`max_tokens`）− 安全余量 = 单次 Diff 可用预算，并对比字符粗估与精确分词器的取舍。
5. 你读过并能运行今天的 CLI 示例。没有 API Key 时，它走本地 dry-run，不访问网络。
6. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1 阶段（第 1–2 周：LLM 与 Prompt 基础，交付结构化「代码审查」小工具）的第 7 天，也是第 1 周的收官实战。总览在 [学习线入口](../../README.md)。这一周的交付物仍是那个结构化的代码审查小工具：输入代码或 diff，输出符合 Schema 的审查意见。

**为什么今天先把输入换成 Unified Diff。** 前六天的例子，待审查材料都是一小段 Java。真实 PR 交到你手里时，材料通常是 `git diff` 打出来的一份文本。里面可能同时有业务代码、`package-lock.json`、压缩后的 `app.min.js`、`target/` 里的生成文件，以及一张改过的图片。模型一次能读的 Token 有上限。你如果把整份 diff 原样塞进一次请求，常见结果是：请求超窗失败，或者你在程序里悄悄截一截，再把回复当成「整份 PR 都看过了」。

**后面几天怎么用到今天。** 第 2 周会继续把这个小工具补完整。只看 diff，模型看不见没改动的调用方、配置和父类。第 3–4 周的 RAG 会从仓库里检索相关片段，补上跨文件上下文。第 5–6 周的 Tool Use 会让程序按需去读文件、查定义。今天先把「diff 怎么进模型、超长时怎么切开、切完怎么交代」写对。

**边界。** 今天不实现 RAG，也不把 Day 5 的 ReAct 循环再扩一圈。今天只处理一份本地 Unified Diff：解析、过滤、分块、预算、逐块审查、汇总。示例里的 dry-run 审查结果是脚本按规则生成的演示文本，用来把过滤、截断和局部失败跑清楚。编写本页时没有配置可用的模型服务，因此没有真实模型回复可记录。

## 2. 承上启下：六块积木怎样接到一份多文件 Diff 上

把前六天想成六块积木。今天不新发明审查标准，只换输入形状，并补上输入侧的工程步骤。

| 前几天的积木 | 今天接到哪里 |
| --- | --- |
| Day 1：Python 工程与 API 请求 | CLI 读本地 diff 或内置示例；密钥仍只来自 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` |
| Day 2：Token 与上下文窗口 | 先算单次 Diff 可用预算，再决定一块材料能不能送进去 |
| Day 3：Prompt 任务拆解 | 每一块只审查当前文件的当前片段，行号规则写进任务说明 |
| Day 4：Pydantic 结构化校验 | 每一块的模型输出先校验，再汇总进 `CodeReviewReport` |
| Day 5：ReAct 护栏意识 | 步数、范围和失败都要写在程序里。今天的护栏是：过滤名单、预算上限、截断标记、单文件失败隔离 |
| Day 6：低温度、安全模板、重试兜底 | 审查请求继续用低温度；Prompt 用 `string.Template` 填 Diff，避开 `str.format()`；单块失败走该文件的 fallback，不把整份 PR 写成通过 |

**一个具体例子。** 内置示例 diff 里同时有 `UserService.java`、`OrderController.java`、`package-lock.json`、`web/app.min.js`、`target/generated/Stub.java` 和 `assets/logo.png`。前两个是审查对象。后面四个如果静默丢掉，报告看起来像「这份 PR 只有两个 Java 文件」。今天要求它们出现在 `skipped_files` 里，并写明原因。

## 3. 读懂 Unified Diff：先知道每一行在说什么

### 3.1 Unified Diff 是什么

**是什么。** Unified Diff 是 Git 默认的文本差异格式。`git diff`、GitHub 上的 Files changed、很多代码托管平台的 patch，用的都是这一类格式。Unified 的意思是：旧文件和新文件的差别写在同一份文本里，用行首符号区分「没改的上下文」「删掉的行」「新增的行」。

对照 Java：你可以把一份多文件 diff 想成一次变更集。每个 `diff --git` 块对应一个文件，类似一次提交里的一个 `FileDiff`。Hunk 是这个文件里一段连续的修改窗口，类似「从第几行起，附近这几行变了」。

**为什么审查工具必须先解析它。** 模型可以「看着 diff 说话」，程序却要知道：这是哪个文件、哪些行是新增、行号从哪里开始数、哪些文件根本不该送进模型。解析失败时，后面的过滤、分块和行号都会错。

### 3.2 一份最小例子，逐段拆开

下面是教学用的一小段 Unified Diff。行号是为了讲解加上的，真正的 diff 文件里没有这些编号。

```text
diff --git a/src/main/java/demo/OrderController.java b/src/main/java/demo/OrderController.java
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
```

逐段看：

1. **`diff --git a/... b/...`**：声明「下面开始一个文件的差异」。`a/` 是旧路径，`b/` 是新路径。重命名时两边路径可以不同。解析器看到这一行，就新开一个文件块。
2. **`index 3333333..4444444 100644`**：旧 blob、新 blob 和文件模式。审查正文通常用不到它，解析时可以留在文件头里。
3. **`--- a/src/main/java/demo/OrderController.java`**：旧文件。新建文件时这里是 `--- /dev/null`。
4. **`+++ b/src/main/java/demo/OrderController.java`**：新文件。删除文件时这里是 `+++ /dev/null`。
5. **`@@ -40,5 +41,6 @@ public class OrderController {`**：这是 Hunk 头。Hunk 是「这一段连续修改」。`@@` 中间的数字这样读：
   - `-40,5`：旧文件从第 40 行开始，这一段覆盖 5 行。
   - `+41,6`：新文件从第 41 行开始，这一段覆盖 6 行。
   - 行数省略时，按 1 处理。例如 `@@ -1 +1 @@` 表示新旧两边都从第 1 行起、各 1 行。
   - `@@` 后面的文字是给人看的上下文提示，常见是所在方法或类的签名。程序不要把它当成代码行。
6. **行首符号**：
   - 行首是空格：上下文行。旧文件和新文件都有这一行，用来定位。
   - 行首是 `-`：旧文件有、新文件没有。这是删除。
   - 行首是 `+`：新文件有、旧文件没有。这是新增。
   - 行首是 `\ No newline at end of file`：上一行在文件末尾没有换行。它不是代码。

**为什么新文件从 41 行开始，旧文件从 40 行开始。** 这个文件前面如果已经插入过一行，后面 Hunk 的新行号就会比旧行号大 1。审查的是「改完之后的代码现在长什么样」，所以定位问题要落在新文件上。

### 3.3 为什么审查报告的行号必须按新文件（+ 侧）计算

**是什么。** 报告里的 `line` 字段，指向修改完成后的文件行号。也就是 `+++` 那一侧、Hunk 头里 `+新行` 开始数出来的行号。

**为什么不能按旧文件数。** 开发者打开 PR 时，看到的是新文件。评论如果写「第 40 行有 SQL 拼接」，而第 40 行在新文件里已经变成别的语句，评论就钉错位置。删除行在新文件里已经不存在，通常也不该把问题钉在一条已经删掉的旧行上。新增行和仍然保留的上下文行，才有稳定的新文件行号。

**怎么数。** 从 Hunk 头的 `+新行` 起步。然后逐行往下走：

- 遇到上下文行（行首空格）：这一行占用一个新文件行号，然后加 1。
- 遇到新增行（行首 `+`）：这一行的新文件行号就是当前计数，然后加 1。
- 遇到删除行（行首 `-`）：新文件里没有这一行，计数不动。

用上面的例子走一遍。Hunk 从新文件第 41 行开始：

| Diff 行 | 新文件行号 | 说明 |
| --- | --- | --- |
| `     public List<Order> search(...)` | 41 | 上下文 |
| `-        return repo.findAll();` | （无） | 删除，新文件行号不前进 |
| `+        String sql = "...'" + keyword + "'";` | 42 | 新增。若这里有问题，报告应写 `line=42` |
| `+        return jdbc.query(sql);` | 43 | 新增 |
| `     }` | 44 | 上下文 |
| ` }` | 45 | 上下文 |

今天示例的 dry-run 会按这个规则给新增的 SQL 拼接标行号。你读报告时，应看到 `OrderController.java` 的问题落在 `line=42`。

**边界。** 只看当前 Hunk，你知道「新文件第 42 行附近改了什么」。你仍然不知道 `keyword` 从哪个调用方传进来，也不知道 `jdbc.query` 有没有在别处做过转义。行号规则解决的是「钉在哪一行」。跨文件上下文是后面几周要补的另一件事。

### 3.4 二进制文件在 Diff 里长什么样

图片、压缩包、编译产物常常没有可读的 `+` / `-` 行。Git 会写成：

```text
diff --git a/assets/logo.png b/assets/logo.png
index aaaaaaa..bbbbbbb 100644
Binary files a/assets/logo.png and b/assets/logo.png differ
```

或者给出 `GIT binary patch`。这类内容送进文本模型，既占预算，也审不出有意义的代码问题。今天把它们归入过滤，并写进 `skipped_files`。

## 4. 三步预处理管道：过滤、分块、Token 预算

把一份多文件 diff 送进模型之前，程序先走三步。顺序固定：先决定哪些文件不审，再把剩下的文件切成模型吃得下的块，最后用预算检查每一块。

```text
Unified Diff 文本
        |
        v
   解析成文件块和 Hunk
        |
        v
   过滤 Filter  ----跳过---->  skipped_files（路径 + 原因）
        |
        v
   分块 Chunking
     先按文件
     单文件超预算再按 Hunk
     单 Hunk 仍超预算则截断并 truncated=True
        |
        v
   Token 预算检查
        |
        v
   逐块组装 Prompt 并审查
        |
        v
   按文件汇总 CodeReviewReport
```

### 4.1 文件过滤（Filter）：跳过可以，但必须记账

**是什么。** 过滤是按路径、文件类型和 diff 形态，决定某个文件这次不送进模型。跳过的文件进入 `skipped_files`，每条至少有路径和原因。

今天示例使用的跳过规则：

| 原因字段 | 什么样的文件 | 为什么跳过 |
| --- | --- | --- |
| `binary_file` | diff 里出现 `Binary files ... differ` 或 `GIT binary patch`，或后缀是 `.png`、`.jar`、`.class` 这类二进制 | 文本模型读不懂，也占预算 |
| `lockfile` | `package-lock.json`、`pnpm-lock.yaml`、`yarn.lock`、`poetry.lock` 等锁文件 | 锁文件又长又碎，通常由包管理器生成。人工审查优先看清单文件和业务代码 |
| `minified_asset` | `*.min.js`、`*.min.css` | 压缩后几乎没有可读结构，模型容易空转 |
| `build_artifact_dir` | 路径落在 `dist/`、`build/`、`target/`、`node_modules/`、`out/` | 构建产物和依赖目录，不是这次要审的源码 |
| `deleted_file` | `+++ /dev/null` | 新文件已经不存在。今天的行号规则按 `+` 侧计算，删除文件先显式跳过 |
| `source_map` | `*.map` | 源映射文件通常又长又不是手写逻辑 |

**为什么必须显式记录，不能静默丢弃。** 静默丢弃之后，报告里只剩下「审过的文件」。读报告的人会以为：没出现的文件要么没改，要么已经审过且没问题。锁文件里如果被人手工改过下载地址，或者 `target/` 里误提交了生成代码，静默跳过会把这些变更从视野里抹掉。记账的意思是：这次没审，原因是什么，报告里看得到。

对照 Java：日志里吞掉一个失败的下游调用，监控面板会显示「一切正常」。过滤也一样。跳过是一种明确决定，要留下记录。

**怎么做。**

1. 解析出每个文件的路径。优先用 `+++` 行；新路径是 `/dev/null` 时，再退回旧路径。
2. 按上表判断。命中任何一条，就标记 `status=skipped`，写入 `skip_reason`，并追加到 `skipped_files`。
3. 终端打印 `[skipped] 路径 reason=原因`。
4. 未命中的文件才进入分块和审查。

**边界。** 过滤名单是工程取舍，不是「这些文件永远没有风险」。锁文件变更有时也值得人看一眼，例如依赖被换成陌生源。今天的工具选择先跳过，同时把路径和原因交给人。第 2 周如果要加「锁文件只做摘要、不送全文」，仍然要先留下这条跳过记录。

### 4.2 分块策略（Chunking）：先按文件，再按 Hunk，最后才截断

**是什么。** 分块（Chunking）是把一份太长的材料切成多次请求都能装下的片段。今天的顺序是：

1. **按文件拆分。** 一个文件的完整 diff 如果不超过单次预算，就作为一块送审。文件是审查报告的自然单位：跳过、成功、失败都按文件记账。
2. **单文件超预算时，按 Hunk 切分。** 同一个文件里可能有多个 Hunk。能装进当前块的 Hunk 就装进去；装不下就新开一块。每一块都带上该文件的文件头，避免模型不知道自己在看哪个路径。
3. **单个 Hunk 仍超预算时，显式截断。** 按行留下还能装进预算的前缀，并在末尾写入截断标记。该块和该文件都标记 `truncated=True`。

**为什么不按固定行数一刀切。** 按 200 行切开，可能把一个 Hunk 的上下文和新增行拆散，行号更难对齐。Hunk 本身就是 Git 划好的修改窗口，按它切，定位信息还在。

**为什么截断必须显式标记。** 截断之后，模型只看见前缀。它如果回复「没有发现问题」，这句话最多覆盖仍看得见的那些行。程序如果把 `truncated` 藏起来，汇总报告就会把一次不完整的阅读写成整文件通过。今天的规则是：

- 块上有 `truncated=True`。
- 文件结果上有 `truncated=True`。
- 文件 `message` 写明：材料被截断，结论只覆盖可见片段，不能当成整文件无问题。
- 汇总 `summary` 写明有多少文件被截断。
- 只要存在截断或局部失败，`review_completed` 为 `false`。

**一个具体例子。** `OrderController.java` 在内置示例里有两个 Hunk。默认预算很大时，整个文件是 1 块。你把 `--max-diff-tokens` 降到 280 时，这个文件会拆成 2 块，每块各自不超过 280。再看 `--scenario truncate`：内置的 `ReportBuilder.java` 只有一个很长的 Hunk。预算被设成 80 之后，这一 Hunk 装不下，脚本截断并标记 `truncated=True`。

**边界。** 按 Hunk 切开之后，同一文件的两块是分开审查的。第一块里的变量，第二块不一定看得到。这是分块的代价。今天用文件级汇总把各块的 `issues` 合在一起。跨块推理留给后面的上下文补齐。

### 4.3 Token 预算分配（Context Budget）

**是什么。** 上下文窗口（Context Window）是模型一次请求里，输入加输出能够占用的 Token 上限。Day 2 已经讲过。今天要把它拆成一份可计算的预算，专门留给 Diff 正文。

公式：

```text
单次 Diff 可用预算
  = 模型总上下文窗口
  - System Prompt 占用的 Token
  - 输出预留（max_tokens）
  - 安全余量
```

用今天示例的默认数字走一遍。这些数字是教学起点，不是某个线上模型的官方窗口：

```text
8192  上下文窗口
-  57  System Prompt（字符粗估，实际以你跑出来的数为准）
- 512  输出预留 max_tokens
- 256  安全余量
= 7367 单次 Diff 可用预算
```

命令行如果传了 `--max-diff-tokens`，示例会取「你给的数字」和「公式算出的上限」里较小的那个。这样演示截断时可以把预算临时收窄，又不会超过窗口公式允许的上限。

**为什么要扣 System Prompt。** System Prompt 每次请求都会送进去。它规定「只输出 JSON」「行号按 + 侧计算」。如果预算按整个窗口都分给 Diff，System Prompt 再塞进去，总长度就会顶到窗口。Day 2 讲过：`system` 里的格式约定不能在裁剪时被丢掉。今天把它算进固定开销。

**为什么要扣输出预留 `max_tokens`。** 窗口装的是输入加输出。你给回复留了 512 个 Token，输入侧就不能把 8192 全部用完。Day 2 和 Day 6 都讲过：`max_tokens` 是生成长度的硬刹车。预算公式里必须先把这块地方留出来，否则输入把窗口填满，回复还没写完就被截成半截 JSON。

**为什么还要安全余量。** 字符粗估会有误差。User Prompt 里还有模板固定句子、文件路径、`truncated` 标记。不同服务商对消息外壳的计数也不完全一样。安全余量是故意少分一点给 Diff，降低「估算说装得下，服务端说超窗」的机会。今天示例默认 256。

**字符粗估和精确分词器怎么选。**

| 办法 | 是什么 | 优点 | 边界 |
| --- | --- | --- | --- |
| 字符粗估 | 按字符种类给一个保守数字。Day 2 的 `estimate_tokens` 就是这种：汉字按更贵的方式计，英文和代码按大约两个字符一块计 | 不装第三方包也能跑。适合当安全垫 | 它不是任何一个模型的分词器。中文、英文、代码的真实比例并不相同 |
| 精确分词器，例如 `tiktoken` | 用某一套编码把文本切成 Token 再计数 | 更接近「这一套编码下的真实块数」 | 必须选对编码。`cl100k_base` 和 `o200k_base` 对同一句中文可以给出不同数字。模型换了，编码也可能换 |

今天示例的策略：能导入 `tiktoken` 时，用 `cl100k_base` 计数，并在报告的 `token_method` 里写明；导入失败时，退回 Day 2 的字符粗估，`token_method` 写成 `char_estimate`。两种办法都只用于本地预算。账单和是否超窗，最终以服务端返回的 `usage` 和错误为准。

中文和英文/代码不要共用同一句口诀。Day 2 量过：一句 18 个汉字的中文，在旧编码上可以比一句 61 个字符的英文占用更多 Token。Diff 里还有大量符号、缩进和路径，也不能按英文散文去估。粗估宁可估多，也不要估少。

**边界。** 预算公式管的是「这一次请求里 Diff 正文大概还能占多少」。它不计算费用，也不保证模型一定读懂了截断后的前缀。User Prompt 模板本身也占 Token。今天把模板开销的一部分放进安全余量。你如果把模板写得很长，要把模板也单独计数，再从窗口里扣除。

## 5. 端到端架构与可运行示例

### 5.1 一次审查怎么走完

```text
命令行
  --diff-file 本地.diff     或     内置多文件示例
  --max-diff-tokens 可选
        |
        v
没有 LLM_API_KEY，或指定了 --dry-run
        -> 打印：当前为本地 dry-run，未调用真实模型接口
有密钥且没有 --dry-run
        -> 读取 LLM_BASE_URL / LLM_MODEL，调用兼容接口
        |
        v
解析 Unified Diff
        |
        v
过滤：lockfile / 二进制 / 压缩文件 / 构建目录 ...
        -> skipped_files
        |
        v
按文件、Hunk、预算切块
        -> 超长 Hunk：截断 + truncated=True
        |
        v
string.Template 组装 Prompt（禁止用 str.format() 直接拼 Diff）
temperature=0.2，max_tokens 作为输出预留
        |
        v
JSON 解析 + Pydantic 校验
        成功 -> 该文件 status=ok
        失败 -> 该文件 status=fallback，继续审其他文件
        |
        v
汇总 CodeReviewReport
  文件级状态 ok / fallback / skipped
  truncated 标记
  skipped_files
  stats 统计
```

### 5.2 运行前准备

示例需要 Pydantic v2。先激活虚拟环境，再安装：

```bash
python -m pip install pydantic
```

可选安装 `tiktoken`。不装也能跑，脚本会改用字符粗估。

有密钥、并且要走真实接口时，再安装 `openai`。没有密钥时不要为了跑通把密钥写进文件。

系统自带的 `python3` 如果还没装 Pydantic，脚本会提示先安装，然后退出码 1。请在已安装依赖的解释器里运行。

把下面的代码保存成文件后执行：

```bash
python3 你保存的示例.py --dry-run
python3 你保存的示例.py --dry-run --max-diff-tokens 280
python3 你保存的示例.py --dry-run --scenario truncate --max-diff-tokens 80
python3 你保存的示例.py --dry-run --scenario partial-fail
python3 你保存的示例.py --diff-file 某份本地.diff --max-diff-tokens 400
```

没有 `LLM_API_KEY` 时，即使不写 `--dry-run`，脚本也会自动进入本地演示，并打印：

```text
当前为本地 dry-run，未调用真实模型接口
```

三个 dry-run 场景分别对应今天的三条验收路径：

- 默认场景：解析内置多文件 diff，过滤 lockfile、压缩文件、构建目录和二进制文件，再汇总。
- `--scenario truncate`：内置一份超长 Hunk。未指定预算时，演示预算临时设为 80，用来触发截断。
- `--scenario partial-fail`：内置文件里有一个 `BrokenService.java`。本地演示故意让这个文件的「模型输出」变成非法 JSON，用来确认该文件走 fallback，其他文件的结果还在。

### 5.3 完整示例代码

下面这份脚本把解析、过滤、分块、预算、安全模板、校验和汇总放在同一个文件里。dry-run 不访问网络。真实调用时，密钥只从环境变量读取，脚本不打印密钥，也不打印根地址。

~~~python
"""第 1 周第 7 天示例：Git Diff 解析、文件过滤分块与 Token 预算控制。

代码审查小工具 v1。没有 LLM_API_KEY，或命令行带了 --dry-run 时，走本地演示，不访问网络。
有密钥且没有 --dry-run 时，才调用 OpenAI 兼容接口。

运行：
  python3 本文件.py --dry-run
  python3 本文件.py --dry-run --scenario truncate --max-diff-tokens 80
  python3 本文件.py --dry-run --scenario partial-fail
  python3 本文件.py --diff-file 某份.diff --max-diff-tokens 400
"""

from __future__ import annotations

import argparse
import json
import os
import re
import string
import sys
from pathlib import Path
from typing import Any, Literal

try:
    from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
except ImportError:
    print(
        "当前解释器里没有 pydantic 包。请先激活虚拟环境，再执行：python -m pip install pydantic",
        file=sys.stderr,
    )
    raise SystemExit(1) from None


TEMPLATE_ID = "code_review_diff_v1"
TEMPLATE_VERSION = "1.0.0"

SYSTEM_PROMPT = "你只输出符合约定字段的 JSON。行号按新文件（diff 的 + 侧）计算。"

PROMPT_TEMPLATE = string.Template(
    """template_id=$template_id
version=$version
你是代码审查助手。只根据下面这一块 Unified Diff 给出 JSON，不要输出 Markdown 围栏。
行号必须按新文件（+ 侧）计算。上下文行以空格开头，删除行以 - 开头，新增行以 + 开头。
字段：summary（字符串）、has_issues（布尔）、issues（数组）。
issues 里每条包含 line（从 1 开始的整数）、severity（low/medium/high/critical）、reason、suggestion。
没有问题时 has_issues 为 false，issues 为空数组。
若材料标记 truncated=true，你只能根据仍看得见的片段作答，并在 summary 里写明材料被截断。

文件：$path
本块编号：$chunk_index / $chunk_total
truncated=$truncated

待审查 Diff：
$diff_text
"""
)

LOCKFILE_NAMES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "pipfile.lock",
    "cargo.lock",
    "composer.lock",
    "go.sum",
    "gemfile.lock",
}

SKIP_DIR_NAMES = {"dist", "build", "target", "node_modules", "out", ".git"}

BINARY_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".jar",
    ".war",
    ".class",
    ".so",
    ".dylib",
    ".exe",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".mp3",
    ".mp4",
    ".bin",
}

MINIFIED_SUFFIXES = (".min.js", ".min.css")

HUNK_HEADER_RE = re.compile(
    r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$"
)

DEFAULT_SAMPLE_DIFF = """diff --git a/src/main/java/demo/UserService.java b/src/main/java/demo/UserService.java
index 1111111..2222222 100644
--- a/src/main/java/demo/UserService.java
+++ b/src/main/java/demo/UserService.java
@@ -10,7 +10,8 @@ public class UserService {
     public User find(HttpServletRequest req) {
         String id = req.getParameter("id");
-        String sql = "select * from users where id = " + id;
-        return jdbc.query(sql);
+        String sql = "select * from users where id = ?";
+        return jdbc.query(sql, id);
     }
 }
diff --git a/src/main/java/demo/OrderController.java b/src/main/java/demo/OrderController.java
index 3333333..4444444 100644
--- a/src/main/java/demo/OrderController.java
+++ b/src/main/java/demo/OrderController.java
@@ -20,6 +20,7 @@ public class OrderController {
     public Order load(String orderId) {
-        log.info("load order");
+        log.info("load order {}", orderId);
         return orderService.find(orderId);
     }
 }
@@ -40,5 +41,6 @@ public class OrderController {
     public List<Order> search(String keyword) {
-        return repo.findAll();
+        String sql = "select * from orders where name = '" + keyword + "'";
+        return jdbc.query(sql);
     }
 }
diff --git a/package-lock.json b/package-lock.json
index 5555555..6666666 100644
--- a/package-lock.json
+++ b/package-lock.json
@@ -1,4 +1,5 @@
 {
   "name": "demo",
-  "lockfileVersion": 2
+  "lockfileVersion": 3,
+  "packages": {}
 }
diff --git a/web/app.min.js b/web/app.min.js
index 7777777..8888888 100644
--- a/web/app.min.js
+++ b/web/app.min.js
@@ -1,1 +1,1 @@
-function a(){return 1}
+function a(){return 2}
diff --git a/target/generated/Stub.java b/target/generated/Stub.java
new file mode 100644
index 0000000..9999999
--- /dev/null
+++ b/target/generated/Stub.java
@@ -0,0 +1,3 @@
+public class Stub {
+    int n = 1;
+}
diff --git a/assets/logo.png b/assets/logo.png
index aaaaaaa..bbbbbbb 100644
Binary files a/assets/logo.png and b/assets/logo.png differ
"""

TRUNCATE_SAMPLE_DIFF_HEADER = """diff --git a/src/main/java/demo/ReportBuilder.java b/src/main/java/demo/ReportBuilder.java
index 1212121..3434343 100644
--- a/src/main/java/demo/ReportBuilder.java
+++ b/src/main/java/demo/ReportBuilder.java
@@ -1,3 +1,83 @@
 public class ReportBuilder {
     public String build() {
"""

PARTIAL_FAIL_SAMPLE_DIFF = """diff --git a/src/main/java/demo/UserService.java b/src/main/java/demo/UserService.java
index 1111111..2222222 100644
--- a/src/main/java/demo/UserService.java
+++ b/src/main/java/demo/UserService.java
@@ -10,7 +10,8 @@ public class UserService {
     public User find(HttpServletRequest req) {
         String id = req.getParameter("id");
-        String sql = "select * from users where id = " + id;
-        return jdbc.query(sql);
+        String sql = "select * from users where id = ?";
+        return jdbc.query(sql, id);
     }
 }
diff --git a/src/main/java/demo/BrokenService.java b/src/main/java/demo/BrokenService.java
index 5656565..7878787 100644
--- a/src/main/java/demo/BrokenService.java
+++ b/src/main/java/demo/BrokenService.java
@@ -4,5 +4,6 @@ public class BrokenService {
     public String ping() {
-        return "ok";
+        return "pong";
     }
 }
diff --git a/src/main/java/demo/OrderController.java b/src/main/java/demo/OrderController.java
index 3333333..4444444 100644
--- a/src/main/java/demo/OrderController.java
+++ b/src/main/java/demo/OrderController.java
@@ -20,6 +20,7 @@ public class OrderController {
     public Order load(String orderId) {
-        log.info("load order");
+        log.info("load order {}", orderId);
         return orderService.find(orderId);
     }
 }
@@ -40,5 +41,6 @@ public class OrderController {
     public List<Order> search(String keyword) {
-        return repo.findAll();
+        String sql = "select * from orders where name = '" + keyword + "'";
+        return jdbc.query(sql);
     }
 }
diff --git a/pnpm-lock.yaml b/pnpm-lock.yaml
index 9999999..aaaaaaa 100644
--- a/pnpm-lock.yaml
+++ b/pnpm-lock.yaml
@@ -1,2 +1,3 @@
 lockfileVersion: 9
+importers: {}
 packages: {}
"""


def build_truncate_sample_diff() -> str:
    added_lines = [
        f'+        rows.add("line-{index:02d}-payload-abcdefghijklmnopqrstuvwxyz");'
        for index in range(1, 81)
    ]
    closing = [
        "+        return String.join(\",\", rows);",
        "     }",
        " }",
    ]
    return TRUNCATE_SAMPLE_DIFF_HEADER + "\n".join(added_lines + closing) + "\n"


class ReviewIssue(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    line: int = Field(ge=1)
    severity: Literal["low", "medium", "high", "critical"]
    reason: str = Field(min_length=1)
    suggestion: str = Field(min_length=1)


class ChunkReview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    summary: str = Field(min_length=1)
    has_issues: bool
    issues: list[ReviewIssue]

    @model_validator(mode="after")
    def check_consistency(self) -> ChunkReview:
        if self.has_issues and len(self.issues) == 0:
            raise ValueError("has_issues 为 true 时，issues 不能为空")
        if (not self.has_issues) and len(self.issues) > 0:
            raise ValueError("has_issues 为 false 时，issues 必须为空")
        return self


class SkippedFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    reason: str


class FileReviewResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    status: Literal["ok", "fallback", "skipped"]
    truncated: bool = False
    skip_reason: str | None = None
    error_type: str | None = None
    message: str | None = None
    summary: str | None = None
    has_issues: bool | None = None
    issues: list[ReviewIssue] = Field(default_factory=list)
    chunk_count: int = Field(default=0, ge=0)
    estimated_tokens: int = Field(default=0, ge=0)


class ReviewStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    files_in_diff: int = Field(ge=0)
    files_ok: int = Field(ge=0)
    files_fallback: int = Field(ge=0)
    files_skipped: int = Field(ge=0)
    files_truncated: int = Field(ge=0)
    issues_total: int = Field(ge=0)


class CodeReviewReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    review_completed: bool
    files: list[FileReviewResult]
    skipped_files: list[SkippedFile]
    stats: ReviewStats
    budget: dict[str, Any]


class BudgetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    context_window: int = Field(default=8192, ge=256)
    max_tokens: int = Field(default=512, ge=1)
    safety_margin: int = Field(default=256, ge=0)
    max_diff_tokens: int | None = Field(default=None, ge=1)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)


class Hunk:
    def __init__(
        self,
        header: str,
        old_start: int,
        old_count: int,
        new_start: int,
        new_count: int,
        lines: list[str],
    ) -> None:
        self.header = header
        self.old_start = old_start
        self.old_count = old_count
        self.new_start = new_start
        self.new_count = new_count
        self.lines = lines

    def text(self) -> str:
        return "\n".join([self.header, *self.lines])


class FileDiff:
    def __init__(self, git_line: str) -> None:
        self.git_line = git_line
        self.meta_lines: list[str] = [git_line]
        self.old_path = ""
        self.new_path = ""
        self.hunks: list[Hunk] = []
        self.is_binary = False
        self.is_deleted = False
        self.is_new = False

    def path(self) -> str:
        if self.new_path and self.new_path != "/dev/null":
            return strip_ab_prefix(self.new_path)
        if self.old_path and self.old_path != "/dev/null":
            return strip_ab_prefix(self.old_path)
        parsed = parse_git_paths(self.git_line)
        return parsed[1] or parsed[0] or "(unknown)"

    def text(self) -> str:
        parts = list(self.meta_lines)
        for hunk in self.hunks:
            parts.append(hunk.text())
        return "\n".join(parts)


class CallFailure(Exception):
    def __init__(self, *, error_type: str, message: str) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message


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


def estimate_tokens(text: str) -> int:
    """按字符做保守估算。这不是任何一个模型的分词器。"""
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


def count_tokens(text: str) -> tuple[int, str]:
    try:
        import tiktoken
    except ImportError:
        return estimate_tokens(text), "char_estimate"
    encoding = tiktoken.get_encoding("cl100k_base")
    return len(encoding.encode(text)), "tiktoken:cl100k_base"


def parse_unified_diff(diff_text: str) -> list[FileDiff]:
    files: list[FileDiff] = []
    current: FileDiff | None = None
    current_hunk: Hunk | None = None

    def close_hunk() -> None:
        nonlocal current_hunk
        if current is not None and current_hunk is not None:
            current.hunks.append(current_hunk)
            current_hunk = None

    for raw_line in diff_text.splitlines():
        if raw_line.startswith("diff --git "):
            close_hunk()
            current = FileDiff(raw_line)
            old_path, new_path = parse_git_paths(raw_line)
            current.old_path = old_path
            current.new_path = new_path
            files.append(current)
            continue
        if current is None:
            continue
        if raw_line.startswith("Binary files ") or raw_line.startswith("GIT binary patch"):
            current.is_binary = True
            current.meta_lines.append(raw_line)
            continue
        if raw_line.startswith("--- "):
            current.old_path = raw_line[4:]
            current.meta_lines.append(raw_line)
            if current.old_path == "/dev/null":
                current.is_new = True
            continue
        if raw_line.startswith("+++ "):
            current.new_path = raw_line[4:]
            current.meta_lines.append(raw_line)
            if current.new_path == "/dev/null":
                current.is_deleted = True
            continue
        hunk_match = HUNK_HEADER_RE.match(raw_line)
        if hunk_match:
            close_hunk()
            old_count = int(hunk_match.group(2) or "1")
            new_count = int(hunk_match.group(4) or "1")
            current_hunk = Hunk(
                header=raw_line,
                old_start=int(hunk_match.group(1)),
                old_count=old_count,
                new_start=int(hunk_match.group(3)),
                new_count=new_count,
                lines=[],
            )
            continue
        if current_hunk is not None:
            current_hunk.lines.append(raw_line)
            continue
        current.meta_lines.append(raw_line)

    close_hunk()
    return files


def suffix_of(path: str) -> str:
    name = Path(path).name.lower()
    for special in MINIFIED_SUFFIXES:
        if name.endswith(special):
            return special
    return Path(path).suffix.lower()


def classify_skip(file_diff: FileDiff) -> str | None:
    path = file_diff.path()
    lowered = path.lower()
    name = Path(path).name.lower()
    parts = [part.lower() for part in Path(path).parts]

    if file_diff.is_binary or suffix_of(path) in BINARY_SUFFIXES:
        return "binary_file"
    if name in LOCKFILE_NAMES:
        return "lockfile"
    if name.endswith(MINIFIED_SUFFIXES):
        return "minified_asset"
    if any(part in SKIP_DIR_NAMES for part in parts[:-1]):
        return "build_artifact_dir"
    if file_diff.is_deleted:
        return "deleted_file"
    if lowered.endswith(".map"):
        return "source_map"
    return None


def compute_diff_budget(config: BudgetConfig, system_tokens: int) -> dict[str, Any]:
    reserved = system_tokens + config.max_tokens + config.safety_margin
    computed = config.context_window - reserved
    if computed < 1:
        raise ValueError(
            "上下文窗口减去 System Prompt、输出预留和安全余量之后，没有剩余预算给 Diff。"
        )
    if config.max_diff_tokens is not None:
        available = min(config.max_diff_tokens, computed)
        source = "cli --max-diff-tokens，且不超过公式算出的上限"
    else:
        available = computed
        source = "context_window - system_prompt - max_tokens - safety_margin"
    return {
        "context_window": config.context_window,
        "system_prompt_tokens": system_tokens,
        "max_tokens": config.max_tokens,
        "safety_margin": config.safety_margin,
        "computed_diff_budget": computed,
        "available_diff_tokens": available,
        "source": source,
    }


TRUNCATION_MARKER = "[truncated: 本段 Diff 超过本次预算，后续行未送入模型]"


def truncate_text_to_budget(text: str, budget: int) -> tuple[str, bool]:
    tokens, _method = count_tokens(text)
    if tokens <= budget:
        return text, False
    marker_tokens, _ = count_tokens(TRUNCATION_MARKER)
    content_budget = max(budget - marker_tokens, 1)
    kept: list[str] = []
    for line in text.splitlines():
        candidate = "\n".join([*kept, line])
        candidate_tokens, _ = count_tokens(candidate)
        if candidate_tokens > content_budget:
            break
        kept.append(line)
    if not kept:
        # 单行已经超预算时，仍留下能读懂的截断标记，避免空材料被当成「看过了」。
        return TRUNCATION_MARKER, True
    kept.append(TRUNCATION_MARKER)
    truncated = "\n".join(kept)
    truncated_tokens, _ = count_tokens(truncated)
    if truncated_tokens > budget:
        return TRUNCATION_MARKER, True
    return truncated, True


def fit_chunk(text: str, budget: int, truncated: bool) -> dict[str, Any]:
    tokens, _ = count_tokens(text)
    if tokens <= budget:
        return {"text": text, "truncated": truncated, "estimated_tokens": tokens}
    fitted, _ = truncate_text_to_budget(text, budget)
    fitted_tokens, _ = count_tokens(fitted)
    return {"text": fitted, "truncated": True, "estimated_tokens": fitted_tokens}


def chunk_file(file_diff: FileDiff, budget: int) -> list[dict[str, Any]]:
    header = "\n".join(file_diff.meta_lines)
    header_tokens, _ = count_tokens(header)
    full_text = file_diff.text()
    full_tokens, _ = count_tokens(full_text)
    if full_tokens <= budget:
        return [fit_chunk(full_text, budget, False)]

    if header_tokens >= budget:
        return [fit_chunk(full_text, budget, True)]

    body_budget = budget - header_tokens
    chunks: list[dict[str, Any]] = []
    current_parts = [header]
    current_tokens = header_tokens

    def flush() -> None:
        nonlocal current_parts, current_tokens
        if len(current_parts) == 1:
            return
        text = "\n".join(current_parts)
        chunks.append(fit_chunk(text, budget, False))
        current_parts = [header]
        current_tokens = header_tokens

    hunks = file_diff.hunks or [
        Hunk(header="@@ -0,0 +0,0 @@", old_start=0, old_count=0, new_start=0, new_count=0, lines=[])
    ]
    for hunk in hunks:
        hunk_text = hunk.text()
        hunk_tokens, _ = count_tokens(hunk_text)
        if hunk_tokens > body_budget:
            flush()
            truncated_text, _ = truncate_text_to_budget(hunk_text, body_budget)
            chunks.append(fit_chunk(header + "\n" + truncated_text, budget, True))
            continue
        if current_tokens + hunk_tokens > budget and len(current_parts) > 1:
            flush()
        current_parts.append(hunk_text)
        current_tokens += hunk_tokens
    flush()
    if not chunks:
        chunks.append(fit_chunk(full_text, budget, True))
    return chunks


def render_prompt(
    *,
    path: str,
    diff_text: str,
    truncated: bool,
    chunk_index: int,
    chunk_total: int,
) -> str:
    return PROMPT_TEMPLATE.substitute(
        template_id=TEMPLATE_ID,
        version=TEMPLATE_VERSION,
        path=path,
        chunk_index=str(chunk_index),
        chunk_total=str(chunk_total),
        truncated="true" if truncated else "false",
        diff_text=diff_text.rstrip("\n"),
    )


def added_lines_with_numbers(diff_text: str) -> list[tuple[int, str]]:
    numbered: list[tuple[int, str]] = []
    new_line = 0
    in_hunk = False
    for raw_line in diff_text.splitlines():
        hunk_match = HUNK_HEADER_RE.match(raw_line)
        if hunk_match:
            in_hunk = True
            new_line = int(hunk_match.group(3))
            continue
        if not in_hunk:
            continue
        if raw_line.startswith("\\"):
            continue
        if raw_line.startswith("+"):
            numbered.append((new_line, raw_line[1:]))
            new_line += 1
        elif raw_line.startswith("-"):
            continue
        else:
            new_line += 1
    return numbered


def dry_run_review(path: str, diff_text: str, truncated: bool, scenario: str) -> str:
    if scenario == "partial-fail" and path.endswith("BrokenService.java"):
        return "这不是 JSON，用来演示单文件审查失败。"
    issues: list[dict[str, Any]] = []
    seen_lines: set[int] = set()
    for line_no, content in added_lines_with_numbers(diff_text):
        lowered = content.lower()
        if "select" in lowered and "+" in content and line_no not in seen_lines:
            seen_lines.add(line_no)
            issues.append(
                {
                    "line": line_no,
                    "severity": "high",
                    "reason": "外部参数被直接拼进 SQL 字符串。",
                    "suggestion": "改成占位符参数，不要拼接用户输入。",
                }
            )
    summary = f"{path} 的本地演示审查已完成。"
    if truncated:
        summary = f"{path} 的材料被截断，下面的结论只覆盖仍看得见的片段。"
    payload = {
        "summary": summary,
        "has_issues": len(issues) > 0,
        "issues": issues,
    }
    return json.dumps(payload, ensure_ascii=False)


def parse_and_validate(raw: str) -> ChunkReview:
    text = raw.strip()
    if text == "":
        raise CallFailure(error_type="schema_error", message="模型输出为空，无法当成审查成功。")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CallFailure(
            error_type="schema_error",
            message=f"模型输出不是合法 JSON：第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}",
        ) from None
    if not isinstance(payload, dict):
        raise CallFailure(error_type="schema_error", message="模型输出的 JSON 顶层必须是对象。")
    try:
        return ChunkReview.model_validate(payload)
    except ValidationError as exc:
        details = "；".join(
            f"{'.'.join(str(part) for part in err['loc']) or '(root)'}: {err['msg']}"
            for err in exc.errors()
        )
        raise CallFailure(
            error_type="schema_error",
            message=f"模型输出没有通过 Schema 校验：{details}",
        ) from None


def should_dry_run(force_dry_run: bool) -> bool:
    if force_dry_run:
        return True
    return os.environ.get("LLM_API_KEY", "").strip() == ""


def ensure_remote_ready() -> None:
    try:
        import openai  # noqa: F401
    except ImportError:
        print(
            "当前解释器里没有 openai 包。请先激活虚拟环境，再执行：python -m pip install openai",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()
    if base_url == "" or model == "":
        print("缺少环境变量 LLM_BASE_URL 或 LLM_MODEL。值不打印。", file=sys.stderr)
        raise SystemExit(1)


def call_remote(prompt: str, config: BudgetConfig) -> str:
    from openai import OpenAI

    api_key = os.environ["LLM_API_KEY"].strip()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()
    print("LLM_API_KEY 与 LLM_BASE_URL 已读取，内容不打印。", file=sys.stderr)
    print(f"模型：{model}", file=sys.stderr)

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=8.0)
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    except Exception as exc:
        raise CallFailure(
            error_type="remote_error",
            message=f"接口调用失败：{type(exc).__name__}。",
        ) from None

    if not response.choices:
        raise CallFailure(error_type="schema_error", message="接口没有返回 choices。")
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise CallFailure(
            error_type="schema_error",
            message="回复被 max_tokens 截断。半截 JSON 不能当成审查成功。",
        )
    return choice.message.content or ""


def review_chunk(
    *,
    dry_run: bool,
    scenario: str,
    path: str,
    chunk: dict[str, Any],
    chunk_index: int,
    chunk_total: int,
    config: BudgetConfig,
) -> ChunkReview:
    prompt = render_prompt(
        path=path,
        diff_text=chunk["text"],
        truncated=chunk["truncated"],
        chunk_index=chunk_index,
        chunk_total=chunk_total,
    )
    if dry_run:
        raw = dry_run_review(path, chunk["text"], chunk["truncated"], scenario)
    else:
        raw = call_remote(prompt, config)
    return parse_and_validate(raw)


def load_diff_text(diff_file: str | None, scenario: str) -> str:
    if diff_file is not None:
        path = Path(diff_file)
        if not path.is_file():
            print(f"找不到 diff 文件：{diff_file}", file=sys.stderr)
            raise SystemExit(1)
        text = path.read_text(encoding="utf-8")
        if text.strip() == "":
            print("diff 文件是空的，没有可审查的内容。", file=sys.stderr)
            raise SystemExit(1)
        return text
    if scenario == "truncate":
        return build_truncate_sample_diff()
    if scenario == "partial-fail":
        return PARTIAL_FAIL_SAMPLE_DIFF
    return DEFAULT_SAMPLE_DIFF


def build_report(
    *,
    dry_run: bool,
    scenario: str,
    diff_text: str,
    config: BudgetConfig,
) -> CodeReviewReport:
    files = parse_unified_diff(diff_text)
    if not files:
        print("没有解析到任何 diff --git 文件块。请确认输入是 Unified Diff。", file=sys.stderr)
        raise SystemExit(1)

    system_tokens, token_method = count_tokens(SYSTEM_PROMPT)
    budget_info = compute_diff_budget(config, system_tokens)
    budget_info["token_method"] = token_method
    available = int(budget_info["available_diff_tokens"])

    file_results: list[FileReviewResult] = []
    skipped_files: list[SkippedFile] = []

    print(f"template_id={TEMPLATE_ID} version={TEMPLATE_VERSION}")
    print(
        "预算："
        f"context_window={config.context_window} "
        f"system_prompt={system_tokens} "
        f"max_tokens={config.max_tokens} "
        f"safety_margin={config.safety_margin} "
        f"available_diff_tokens={available} "
        f"token_method={token_method}"
    )
    print(f"解析到 {len(files)} 个文件块。")
    print()

    for file_diff in files:
        path = file_diff.path()
        skip_reason = classify_skip(file_diff)
        if skip_reason is not None:
            skipped_files.append(SkippedFile(path=path, reason=skip_reason))
            file_results.append(
                FileReviewResult(
                    path=path,
                    status="skipped",
                    truncated=False,
                    skip_reason=skip_reason,
                    message=f"已跳过，原因：{skip_reason}。这次跳过写进报告，没有静默丢弃。",
                    chunk_count=0,
                    estimated_tokens=count_tokens(file_diff.text())[0],
                )
            )
            print(f"[skipped] {path} reason={skip_reason}")
            continue

        chunks = chunk_file(file_diff, available)
        truncated = any(chunk["truncated"] for chunk in chunks)
        print(
            f"[review] {path} chunks={len(chunks)} truncated={truncated} "
            f"tokens≈{count_tokens(file_diff.text())[0]}"
        )
        issues: list[ReviewIssue] = []
        summaries: list[str] = []
        try:
            for index, chunk in enumerate(chunks, start=1):
                print(
                    f"  chunk {index}/{len(chunks)} truncated={chunk['truncated']} "
                    f"tokens≈{chunk['estimated_tokens']}"
                )
                reviewed = review_chunk(
                    dry_run=dry_run,
                    scenario=scenario,
                    path=path,
                    chunk=chunk,
                    chunk_index=index,
                    chunk_total=len(chunks),
                    config=config,
                )
                summaries.append(reviewed.summary)
                issues.extend(reviewed.issues)
        except CallFailure as exc:
            file_results.append(
                FileReviewResult(
                    path=path,
                    status="fallback",
                    truncated=truncated,
                    error_type=exc.error_type,
                    message="该文件审查未完成，不能当成无问题通过。" + exc.message,
                    summary=None,
                    has_issues=None,
                    issues=[],
                    chunk_count=len(chunks),
                    estimated_tokens=count_tokens(file_diff.text())[0],
                )
            )
            print(f"  fallback error_type={exc.error_type}：{exc.message}")
            continue

        file_results.append(
            FileReviewResult(
                path=path,
                status="ok",
                truncated=truncated,
                message=(
                    "材料被截断，结论只覆盖可见片段，不能当成整文件无问题。"
                    if truncated
                    else None
                ),
                summary=" ".join(summaries),
                has_issues=len(issues) > 0,
                issues=issues,
                chunk_count=len(chunks),
                estimated_tokens=count_tokens(file_diff.text())[0],
            )
        )

    stats = ReviewStats(
        files_in_diff=len(files),
        files_ok=sum(1 for item in file_results if item.status == "ok"),
        files_fallback=sum(1 for item in file_results if item.status == "fallback"),
        files_skipped=sum(1 for item in file_results if item.status == "skipped"),
        files_truncated=sum(1 for item in file_results if item.truncated),
        issues_total=sum(len(item.issues) for item in file_results),
    )
    review_completed = stats.files_fallback == 0 and stats.files_truncated == 0
    summary_parts = [
        f"共解析 {stats.files_in_diff} 个文件。",
        f"完成 {stats.files_ok} 个，跳过 {stats.files_skipped} 个，局部失败 {stats.files_fallback} 个。",
    ]
    if stats.files_truncated:
        summary_parts.append(
            f"有 {stats.files_truncated} 个文件的材料被截断，结论只覆盖可见片段，不能当成整份无问题。"
        )
    if stats.files_fallback:
        summary_parts.append("存在局部失败。整份报告不能当成全部审查通过。")
    return CodeReviewReport(
        summary="".join(summary_parts),
        review_completed=review_completed,
        files=file_results,
        skipped_files=skipped_files,
        stats=stats,
        budget=budget_info,
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="代码审查小工具 v1：解析 Unified Diff，过滤、分块，并按 Token 预算审查"
    )
    parser.add_argument("--diff-file", default=None, help="本地 Unified Diff 文件。不传则使用内置示例")
    parser.add_argument("--max-diff-tokens", type=int, default=None, help="单次 Diff 可用 Token 预算")
    parser.add_argument("--context-window", type=int, default=8192)
    parser.add_argument("--max-tokens", type=int, default=512, help="输出预留，对应请求里的 max_tokens")
    parser.add_argument("--safety-margin", type=int, default=256)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--dry-run", action="store_true", help="只跑本地演示，不调用接口")
    parser.add_argument(
        "--scenario",
        choices=("default", "truncate", "partial-fail"),
        default="default",
        help="dry-run 内置示例：默认过滤、超长 hunk 截断、或单文件局部失败",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        config = BudgetConfig(
            context_window=args.context_window,
            max_tokens=args.max_tokens,
            safety_margin=args.safety_margin,
            max_diff_tokens=args.max_diff_tokens,
            temperature=args.temperature,
        )
    except ValidationError as exc:
        print(f"预算或采样参数不合法：{exc.errors()[0]['msg']}", file=sys.stderr)
        raise SystemExit(1) from None

    dry_run = should_dry_run(args.dry_run)
    diff_text = load_diff_text(args.diff_file, args.scenario)
    if dry_run:
        print("当前为本地 dry-run，未调用真实模型接口")
        if os.environ.get("LLM_API_KEY", "").strip() == "":
            print("未读取到 LLM_API_KEY。")
        elif args.dry_run:
            print("已指定 --dry-run。")
        print(f"场景：{args.scenario}。")
    else:
        if args.scenario != "default":
            print("真实调用时仍可使用 --scenario 选择内置示例；审查请求会发到模型接口。")
        ensure_remote_ready()

    if args.scenario == "truncate" and config.max_diff_tokens is None and args.diff_file is None:
        config.max_diff_tokens = 80
        print("truncate 场景未指定 --max-diff-tokens，演示预算临时设为 80。")
    try:
        report = build_report(
            dry_run=dry_run,
            scenario=args.scenario,
            diff_text=diff_text,
            config=config,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None

    print()
    print("汇总报告：")
    print(report.model_dump_json(indent=2, ensure_ascii=False))
    if dry_run:
        print("本地 dry-run 结束。上面的审查结果是脚本内置的演示文本，没有调用真实接口。")
    if report.stats.files_fallback:
        raise SystemExit(0 if dry_run else 1)
    raise SystemExit(0)


if __name__ == "__main__":
    main()
~~~

读默认 `--dry-run` 时，按这个顺序核对：

1. 第一行是「当前为本地 dry-run，未调用真实模型接口」。
2. 终端打印预算公式里的各项，以及 `available_diff_tokens`。
3. `UserService.java` 和 `OrderController.java` 进入审查。`OrderController.java` 的问题行号按 `+` 侧计算，落在 42。
4. `package-lock.json`、`web/app.min.js`、`target/generated/Stub.java`、`assets/logo.png` 被跳过，并且出现在 `skipped_files` 里。
5. 汇总 JSON 里能看到文件级 `status`、`truncated` 和 `stats`。

读 `--dry-run --max-diff-tokens 280` 时，确认 `OrderController.java` 被拆成 2 块，因为这个文件有两个 Hunk，整文件超过 280。

读 `--scenario truncate` 时，确认 `ReportBuilder.java` 的 `truncated` 为 `true`，`review_completed` 为 `false`，并且 `message` 写明结论只覆盖可见片段。

读 `--scenario partial-fail` 时，确认 `BrokenService.java` 的 `status` 为 `fallback`，`has_issues` 为 `null`，同时 `UserService.java` 和 `OrderController.java` 仍是 `ok`。整份报告的 `review_completed` 为 `false`。

`--diff-file` 指向的文件不存在，或文件内容为空时，脚本给出能读懂的说明，退出码 1。`--max-diff-tokens 0` 这种不合法预算，同样退出码 1。输入里解析不到任何 `diff --git` 文件块时，也会停下，并提示确认输入是 Unified Diff。

有密钥时的运行顺序和前几天相同：激活 `agent-study/.venv`，安装 `pydantic` 和 `openai`，用环境变量载入 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`，再运行脚本。编写本页时没有配置可用的模型服务，因此没有真实模型回复可记录。

`openai` 调用里写的是 `max_tokens`。若你的服务商拒绝这个旧字段，把参数名改成 `max_completion_tokens`。审查请求默认 `temperature=0.2`。

## 6. 边界与踩坑

下面每条都是把「一份多文件 diff」送进审查工具时会直接碰到的点。没有把它们写成某一次线上事故。

1. **行号按旧文件数，或者把 Hunk 头里的 `-40,5` 当成问题行号。** 报告要钉在修改后的文件上。从 `+新行` 起步，只给上下文行和新增行推进新文件行号。删除行不占用新文件行号。
2. **Hunk 前面的文件如果已经增减过行，仍拿旧行号去评论。** 同一个位置在 `-` 侧和 `+` 侧可以差出好几行。评论、跳转和后续修复都按 `+` 侧。
3. **只看 Diff，缺少跨文件上下文。** 当前 Hunk 能告诉你第 42 行把 `keyword` 拼进了 SQL。它通常不告诉你调用方有没有校验，也不告诉你父类或工具方法有没有统一转义。第 2 周会继续把审查小工具补完整。第 3–4 周的 RAG 会按路径和符号去检索相关片段。第 5–6 周的 Tool Use 会让程序按需读取定义和引用。今天先承认：单次 Diff 审查看到的是变更窗口，窗口外面的事实要靠后续检索和工具补上。
4. **过滤后不写 `skipped_files`。** 锁文件、压缩文件、构建产物和二进制文件可以不送进模型。报告里必须留下路径和原因。静默丢弃会让人把「没审」看成「没改」或「没问题」。
5. **单文件超预算时直接截断整文件，不先按 Hunk 切。** 先按文件，再按 Hunk。只有单个 Hunk 仍然超预算，才截断这一 Hunk。
6. **截断后仍返回「无问题」，并且不写 `truncated=True`。** 截断表示这次没有看完。文件结果、汇总统计和 `review_completed` 都要能看出材料不完整。
7. **预算按整个上下文窗口都分给 Diff。** System Prompt 每次都在。`max_tokens` 要留给输出。安全余量用来盖住估算误差和模板外壳。三笔都扣完，剩下的才是单次 Diff 可用预算。
8. **用「1 个 Token 约等于 4 个英文字符」去估中文注释或中英混合 Diff。** 中文、英文、代码的切分比例不同。粗估要保守。能用与当前模型匹配的分词器时，再用分词器核对。账单以服务端 `usage` 为准。
9. **一个文件审查失败，整份脚本退出，或者把失败文件写成 `has_issues=false`。** 局部失败只把该文件标成 `fallback`。其他文件继续审。失败文件的 `has_issues` 保持为空，避免假阳性。
10. **用 `str.format()` 或 f-string 把 Diff 拼进 Prompt。** Diff 和 Java 代码里到处是花括号。Day 6 已经演示过 `KeyError` 和 `ValueError`。今天继续用 `string.Template`，占位符是 `$diff_text` 这种形式。
11. **把 dry-run 的演示结论当成模型已经审过真实 PR。** dry-run 用来确认管道：过滤、分块、截断标记、局部失败和汇总。它没有调用真实模型接口。
12. **在日志里打印密钥，或把密钥写进示例。** 示例和作业都只从环境变量读取 `LLM_API_KEY`。没有密钥时走 dry-run。

## 7. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 阅读第 3 节的 Unified Diff 例子，自己按 `+` 侧把 `OrderController.java` 那段的新文件行号数一遍。确认 SQL 拼接那一行是 42。
2. 在虚拟环境中安装 Pydantic v2。运行示例的默认 `--dry-run`，确认 lockfile 等文件被过滤，并且出现在 `skipped_files` 里。
3. 运行 `--dry-run --max-diff-tokens 280`，确认超预算的文件会按 Hunk 切成多块。
4. 运行 `--dry-run --scenario truncate --max-diff-tokens 80`，确认超长 Hunk 触发截断，并且 `truncated=True`。
5. 运行 `--dry-run --scenario partial-fail`，确认单文件失败变成该文件的 fallback，其他文件结果仍在。
6. 有一份本地 diff 时，再用 `--diff-file` 跑一次。没有现成文件时，可以把内置示例保存成文本再传入。这一步不做也交得了作业。
7. 有密钥时再真正调用一次。确认终端没有打印密钥和根地址。这一步不做也交得了作业。
8. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
9. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
10. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个命令行「代码审查小工具 v1」：
   - 能解析 Unified Diff，识别文件块、Hunk 头，以及 `+` / `-` / 上下文行。
   - 支持 `--diff-file` 指定本地 diff 文件；不传时使用内置多文件示例 diff。
   - 支持 `--max-diff-tokens` 自定义单次 Diff 预算。
   - 过滤二进制文件、常见 lockfile、`*.min.js` 这类压缩文件，以及 `dist/`、`build/`、`target/` 这类构建产物目录。跳过的文件写入 `skipped_files` 并带上原因。
   - 按文件拆分；单文件超预算时按 Hunk 切分；单个 Hunk 仍超预算时显式截断，并标记 `truncated=True`。
   - 用 `string.Template` 或同等安全的显式占位符组装 Prompt，不使用 `str.format()` 直接拼接 Diff。
   - 用 Pydantic 校验每一块的审查 JSON，并汇总输出 `CodeReviewReport`。报告里要有文件级状态 `ok` / `fallback` / `skipped`、`truncated` 标记和汇总统计。
   - 没有 `LLM_API_KEY` 时，自动走本地 `--dry-run`，并打印「当前为本地 dry-run，未调用真实模型接口」。dry-run 至少覆盖：多文件过滤 lockfile 并正常汇总；超长 Hunk 触发预算截断；单文件审查失败触发局部 fallback。
   - 有 `LLM_API_KEY` 时，调用 OpenAI 兼容接口。使用的环境变量是 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。
2. **工程规范。** API Key 只来自环境变量。`solution.py` 和 `notes.md` 里不出现密钥，运行时也不打印密钥或 `base_url`。`.venv/` 和 `.env` 不被提交。本课程的忽略规则在 [`agent-study/.gitignore`](../../.gitignore)。虚拟环境和 `.env` 放在 `agent-study/` 下面。带类型标注。解析模型输出时使用 JSON 解析和 Pydantic 校验。不要用 `eval`。
3. **边界处理。** diff 文件不存在、文件为空、解析不到任何文件块时，给出能读懂的说明。`--max-diff-tokens` 小于 1 时，给出能读懂的说明。没有 `LLM_API_KEY` 时不要因为环境里存在别的密钥变量就发起真实请求。审查报告的行号按新文件（`+` 侧）计算。截断必须显式上报。单文件失败不能拖垮其他文件，也不能把失败写成「无问题通过」。调用失败时给出能读懂的说明，不打印密钥。命令行可以另外提供 `--dry-run`，有密钥时也能强制只跑本地演示。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

没有密钥也可以交。dry-run 要把上面三条路径都跑通。真实密钥仍然不要出现在文件里。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. Unified Diff 的 Hunk 头 `@@ -旧行,行数 +新行,行数 @@` 怎么读？为什么审查报告的行号必须按新文件（`+` 侧）计算？只看 Diff 时，上下文边界在哪里？
2. 为什么过滤掉的文件和被截断的材料必须显式写进报告，而不能静默丢弃或悄悄截断后返回「无问题」？
3. 单次 Diff 可用预算为什么要写成「模型总上下文窗口 − System Prompt − 输出预留（`max_tokens`）− 安全余量」？少扣其中任何一项，会在哪一步出问题？

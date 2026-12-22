# 第 1 周第 6 天：Temperature 采样参数、Prompt 模板化与请求重试兜底机制

- 日期：2026-12-22
- 读者：写过 Java（JDK、Maven、Spring），正在转到 Python Agent 开发
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)
- 上一天：[第 1 周第 5 天](../day-05/README.md)

Day 1 已经能发出一次请求。Day 2 讲过 Token、截断和幻觉。Day 3 把 Prompt 写成可检查的任务说明。Day 4 用 Pydantic 验收 JSON。Day 5 让程序执行只读工具，把 Observation 送回循环。这五天解决的是「请求怎么写、结果怎么验、结论怎么查」。今天补上三个工程问题：同一段代码审查，模型这次和下次说法差很远；Prompt 和业务代码糊在一起，Java 里的花括号把渲染直接弄崩；接口一限流或超时，脚本就退出，或者更糟，静默写成「没有问题」。第 2 周要把这些零件组装成「代码审查小工具」。今天先把采样参数、模板版本和失败兜底练熟。

## 今天结束时你手里有什么

1. 你能用大白话说明：模型每次是在按概率挑下一个 Token。`temperature`、`top_p`、`max_tokens`、`seed` 分别卡住哪一段。
2. 你能说明代码审查和结构化输出为什么要用低温度（例如 0.0 到 0.2），以及为什么不要同时乱调 `temperature` 和 `top_p`。
3. 你能说明：即便 `temperature=0`，也不能把模型当成 100% 字节级一致的纯函数，所以 Day 4 的 Pydantic 校验仍然要留着。
4. 你能演示：待审查的 Java / JSON 里到处是 `{}` 时，`str.format()` 会报 `KeyError` 或 `ValueError`；`string.Template` 能把代码原样填进去，并带上 `template_id` 与 `version`。
5. 你能对照 RestTemplate / WebClient 的超时重试和 Resilience4j，区分可重试错误与不可重试错误，并讲清超时、最大重试次数、指数退避、抖动和明确失败兜底。
6. 你读过并能运行示例 A、示例 B。没有 API Key 时，它们走本地 dry-run，不访问网络。
7. `homework/solution.py` 和 `homework/notes.md` 按文末标准完成。

## 1. 今日目标与在 12 周路线里的位置

**是什么。** 今天是第 1 阶段（第 1–2 周：LLM 与 Prompt 基础，交付结构化「代码审查」小工具）的第 6 天。总览在 [学习线入口](../../README.md)。这一周的交付物仍是那个结构化的代码审查小工具：输入代码或 diff，输出符合 Schema 的审查意见。

**为什么今天先讲这三件事。** 前五天已经能把一次审查走通。真正接到日常使用时，还会连续碰到三件事：

1. **输出不稳定。** 同样的代码、同样的 Prompt，两次回复的措辞、字段顺序甚至结论轻重都可能不一样。后面的解析和对比会被拖累。
2. **Prompt 硬编码难维护。** 提示词写在 f-string 或 `str.format()` 里，和业务代码缠在一起。待审查文本一旦带上 Java 方法体或 JSON 示例，渲染就会失败。改了一版提示词，日志里也看不出当时用的是哪一版。
3. **API 一抖动就崩溃。** 429 限流、502、网络超时，都是调用外部服务时的日常情况。脚本如果直接退出，审查任务就断了。更危险的是：失败后返回一份「`has_issues=false`」的假结果，调用方以为审查通过了。

**后面几天怎么用到今天。** 第 2 周组装代码审查小工具时，会把今天的低温度、带版本号的模板、分类重试和明确兜底接进完整流程。第 11–12 周做评测对比时，要能回答：这次分数变化，是因为换了模型，还是因为换了 `code_review_v1` 到 `code_review_v2`。没有模板编号和版本，这笔账算不清。

**边界。** 今天不讲 RAG，也不把 Day 5 的 ReAct 循环再扩一圈。今天只把「一次审查调用」做成可重复、可追踪、失败时说得清楚的工程动作。示例里的 429、401、超时和成功 JSON，都是脚本内置的本地模拟，用来把分支跑清楚，不是某一次线上调用的记录。

## 2. 采样参数是怎么影响稳定性的：Temperature、Top-p、max_tokens 与 seed

### 2.1 模型是怎么挑下一个词的

**是什么。** 大模型生成回复时，并不是一次写出整段话。它每次只决定下一个 Token。Token 是模型切分文本的小碎片，Day 2 已经讲过。面对「下一个碎片可能是什么」，模型会给词表里的每个候选打一个分数，再把分数变成概率。概率最高的那个，不一定每次都被选中。程序还可以让它按概率抽签。

可以用抽签盒来想。盒子里每张纸条写着一个候选 Token。出现次数按概率来：概率高的纸条多，概率低的纸条少。模型伸手抽一张，写下这个 Token，再根据已经写下的内容，重新装满下一盒，继续抽。整段回复就是这样一张一张抽出来的。

**为什么这件事和稳定性有关。** 如果每次都抽概率最高的那张，回复会比较稳，同一问法更容易得到同一种说法。如果盒子里连概率很低的纸条也留着，措辞会散开，字段名、严重级别甚至结论都可能漂。代码审查要的是稳定字段：行号、严重级别、原因、建议。抽签规则必须收紧。

**一个具体例子。** 模型刚写到审查 JSON 的 `severity` 字段，下一个 Token 的候选可能是 `high`、`medium`、`严重`。代码审查希望它稳定选出你约定的 `high`。抽签规则越松，它越可能写出枚举之外的词。Day 4 的 Pydantic 会把这种输出判失败。今天要做的是：先把抽签规则调到适合审查任务，减少这种失败。

**边界。** 抽签规则只影响「更常选哪一个候选」。它不会替你去读源码，也不会打开事实校验。Day 2 讲过：温度再低，模型仍可能一本正经地编。稳定性提高的是形状和措辞，不是正确性。

### 2.2 `temperature`：抽签时的胆子

**是什么。** `temperature` 是采样温度，管的是「下一个 Token 有多愿意选不那么靠前的候选」。Day 1 和 Day 2 已经见过这个参数。OpenAI 兼容接口里，常见取值范围是 0 到 2。数字越大，低概率候选越容易被抽中，回复越散。数字越小，越集中在高概率候选上，回复越稳。

继续用抽签盒：温度接近 0 时，程序几乎总是拿走当前概率最高的那一张。温度到 0.7 或 1.0 时，没那么靠前的纸条也经常被抽到。温度不表示模型更聪明或更笨。它只改变抽签的胆子。

**为什么代码审查和结构化输出要用低温度。** 这些任务要的是可解析、可对比的字段。温度放在 0.0 到 0.2，解析器看到的形状比较整齐，同一段代码多次审查时，也更容易对照。需要多种措辞的草稿、头脑风暴，才把温度调高。今天的示例默认 `temperature=0.2`，和前几天保持一致。

**怎么做。** 请求体里带上这个数字即可。作业和示例都显式传入，不依赖服务端各自不同的默认值。不同服务商的默认温度可能是 1.0，也可能是别的数。审查任务如果漏传，输出会比你预期的更散。

**边界。** 一部分推理模型不接受这个参数，请求会直接报参数错误。遇到这种报错，先去掉 `temperature`，再对照该模型的文档。温度再低也不等于逐字可复现。下一小节会把这条边界单独讲清。

### 2.3 `top_p`：只在累计概率的那一截里选

**是什么。** `top_p` 是核采样（nucleus sampling）。它不按「胆子大小」去缩放所有候选，而是先把候选按概率从高到低排队，只留下累计概率达到 `top_p` 的那一截，再在这一截里抽。`top_p=0.1` 的意思是：只考虑构成最高 10% 概率质量的那些 Token。后面那些概率很低的候选，直接不进盒子。

**为什么不要同时乱调 `temperature` 和 `top_p`。** 这两个参数都在改「候选集合有多宽」。一个把低概率候选的机会放大或缩小，一个直接砍掉尾巴。两个一起动，输出变了，你不知道是谁造成的。OpenAI 兼容接口的常见建议是：要调其中一个，就先别动另一个。今天的示例默认只传 `temperature`，不传 `top_p`。配置对象里 `top_p` 默认为空，表示这次请求不带这个字段。

**怎么做。** 代码审查先固定 `temperature=0.2`，`top_p` 保持不传。如果某次实验明确要改核采样，就先把温度固定住，只改 `top_p`，并在日志里记下这两个值。一次只改一个因素，第 11–12 周的评测也是这个规矩。

**边界。** 把 `top_p` 设得很小，候选会收得很窄，效果看起来会更稳。它仍然是在采样。它不会替你校验 JSON，也不会把幻觉关掉。

### 2.4 `max_tokens`：生成长度的硬刹车

**是什么。** `max_tokens` 是这次回复最多生成多少 Token 的上限。到数之后，服务停止生成。这是服务端的计数器。提示词里写「请写短一点」，模型可以照做，也可以忽略。`max_tokens` 数到了就停，哪怕停在半个括号上。这时 `finish_reason` 是 `length`。Day 2 已经讲过这条硬刹车。

**为什么审查任务必须设它。** 不设上限时，一次跑偏的长回复会把配额用完。设得太小，一份正常的审查 JSON 也会被截成半截。半截对象缺右括号，`json.loads` 会失败；更糟的是碰巧能解析，字段却不全。今天的调用器把截断当成失败：可重试，但不能当成审查成功。

**怎么做。** 示例默认 `max_tokens=512`。一两段审查意见通常够用。清单很长时，加大上限，或者把任务拆成多次，不要只在提示词里求模型写短。有的新接口把这个字段改名为 `max_completion_tokens`。若你的服务商拒绝旧字段，按该服务商的文档改参数名。

**边界。** 这个上限管的是生成出来的回复，不管输入有多长。输入过长撞上的是上下文窗口，报错也不同。

### 2.5 `seed`：尽量让同一抽签可重复，但不打包票

**是什么。** `seed` 是随机种子。你可以把它想成：给这次抽签指定一个起始号码。同一模型、同一提示、同一组采样参数，再加上同一个种子，服务会尽量走出同一条抽签路径。它适合做对照实验：你想比较两版 Prompt，就希望别的随机因素先按住。

**为什么它不能代替校验。** 种子只是「尽量」。服务端实现、模型版本、同一模型名背后的权重更新，都可能让结果对不上。有的兼容接口根本不支持 `seed`，传了会报参数错误。今天的配置默认不传 `seed`。需要对照时再打开，并在日志里记下这个数字。

**边界。** 种子相同，不代表审查结论正确。它只帮助你减少「同一输入却走出不同抽签」这种干扰。结论对不对，仍要靠 Schema、抽查和测试。

### 2.6 边界：`temperature=0` 也不能把模型当成纯函数

**是什么。** 纯函数的意思是：同样的输入，永远得到同样的输出，中间没有隐藏状态。Java 里一个不读外部状态的 `static` 方法，接近这个意思。很多人会以为：把 `temperature` 设成 0，模型就变成了这种纯函数。

**为什么做不到 100% 字节级一致。** 即便温度是 0，下面这些情况仍可能让两次回复不完全一样：

1. **浮点计算。** 概率是浮点数。不同机器、不同批次、不同并行切分，加减顺序可能不同。两个候选的分数咬得很近时，最高分可能换人。
2. **模型版本或服务端变动。** 同一个模型名，服务商可能在背后更新权重、解码实现或默认参数。你的请求看起来没变，盒子里的纸条已经换了。
3. **服务端自己的采样实现。** 有的服务在温度为 0 时仍保留少量随机，或者对并列最高分做随机打破。文档通常会写「尽量确定」，同时声明确定性没有保证。
4. **你自己漏传了别的参数。** 漏传 `temperature` 时，服务端默认值可能不是 0。日志里如果没记下实际发出去的参数，事后会对不上。

**所以工程上怎么做。** 代码审查继续用低温度，让输出尽量稳。同时仍然走 Day 4 的路：清洗、JSON 解析、Pydantic 校验。形状对不上，这次就不能进入下一步。需要对照实验时，再固定 `seed`、模板版本和模型名。不要在业务代码里写「温度是 0，所以两次结果必然逐字节相同」。

**一个具体例子。** 同一段 SQL 拼接代码，温度 0 时，两次都可能给出 `severity=high`。也可能一次写成 `high`，一次写成 `High`。后者会被封闭枚举拒绝。程序要处理的是第二次这种不合格输出，而不是假设它不会出现。

## 3. Prompt 模板化与版本管理：别把提示词和业务代码糊在一起

### 3.1 硬编码 f-string 和 `str.format()` 会在哪里踩坑

**是什么。** Prompt 模板化，指把「固定不变的任务说明」和「每次不同的待审查代码」分开。固定部分放进模板，变化部分用占位符填进去。版本管理，指给这份模板一个稳定的编号和版本号，例如 `template_id=code_review_v1`、`version=1.0.0`。

对照 Java：这很像模板引擎。你不会把整页 HTML 和订单数据用字符串加号糊成一团，再手工替换。你会留 `${orderId}` 这种占位符，渲染时再填值。Prompt 也是一份模板。待审查代码是填进去的数据。

**为什么 `str.format()` 会在代码审查场景出事。** Python 的 `str.format()` 看见花括号 `{}`，就认为这里是占位符。待审查的 Java 代码里，方法体、`if`、内部类，到处是 `{` 和 `}`。你如果在 Prompt 里放一段 JSON 形状示例，例如 `{"summary": "..."}`，这些花括号也会被当成占位符。渲染时常见两种失败：

- `KeyError`：花括号里的文字被当成了字段名，例如 `'"summary"'`，或者 Java 方法体里 `{` 后面那一段被当成了名字。
- `ValueError`：只留下一个没配对的 `{`，解析器直接说花括号不完整。

f-string 也认花括号。你在 f-string 的字面量里写下 JSON 示例，解释器会在运行前或运行时按同样的规则去找占位符。审查任务的材料本身就长满了花括号，所以这两条路都不适合直接拿来渲染「含代码的 Prompt」。

**一个具体例子。** 下面这种模板看起来很自然：

```text
请审查下面的代码，并只输出 JSON：
{code}

输出形状示例：
{"summary": "一句话", "has_issues": true, "issues": []}
```

你调用 `.format(code=java_code)` 时，`{code}` 能填上。后面 JSON 里的 `{"summary"...}` 也会被拿去当占位符。本页示例 A 实际跑出来的错误是 `KeyError: '"summary"'`。如果有人先把 Java 代码拼进模板字符串，再调用 `.format()`，方法体的 `{` 同样会炸。示例 A 里这一步实际得到的是 `KeyError: '\n    String id = req'`。

还有一种更隐蔽的写法：`"请审查：{}".format(code)`。如果 `code` 是作为**参数值**传进去的，花括号在值里，`format` 通常不会再解析值里面的括号。真正危险的是：花括号出现在**模板字符串本身**。代码审查里，模板经常既要展示 JSON 形状，又要在调试时把代码直接贴进模板，这两件事都会把花括号带进模板。

**边界。** 如果模板里完全没有花括号，待审查代码只通过 `.format(code=code)` 的参数传入，`str.format()` 可以工作。代码审查的 Prompt 很少这么干净。JSON 示例、Few-shot 样例、Java 片段，都会把花括号带进来。所以今天改用不会把 `{}` 当成占位符的渲染方式。

### 3.2 用 `string.Template` 或显式占位符安全渲染

**是什么。** `string.Template` 是 Python 标准库里的模板。它认的占位符是 `$code` 或 `${code}`，不认 `{}`。Java 方法体和 JSON 示例里的花括号会原样留下。这正是审查场景需要的。

**为什么选它。** 它在标准库里，不用另装模板引擎。规则也少：`$名字` 替换成值，`$$` 表示一个真正的美元符号。待审查代码里如果出现 `$`，例如某些模板语言或 Shell 片段，要先确认会不会被当成占位符。今天的默认 Java 示例没有 `$`。若你的代码材料里经常出现 `$`，改用更不容易撞车的显式占位符，例如 `<<CODE>>`，渲染时只做 `replace`，并且保证这个记号不会出现在代码里。

**怎么做。**

1. 把固定说明写成 `string.Template`。占位符至少包括待审查代码。
2. 用 `substitute(...)` 填值。缺变量时它会立刻 `KeyError`。不要用 `safe_substitute` 把没填上的 `$code` 原样发给模型。
3. 渲染完成后再把字符串放进 `messages`。业务函数只负责准备 `code`，不负责现场拼接一大段提示词。
4. 模板单独存放，或至少集中定义在文件顶部。改提示词时，改模板，不改审查流程。

**一个具体例子。** 示例 A 用同一段 Java 代码走两条路。`str.format()` 两条失败路径都会打印出来。`string.Template` 渲染后，终端会确认：Java 的花括号还在，JSON 示例的花括号还在。

**边界。** `string.Template` 只解决「渲染时别把代码里的符号吃掉」。它不检查 Prompt 写得好不好，也不阻止模型忽略你的字段约定。渲染成功之后，Day 4 的校验仍然要做。

### 3.3 给模板加上 `template_id` 与 `version`

**是什么。** `template_id` 是这份模板的名字，例如 `code_review_v1`。`version` 是这一名字下的版本，例如 `1.0.0`。每次渲染和每次请求日志都带上这两个字段。

**为什么要带。** 提示词改一个句子，审查结果就可能变。第 11–12 周做评测时，你要比较的是：同一测试集上，旧模板和新模板的完成率、正确率差多少。如果日志里只有模型回复，没有模板编号，你分不清分数变化来自模型、来自温度，还是来自你昨天改过的那句「请更严格」。版本号就是这本账的页码。

对照 Java：这像接口版本或配置版本。订单服务不会只说「我调用了计价」，还会记下计价规则是哪一版。出了问题，才能回到那一版重放。

**怎么做。**

1. 模板正文开头就写上 `template_id` 和 `version`，让模型也能看见自己在执行哪一版任务。
2. 程序日志打印同样两个字段。不要只写在注释里。
3. 改了任务规则、字段约定或拒答出口，就升版本。只改注释、不改模型看见的文字，可以不升。
4. 旧版本先留着。评测对比需要旧模板还能渲染出当年的 Prompt。

**边界。** 版本号不能代替评测。它只让你知道「当时用的是哪一版」。哪一版更好，要靠同一测试集上的数字。今天先把编号打进渲染结果和调用日志。

## 4. 失败不可避免：错误分类、超时、指数退避重试与明确兜底

### 4.1 对照 Java 后端：超时、重试和熔断你已经写过

**是什么。** 调用大模型 API，本质上是一次外部 HTTP 调用。对方会慢，会限流，会短暂故障，也会因为你的密钥或参数直接拒绝。这和 Java 服务调用下游订单接口是同一类问题。

| Java 里你熟悉的东西 | 今天对应到 |
| --- | --- |
| RestTemplate / WebClient 的连接超时、读取超时 | 单次请求的 `timeout`。到点就切断这次等待 |
| 对 503 做有限次重试 | 只对可重试错误重试，并且有 `max_retries` |
| 重试间隔逐渐拉长 | 指数退避（Exponential Backoff） |
| 重试间隔再加一点随机 | 抖动（Jitter），避免大家同一毫秒一起重试 |
| Resilience4j 的 Retry、CircuitBreaker、Fallback | 今天先手写分类重试和明确兜底。熔断是「连续失败后先别打了」，第 9–10 周还会再碰到 |
| 下游失败时返回明确错误码，而不是假装订单成功 | 审查未完成时返回结构化失败，不返回「无问题通过」 |

**为什么要这样对照。** 模型接口看起来新，失败处理并不新。你不会让支付接口超时后返回「支付成功」。审查接口超时后，也不能返回「没有发现问题」。

**边界。** 今天的示例是单进程命令行脚本，没有上真正的熔断器和线程池。先把「这次失败该不该再试、试完仍失败怎么交代」写对。

### 4.2 先分类：哪些错误可以再试，哪些必须立刻停

**是什么。** 可重试错误，指「现在失败，过一会儿用同样的请求再发一次，有机会成功」。不可重试错误，指「再发一次还是同样的错，而且可能把事情弄得更糟」。分类必须写在程序里。看到异常就一律重试，会把密钥错误打成三次，也会在参数写错时浪费配额。

**可重试错误**（今天的名单）：

| 情况 | 大白话 | 为什么可以再试 |
| --- | --- | --- |
| HTTP 429 | 你发得太快，对方让你稍后再来 | 等一会儿，限流窗口可能过去了 |
| HTTP 500 / 502 / 503 / 504 | 对方自己暂时出错、网关没接住、服务不可用、网关超时 | 常常是短暂故障 |
| 网络超时、连接失败 | 这次等到点了，或根本没连上 | 网络抖动常见，值得有限次再试 |
| 模型输出 JSON / Schema 校验失败 | 回复到了，但字段对不上 | Day 4 已经练过：可以在上限内再要一次合格 JSON |

**不可重试错误**（今天的名单）：

| 情况 | 大白话 | 为什么不要再试 |
| --- | --- | --- |
| HTTP 401 / 403 | 密钥不对，或这个密钥没有权限 | 再发一百次还是同一把错钥匙 |
| HTTP 400 | 请求参数不合法，例如温度超出范围、字段名写错 | 先改请求，再发才有意义 |
| 模型名不存在 | `LLM_MODEL` 写错，或这个账号看不到该模型 | 重试不会让一个不存在的名字突然出现 |

**为什么必须区分。** 可重试错误如果立刻放弃，一次偶发超时就会让整次审查失败。不可重试错误如果继续重试，你会在错误的密钥上连打多次，日志里全是 401，真正的原因反而被淹没。更具体地说：401 再试，不会变成 200。

**怎么做。** 每次失败先得到 `error_type` 和 `retryable`。`retryable=false` 时立即停止，走明确兜底，尝试次数就是已经发生的次数。`retryable=true` 且还没到上限时，才进入退避等待。

**边界。** 上面这份名单覆盖今天作业要处理的主干。不同服务商还会返回别的状态码。没把握时，先按不可重试处理，并在日志里留下状态码。把未知错误一律重试，比少试一次更危险。另外，校验失败可以重试，不表示要把坏 JSON 包装成成功。重试的是「再生成一次」，验收标准不变。

### 4.3 单次超时、最大重试次数、指数退避与抖动

**是什么。**

- **单次超时（timeout）**：这一次 HTTP 调用最多等多久。到点就失败，错误类型记为超时。没有超时，一次卡住的连接可以让命令行停很久。
- **最大重试次数（max_retries）**：第一次失败之后，最多再试几次。今天示例默认 `max_retries=2`，所以加上第一次，一共最多 3 次尝试。
- **指数退避（Exponential Backoff）**：第 1 次失败后等一小会儿，第 2 次失败后等更久。常见算法是：等待时间 = 退避基准 × 2 的（失败次数减 1）次方。基准是 0.5 秒时，大约先等 0.5 秒，再等 1 秒，再等 2 秒。对方如果正在过载，你越等越久，给它恢复的时间。
- **抖动（Jitter）**：在算出来的等待时间上再加一段随机小数。假如 100 个客户端同时收到 429，又都精确等待 0.5 秒，它们会在同一瞬间一起重试，对方再次被打倒。这叫重试风暴。抖动把这 100 次重试拆散到一小段时间里。

**为什么这四件事要一起出现。** 只有超时、没有上限，脚本仍可能重试到天亮。只有上限、每次立刻重试，对方刚限流你又马上敲门。只有固定间隔、没有抖动，很多实例会齐步走。退避基准要可配置：本地演示可以把基准调小，生产环境再调回 0.5 秒或 1 秒。今天的示例提供 `--backoff-base`。

**怎么做。**

1. 创建客户端时传入 `timeout`。
2. 循环次数写成 `1 + max_retries`。
3. 可重试失败且还有下一次时，按指数公式计算等待，再加上 `0` 到「等待时间 × 抖动比例」之间的随机数。
4. 等待期间用 `time.sleep`。日志打印实际等待了多少秒，方便核对。
5. 演示时可以用 `--jitter-seed` 固定随机种子，让两次运行的等待时间对得上。生产环境不必固定它。

**一个具体例子。** 示例 B 的 `retry-success` 场景里，第 1 次模拟 429，第 2 次模拟超时，第 3 次给出合格 JSON。你应看到两次退避等待，而且第二次等待的基准是第一次的两倍。编写本页时把 `--backoff-base` 设成 `0.05`、`--jitter-seed` 设成 `6`，实际打印的等待是 `0.058` 秒和 `0.116` 秒。

**边界。** 退避提高的是「礼貌地再试一次」的机会。它不保证下一次一定成功。超时设得太短，正常的慢回复也会被切断。设得太长，用户会觉得程序死了。今天示例默认 8 秒，只是命令行演示的起点。

### 4.4 明确失败兜底：绝不能静默写成「无问题通过」

**是什么。** 明确失败兜底（Explicit Fallback），指重试耗尽，或遇到不可重试错误之后，返回一份事先约定好的失败结果。这份结果至少包含三件事：审查未完成、错误类型、尝试次数。调用方看见它，就知道这次不能进入「按审查意见改代码」的下一步。

**为什么不能静默返回「无问题通过」。** 假阳性在这里特别贵。`has_issues=false` 的意思是：审查做完了，并且没有发现问题。超时、401、半截 JSON，都表示审查没有做完。如果程序在这些情况下仍返回「没有问题」，后面的合并、上线、统计都会把一次失败当成一次干净的通过。人去看报告时，也会以为模型已经看过这段代码。

对照 Java：下游库存服务超时，订单服务应当返回「库存查询失败」，同时不要把库存写成 0，也不要写成「库存充足」。0 和充足都是业务结论。失败不是结论。

**怎么做。** 今天的兜底对象固定为：

```json
{
  "status": "incomplete",
  "review_completed": false,
  "error_type": "timeout",
  "attempts": 3,
  "retryable": true,
  "message": "可重试错误已经达到上限，审查未完成。"
}
```

`review_completed` 必须是 `false`。不要在失败对象里放 `has_issues: false`。日志和终端都要写明：这次审查没有完成，不能当成「无问题通过」。

**边界。** 兜底保证的是「失败被说成失败」。它不自动通知值班人员，也不把任务重新排队。那些是后面生产化阶段的事。今天先保证命令行和作业脚本不会把失败吞掉。

**幂等也要顺带记住。** 幂等的意思是：同一件事做一次和做两次，业务结果一样。只读的代码审查通常可以重试，因为再问一次模型，不会改数据库。如果以后一次调用会创建工单、扣款、写评论，重试前必须先确认这件事可以安全地再做一次，或者带上幂等键。今天的审查调用按只读处理，所以可重试错误允许再问一次。

## 5. 可运行的 Python 完整示例

示例 A 只用标准库，不需要 API Key。示例 B 需要 Pydantic v2。先激活虚拟环境，再安装：

```bash
python -m pip install pydantic
```

有密钥、并且要走真实接口时，再安装 `openai`。没有密钥时不要为了跑通把密钥写进文件。

系统自带的 `python3` 如果还没装 Pydantic，示例 B 会提示先安装，然后退出码 1。请在已安装依赖的解释器里运行示例 B。

### 5.1 示例 A：Prompt 模板安全渲染演示

**是什么。** 示例 A 用同一段带花括号的 Java 代码，先故意走 `str.format()`，把 `KeyError` 和 `ValueError` 打印出来；再用 `string.Template` 渲染，并带上 `template_id=code_review_v1` 与 `version=1.0.0`。最后故意少传 `$code`，确认 `substitute` 会立刻失败。

**为什么先看失败。** 只看成功渲染，不容易记住花括号为什么危险。先亲眼看到报错，再看安全模板把花括号原样留下。

把代码保存成文件后执行：

```bash
python3 你保存的示例A.py
```

~~~python
"""示例 A：Prompt 模板安全渲染。

对比 str.format() 遇到 Java / JSON 花括号时报错，
以及 string.Template 安全渲染并携带 template_id 与 version。

本文件不访问网络，也不读取 API Key。

运行：
  python3 本文件.py
"""

from __future__ import annotations

import string
import sys

TEMPLATE_ID = "code_review_v1"
TEMPLATE_VERSION = "1.0.0"

JAVA_CODE = """public User find(HttpServletRequest req) {
    String id = req.getParameter("id");
    String sql = "select * from users where id = " + id;
    return jdbc.query(sql);
}
"""

# 把 JSON 形状示例直接写进 format 模板。花括号会被当成占位符。
FORMAT_TEMPLATE_WITH_JSON = """请审查下面的代码，并只输出 JSON：
{code}

输出形状示例：
{"summary": "一句话", "has_issues": true, "issues": []}
"""

SAFE_TEMPLATE = string.Template(
    """template_id=$template_id
version=$version
请审查下面的代码，并只输出 JSON。
待审查代码：
$code

输出形状示例（花括号原样保留，不会被当成占位符）：
{"summary": "一句话", "has_issues": true, "issues": []}
"""
)


def show_format_failure() -> None:
    print("—— 1. str.format() 遇到 JSON 花括号 ——")
    print("模板里既有 {code}，也有 JSON 示例里的 {\"summary\": ...}。")
    try:
        FORMAT_TEMPLATE_WITH_JSON.format(code=JAVA_CODE)
    except KeyError as exc:
        print(f"渲染失败：KeyError: {exc}")
        print("原因：str.format() 把 JSON 里的花括号也当成了占位符名字。")
    except ValueError as exc:
        print(f"渲染失败：ValueError: {exc}")
    print()

    print("—— 2. 把 Java 代码拼进 format 模板后再调用 format() ——")
    merged = "请审查：\n" + JAVA_CODE
    print("Java 方法体里有单独的 { 。str.format() 会把它当成占位符开头。")
    try:
        merged.format()
    except KeyError as exc:
        print(f"渲染失败：KeyError: {exc}")
    except ValueError as exc:
        print(f"渲染失败：ValueError: {exc}")
    print()

    print("—— 3. 模板里留下未配对的花括号 ——")
    try:
        "审查这段：{".format()
    except ValueError as exc:
        print(f"渲染失败：ValueError: {exc}")
    print()


def show_safe_template() -> None:
    print("—— 4. string.Template 安全渲染 ——")
    rendered = SAFE_TEMPLATE.substitute(
        template_id=TEMPLATE_ID,
        version=TEMPLATE_VERSION,
        code=JAVA_CODE.rstrip("\n"),
    )
    print(rendered)
    print("Java 代码里的花括号还在：", "{" in rendered and "}" in rendered)
    print("JSON 示例里的花括号还在：", '{"summary": "一句话"' in rendered)
    print(f"日志可追踪字段：template_id={TEMPLATE_ID} version={TEMPLATE_VERSION}")
    print()

    print("—— 5. 缺少占位符时立刻失败，避免把 $code 原样发给模型 ——")
    try:
        SAFE_TEMPLATE.substitute(template_id=TEMPLATE_ID, version=TEMPLATE_VERSION)
    except KeyError as exc:
        print(f"substitute 失败：KeyError: {exc}")
        print("这里用 substitute，不用 safe_substitute。缺变量时宁可停下，也不要把未替换的占位符送出去。")


def main() -> None:
    print("下面演示 Prompt 模板渲染。没有调用真实接口。")
    print(f"模板编号：{TEMPLATE_ID}，版本：{TEMPLATE_VERSION}")
    print()
    show_format_failure()
    show_safe_template()
    print()
    print("本地演示结束。上面只做了字符串渲染，没有调用真实接口。")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # pragma: no cover - 演示脚本把未预料错误变成可读退出
        print(f"示例 A 运行失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
~~~

读输出时，按顺序看五段。第 1 段应看到 JSON 花括号触发 `KeyError`。第 2 段应看到 Java 方法体触发 `KeyError`。第 3 段应看到未配对花括号触发 `ValueError`。第 4 段应看到完整渲染结果，并且两处花括号检查都是 `True`。第 5 段应看到缺少 `code` 时 `substitute` 失败。

### 5.2 示例 B：稳定代码审查调用器

**是什么。** 示例 B 是一个命令行调用器。它用 Pydantic 读取采样参数和重试参数，用 `string.Template` 渲染带版本号的 Prompt，按错误类型决定重试或立即停止，并在失败时打印结构化兜底。没有 `LLM_API_KEY`，或命令行带了 `--dry-run` 时，走本地模拟。内置三个场景：

- `--scenario retry-success`：第 1 次模拟 429，第 2 次模拟超时，第 3 次返回合格 JSON。
- `--scenario auth-error`：第 1 次模拟 401，立即停止，不重试。
- `--scenario fallback`：每一次都模拟超时，重试耗尽后走明确结构化兜底。

有 `LLM_API_KEY` 且没有 `--dry-run` 时，才调用 OpenAI 兼容接口。密钥只从 `LLM_API_KEY` 读取，根地址和模型名只从 `LLM_BASE_URL`、`LLM_MODEL` 读取。脚本不打印密钥，也不打印根地址。

**为什么 dry-run 也要演示失败。** 没有密钥时，你仍然要看见三件事：可重试错误怎样退避后再成功，401 怎样立刻停住，连续超时怎样明确说「审查未完成」。这三件事如果只写在注释里，作业里很容易漏掉分类和兜底。

```bash
python3 你保存的示例B.py --dry-run --scenario retry-success
python3 你保存的示例B.py --dry-run --scenario auth-error
python3 你保存的示例B.py --dry-run --scenario fallback
```

本地演示如果想缩短等待，可以加上 `--backoff-base 0.05`。若还想让抖动数字可对照，再加上 `--jitter-seed 6`。

~~~python
"""示例 B：稳定代码审查调用器。

带采样参数配置、错误分类重试（指数退避 + 可配置退避基准）和明确兜底。
没有 LLM_API_KEY，或命令行带了 --dry-run 时，走本地模拟，不访问网络。
有密钥且没有 --dry-run 时，才调用 OpenAI 兼容接口。

运行：
  python3 本文件.py --dry-run --scenario retry-success
  python3 本文件.py --dry-run --scenario auth-error
  python3 本文件.py --dry-run --scenario fallback
"""

from __future__ import annotations

import argparse
import json
import os
import random
import string
import sys
import time
from typing import Any, Literal

try:
    from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
except ImportError:
    print(
        "当前解释器里没有 pydantic 包。请先激活虚拟环境，再执行：python -m pip install pydantic",
        file=sys.stderr,
    )
    raise SystemExit(1) from None


TEMPLATE_ID = "code_review_v1"
TEMPLATE_VERSION = "1.0.0"

DEFAULT_CODE = """public User find(HttpServletRequest req) {
    String id = req.getParameter("id");
    String sql = "select * from users where id = " + id;
    return jdbc.query(sql);
}
"""

PROMPT_TEMPLATE = string.Template(
    """template_id=$template_id
version=$version
你是代码审查助手。只根据下面的代码给出 JSON，不要输出 Markdown 围栏。
字段：summary（字符串）、has_issues（布尔）、issues（数组）。
issues 里每条包含 line（从 1 开始的整数）、severity（low/medium/high/critical）、reason、suggestion。
没有问题时 has_issues 为 false，issues 为空数组。

待审查代码：
$code
"""
)

DRY_RUN_SUCCESS_JSON = json.dumps(
    {
        "summary": "发现 1 处 SQL 拼接。",
        "has_issues": True,
        "issues": [
            {
                "line": 3,
                "severity": "high",
                "reason": "外部参数被直接拼进 SQL 字符串。",
                "suggestion": "改成占位符参数，不要拼接用户输入。",
            }
        ],
    },
    ensure_ascii=False,
)


class SamplingConfig(BaseModel):
    """一次请求的采样参数。代码审查默认低温度，并且默认不传 top_p。"""

    model_config = ConfigDict(extra="forbid")

    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    top_p: float | None = Field(default=None, ge=0.0, le=1.0)
    max_tokens: int = Field(default=512, ge=1)
    seed: int | None = None


class RetryConfig(BaseModel):
    """超时、重试次数和退避基准。max_retries 表示失败后最多再试几次。"""

    model_config = ConfigDict(extra="forbid")

    timeout_seconds: float = Field(default=8.0, gt=0.0)
    max_retries: int = Field(default=2, ge=0)
    backoff_base_seconds: float = Field(default=0.5, ge=0.0)
    jitter_ratio: float = Field(default=0.2, ge=0.0, le=1.0)


class ReviewIssue(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    line: int = Field(ge=1)
    severity: Literal["low", "medium", "high", "critical"]
    reason: str = Field(min_length=1)
    suggestion: str = Field(min_length=1)


class CodeReviewReport(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    summary: str = Field(min_length=1)
    has_issues: bool
    issues: list[ReviewIssue]

    @model_validator(mode="after")
    def check_consistency(self) -> CodeReviewReport:
        if self.has_issues and len(self.issues) == 0:
            raise ValueError("has_issues 为 true 时，issues 不能为空")
        if (not self.has_issues) and len(self.issues) > 0:
            raise ValueError("has_issues 为 false 时，issues 必须为空")
        return self


class IncompleteReview(BaseModel):
    """明确失败兜底。绝不能把 has_issues 写成 false 来假装审查通过。"""

    model_config = ConfigDict(extra="forbid")

    status: Literal["incomplete"] = "incomplete"
    review_completed: Literal[False] = False
    error_type: str
    attempts: int = Field(ge=1)
    retryable: bool
    message: str


class CallFailure(Exception):
    def __init__(
        self,
        *,
        error_type: str,
        retryable: bool,
        message: str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.retryable = retryable
        self.message = message
        self.status_code = status_code


def render_prompt(code: str) -> str:
    return PROMPT_TEMPLATE.substitute(
        template_id=TEMPLATE_ID,
        version=TEMPLATE_VERSION,
        code=code.rstrip("\n"),
    )


def classify_status(status_code: int) -> CallFailure:
    if status_code == 429:
        return CallFailure(
            error_type="rate_limit",
            retryable=True,
            message="服务端返回 429，请求被限流。可以在上限内退避后重试。",
            status_code=status_code,
        )
    if status_code in {500, 502, 503, 504}:
        return CallFailure(
            error_type="server_error",
            retryable=True,
            message=f"服务端返回 {status_code}，属于临时故障。可以在上限内退避后重试。",
            status_code=status_code,
        )
    if status_code in {401, 403}:
        return CallFailure(
            error_type="auth_error",
            retryable=False,
            message=f"服务端返回 {status_code}，密钥或权限不对。立即停止，不要重试。",
            status_code=status_code,
        )
    if status_code == 400:
        return CallFailure(
            error_type="bad_request",
            retryable=False,
            message="服务端返回 400，请求参数不合法。立即停止，先改请求再发。",
            status_code=status_code,
        )
    if status_code == 404:
        return CallFailure(
            error_type="model_not_found",
            retryable=False,
            message="服务端返回 404，模型名或路径不存在。立即停止，不要重试。",
            status_code=status_code,
        )
    return CallFailure(
        error_type="http_error",
        retryable=False,
        message=f"服务端返回 {status_code}。未列入可重试名单，按不可重试处理。",
        status_code=status_code,
    )


def compute_backoff_seconds(
    retry_index: int,
    config: RetryConfig,
    rng: random.Random,
) -> float:
    """retry_index 从 1 开始：第 1 次失败后的等待。"""
    exponential = config.backoff_base_seconds * (2 ** (retry_index - 1))
    jitter = rng.uniform(0.0, exponential * config.jitter_ratio) if exponential > 0 else 0.0
    return exponential + jitter


def parse_and_validate(raw: str) -> CodeReviewReport:
    text = raw.strip()
    if text == "":
        raise CallFailure(
            error_type="schema_error",
            retryable=True,
            message="模型输出为空，无法当成审查成功。",
        )
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CallFailure(
            error_type="schema_error",
            retryable=True,
            message=f"模型输出不是合法 JSON：第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}",
        ) from None
    if not isinstance(payload, dict):
        raise CallFailure(
            error_type="schema_error",
            retryable=True,
            message="模型输出的 JSON 顶层必须是对象。",
        )
    try:
        return CodeReviewReport.model_validate(payload)
    except ValidationError as exc:
        details = "；".join(
            f"{'.'.join(str(part) for part in err['loc']) or '(root)'}: {err['msg']}"
            for err in exc.errors()
        )
        raise CallFailure(
            error_type="schema_error",
            retryable=True,
            message=f"模型输出没有通过 Schema 校验：{details}",
        ) from None


def dry_run_attempt(scenario: str, attempt: int) -> str:
    if scenario == "retry-success":
        if attempt == 1:
            raise classify_status(429)
        if attempt == 2:
            raise CallFailure(
                error_type="timeout",
                retryable=True,
                message="单次请求超过 timeout，这次等待被切断。可以在上限内退避后重试。",
            )
        return DRY_RUN_SUCCESS_JSON
    if scenario == "auth-error":
        raise classify_status(401)
    if scenario == "fallback":
        raise CallFailure(
            error_type="timeout",
            retryable=True,
            message="单次请求超过 timeout，这次等待被切断。可以在上限内退避后重试。",
        )
    raise CallFailure(
        error_type="bad_request",
        retryable=False,
        message=f"未知 dry-run 场景：{scenario}",
    )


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


def classify_remote_exception(exc: Exception) -> CallFailure:
    name = type(exc).__name__
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        return classify_status(status_code)

    timeout_names = {"APITimeoutError", "TimeoutError", "ReadTimeout", "ConnectTimeout"}
    connect_names = {"APIConnectionError", "ConnectError", "ConnectionError"}
    if name in timeout_names or "Timeout" in name:
        return CallFailure(
            error_type="timeout",
            retryable=True,
            message="请求超时或连接超时。可以在上限内退避后重试。",
        )
    if name in connect_names:
        return CallFailure(
            error_type="network_error",
            retryable=True,
            message="网络连接失败。可以在上限内退避后重试。",
        )
    if name in {"AuthenticationError", "PermissionDeniedError"}:
        return CallFailure(
            error_type="auth_error",
            retryable=False,
            message="认证或权限失败。立即停止，不要重试。",
        )
    if name in {"BadRequestError", "UnprocessableEntityError"}:
        return CallFailure(
            error_type="bad_request",
            retryable=False,
            message="请求参数不被服务接受。立即停止，先改请求再发。",
        )
    if name in {"NotFoundError"}:
        return CallFailure(
            error_type="model_not_found",
            retryable=False,
            message="模型名或路径不存在。立即停止，不要重试。",
        )
    return CallFailure(
        error_type="remote_error",
        retryable=False,
        message=f"接口调用失败：{name}。未确认可重试，按不可重试处理。",
    )


def call_remote(prompt: str, sampling: SamplingConfig, retry: RetryConfig) -> str:
    from openai import OpenAI

    api_key = os.environ["LLM_API_KEY"].strip()
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()

    print("LLM_API_KEY 与 LLM_BASE_URL 已读取，内容不打印。", file=sys.stderr)
    print(f"模型：{model}", file=sys.stderr)

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=retry.timeout_seconds)
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你只输出符合约定字段的 JSON。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": sampling.temperature,
        "max_tokens": sampling.max_tokens,
    }
    if sampling.top_p is not None:
        kwargs["top_p"] = sampling.top_p
    if sampling.seed is not None:
        kwargs["seed"] = sampling.seed

    try:
        response = client.chat.completions.create(**kwargs)
    except Exception as exc:
        raise classify_remote_exception(exc) from None

    if not response.choices:
        raise CallFailure(
            error_type="schema_error",
            retryable=True,
            message="接口没有返回 choices。",
        )
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise CallFailure(
            error_type="schema_error",
            retryable=True,
            message="回复被 max_tokens 截断。半截 JSON 不能当成审查成功。",
        )
    return choice.message.content or ""


def print_report(report: CodeReviewReport) -> None:
    print("审查完成。结构化结果：")
    print(report.model_dump_json(indent=2, ensure_ascii=False))


def print_fallback(fallback: IncompleteReview) -> None:
    print("走明确失败兜底。这次审查没有完成，不能当成「无问题通过」。")
    print(fallback.model_dump_json(indent=2, ensure_ascii=False))


def run_review(
    *,
    dry_run: bool,
    scenario: str,
    code: str,
    sampling: SamplingConfig,
    retry: RetryConfig,
    rng: random.Random,
) -> int:
    prompt = render_prompt(code)
    print(f"template_id={TEMPLATE_ID} version={TEMPLATE_VERSION}")
    print(
        "采样参数："
        f"temperature={sampling.temperature} "
        f"top_p={sampling.top_p} "
        f"max_tokens={sampling.max_tokens} "
        f"seed={sampling.seed}"
    )
    print(
        "重试参数："
        f"timeout={retry.timeout_seconds}s "
        f"max_retries={retry.max_retries} "
        f"backoff_base={retry.backoff_base_seconds}s "
        f"jitter_ratio={retry.jitter_ratio}"
    )
    print("渲染后的 Prompt 开头：")
    print("\n".join(prompt.splitlines()[:4]))
    print()

    max_attempts = 1 + retry.max_retries
    last_failure: CallFailure | None = None

    for attempt in range(1, max_attempts + 1):
        print(f"—— 第 {attempt} 次尝试（最多 {max_attempts} 次）——")
        try:
            if dry_run:
                raw = dry_run_attempt(scenario, attempt)
                print("本地模拟：这次得到一份模型输出。")
            else:
                raw = call_remote(prompt, sampling, retry)
                print("模型原始输出：")
            print(raw)
            report = parse_and_validate(raw)
        except CallFailure as exc:
            last_failure = exc
            status = f" status={exc.status_code}" if exc.status_code is not None else ""
            print(f"本次失败：error_type={exc.error_type} retryable={exc.retryable}{status}")
            print(exc.message)
            if not exc.retryable:
                fallback = IncompleteReview(
                    error_type=exc.error_type,
                    attempts=attempt,
                    retryable=False,
                    message="遇到不可重试错误，已经立即停止。" + exc.message,
                )
                print_fallback(fallback)
                if dry_run:
                    print("本地 dry-run 结束。上面的失败是脚本内置的模拟，没有调用真实接口。")
                    return 0
                return 1
            if attempt == max_attempts:
                break
            wait_seconds = compute_backoff_seconds(attempt, retry, rng)
            print(
                f"这是可重试错误。按指数退避等待 {wait_seconds:.3f} 秒后再试。"
                f" 基准 {retry.backoff_base_seconds} 秒，当前是第 {attempt} 次失败后的等待。"
            )
            time.sleep(wait_seconds)
            print()
            continue
        else:
            print_report(report)
            if dry_run:
                print("本地 dry-run 结束。上面的成功输出是脚本内置的模拟文本，没有调用真实接口。")
            return 0

    assert last_failure is not None
    fallback = IncompleteReview(
        error_type=last_failure.error_type,
        attempts=max_attempts,
        retryable=True,
        message=(
            "可重试错误已经达到上限，审查未完成。"
            f"最后一次原因：{last_failure.message}"
        ),
    )
    print_fallback(fallback)
    if dry_run:
        print("本地 dry-run 结束。失败兜底也是演示的一部分，没有调用真实接口。")
        return 0
    return 1


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="稳定代码审查调用器：采样参数、分类重试与明确兜底")
    parser.add_argument("--dry-run", action="store_true", help="只跑本地模拟，不调用接口")
    parser.add_argument(
        "--scenario",
        choices=("retry-success", "auth-error", "fallback"),
        default="retry-success",
        help="dry-run 场景：先失败后成功、401 立即停止、或连续超时后兜底",
    )
    parser.add_argument("--code", default=None, help="直接传入待审查的短代码")
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--backoff-base", type=float, default=0.5, help="指数退避的基准秒数")
    parser.add_argument("--jitter-seed", type=int, default=None, help="固定抖动随机种子，便于对照日志")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    code = DEFAULT_CODE if args.code is None else args.code
    if code.strip() == "":
        print("待审查代码不能为空", file=sys.stderr)
        raise SystemExit(1)

    try:
        sampling = SamplingConfig(temperature=args.temperature, max_tokens=args.max_tokens)
        retry = RetryConfig(
            timeout_seconds=args.timeout,
            max_retries=args.max_retries,
            backoff_base_seconds=args.backoff_base,
        )
    except ValidationError as exc:
        print(f"采样或重试参数不合法：{exc.errors()[0]['msg']}", file=sys.stderr)
        raise SystemExit(1) from None

    rng = random.Random(args.jitter_seed)
    dry_run = should_dry_run(args.dry_run)
    if dry_run:
        if os.environ.get("LLM_API_KEY", "").strip() == "":
            print("未读取到 LLM_API_KEY。下面是本地 dry-run，没有调用真实接口。")
        else:
            print("已指定 --dry-run。下面只跑本地模拟，没有调用真实接口。")
        print(f"场景：{args.scenario}。")
        if args.scenario == "retry-success":
            print("模拟顺序：第 1 次 429，第 2 次超时，第 3 次返回合格 JSON。")
        elif args.scenario == "auth-error":
            print("模拟顺序：第 1 次 401。这是不可重试错误，立即停止。")
        else:
            print("模拟顺序：每一次都超时。重试耗尽后走明确结构化兜底。")
    else:
        if args.scenario != "retry-success":
            print("真实调用时忽略 --scenario。该参数只用于本地 dry-run。")
        ensure_remote_ready()

    raise SystemExit(
        run_review(
            dry_run=dry_run,
            scenario=args.scenario,
            code=code,
            sampling=sampling,
            retry=retry,
            rng=rng,
        )
    )


if __name__ == "__main__":
    main()
~~~

读 `--scenario retry-success` 时，确认第 1 次是 429，第 2 次是超时，两次都打印了退避等待，第 3 次才给出 `has_issues: true` 的结构化结果。读 `--scenario auth-error` 时，确认只出现第 1 次尝试，`attempts` 为 1，`retryable` 为 `false`，并且没有第二次请求。读 `--scenario fallback` 时，确认 3 次都是超时，最后的 JSON 里 `status` 为 `incomplete`，`review_completed` 为 `false`，并且没有 `has_issues: false`。

没有 `LLM_API_KEY` 时，直接运行示例 B 也会进入 dry-run，默认场景是 `retry-success`。`--code` 传入空白时，脚本给出能读懂的说明，退出码 1。`--temperature 3` 这种超出范围的采样参数，同样退出码 1。

有密钥时的运行顺序和前几天相同：激活 `agent-study/.venv`，安装 `pydantic` 和 `openai`，用环境变量载入 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`，再运行脚本。编写本页时没有配置可用的模型服务，因此没有真实模型回复可记录。远程失败路径验证了：缺少依赖或环境变量时给出能读懂的说明，以及把根地址指到本机一个没有服务在听的端口时，连接失败且不打印密钥。

`openai` 调用里写的是 `max_tokens`。若你的服务商拒绝这个旧字段，把参数名改成 `max_completion_tokens`。默认不传 `top_p` 和 `seed`。

## 6. 常见踩坑清单

下面每条都是把审查调用做成稳定工程动作时会直接碰到的点。没有把它们写成某一次线上事故。

1. **代码审查仍用很高的温度，或者漏传温度、吃到服务端默认值。** 字段和措辞会散，Day 4 的枚举校验更容易失败。审查和结构化输出把温度放在 0.0 到 0.2，并且在日志里记下实际发出去的值。
2. **同时改 `temperature` 和 `top_p`，事后说不清是谁让输出变了。** 两个参数都在改候选集合。一次只动一个。今天的默认请求只传温度。
3. **看见 `temperature=0` 就把模型当成纯函数，并拿掉 Pydantic 校验。** 浮点计算、模型版本和服务端实现都可能让两次字节对不上。低温度之后仍然要校验。
4. **用 `str.format()` 或 f-string 渲染含 Java / JSON 花括号的 Prompt。** 模板字符串里的 `{}` 会被当成占位符，轻则 `KeyError`，重则 `ValueError`。改用 `string.Template` 或不会撞车的显式占位符。
5. **Prompt 改来改去，日志里没有 `template_id` 和 `version`。** 第 11–12 周对比评测时，你无法判断分数变化来自哪一版提示词。每次渲染和每次请求都带上编号和版本。
6. **失败后不分类，一律重试，或者一律立刻放弃。** 401 重试没有意义。偶发超时一次都不重试，审查会变得很脆。先看 `retryable`，再决定下一步。
7. **重试没有上限，或者失败后立刻连打，没有退避和抖动。** 没有上限会把一次故障拖成停不下来的循环。没有抖动时，许多客户端会在同一时刻一起重试。上限、指数退避和抖动要一起写上。
8. **超时或校验失败后，返回 `has_issues=false` 当作通过。** 这是假阳性。审查没做完，就返回 `review_completed=false`，并带上错误类型和尝试次数。
9. **`max_tokens` 截断后仍把半截 JSON 拿去「尽量解析」。** `finish_reason == "length"` 应当作失败。半截对象不能进入成功分支。
10. **在日志里打印密钥，或把密钥写进示例。** 示例和作业都只从环境变量读取 `LLM_API_KEY`。没有密钥时走 dry-run。不要为了跑通把密钥写进文件。

## 7. 今日实操任务与验收标准

按顺序做。提交方式写在 [homework/README.md](homework/README.md)。

1. 运行示例 A。应看到 `str.format()` 的 `KeyError` / `ValueError`，以及 `string.Template` 带着 `code_review_v1` 和 `1.0.0` 的安全渲染结果。不需要 API Key。
2. 在虚拟环境中安装 Pydantic v2。依次运行示例 B 的三个场景：`--scenario retry-success`、`--scenario auth-error`、`--scenario fallback`。确认能看到先失败后成功、401 立即停止，以及连续超时后的结构化兜底。不要为了跑通把密钥写进文件。
3. 有密钥时再真正调用一次。确认终端没有打印密钥和根地址。这一步不做也交得了作业。
4. 在 [homework/](homework/) 新增 `solution.py`，行为见下面的验收点。
5. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
6. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

### 作业要交的行为

次日验收只看你 push 到 `main` 的 `homework/`。四个维度都要满足。

1. **代码正确性。** `solution.py` 是一个命令行「稳定代码审查调用器」：
   - 用 `string.Template` 或同等安全的显式占位符渲染 Prompt，模板带有 `template_id` 与 `version`（例如 `code_review_v1`）。
   - 采样参数可配置，至少能设置 `temperature` 和 `max_tokens`。代码审查默认使用低温度。
   - 实现错误分类：429、500/502/503/504、超时、网络失败、JSON/Schema 校验失败可以在上限内重试；401/403、400、模型名不存在立即停止。
   - 实现单次超时、最大重试次数、指数退避，退避基准可配置；建议同时加上抖动。
   - 失败时返回明确结构化兜底，至少包含审查未完成、错误类型和尝试次数。不能返回「无问题通过」。
   - 没有 `LLM_API_KEY` 时，自动走本地 `--dry-run`：覆盖 `retry-success`、`auth-error`、`fallback` 三个场景。不报错退出，不硬编码密钥。
   - 有 `LLM_API_KEY` 时，调用 OpenAI 兼容接口。使用的环境变量是 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。
2. **工程规范。** API Key 只来自环境变量。`solution.py` 和 `notes.md` 里不出现密钥，运行时也不打印密钥或 `base_url`。`.venv/` 和 `.env` 不被提交。本课程的忽略规则在 [`agent-study/.gitignore`](../../.gitignore)。虚拟环境和 `.env` 放在 `agent-study/` 下面。带类型标注。解析模型输出时使用 JSON 解析和 Pydantic 校验。不要用 `eval`。
3. **边界处理。** 待审查代码为空时，给出能读懂的说明。采样参数超出范围时，给出能读懂的说明。没有 `LLM_API_KEY` 时不要因为环境里存在别的密钥变量就发起真实请求。调用失败时给出能读懂的说明，不打印密钥。命令行可以另外提供 `--dry-run`，有密钥时也能强制只跑本地演示。不可重试错误不得进入退避重试。重试耗尽后必须走明确兜底。
4. **思考题回答。** `notes.md` 用自己的话回答下面三题。每题都写「是什么」和「为什么」。空着标题，或只把题目再抄一遍，会视为这题还没有回答。

没有密钥也可以交。dry-run 要把三个场景都跑通。真实密钥仍然不要出现在文件里。

### 理解检查题

空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. 什么是 `temperature` 和 `top_p`？为什么代码审查和结构化输出任务要用低温度，而且即便设成 0 也不能把模型当成 100% 确定性的纯函数？
2. 为什么在代码审查场景里不能直接用 Python 的 `str.format()` 拼接含代码的 Prompt？把 Prompt 模板化并加版本号解决什么工程问题？
3. 调用大模型 API 失败时，为什么必须区分「可重试错误」和「不可重试错误」？指数退避（Exponential Backoff）和明确失败兜底各自防什么坑？

## 8. 编写时的验证记录

这一节只记录编写本页时在这台环境里实际跑过的命令和输出摘要。示例 A 和示例 B 的 dry-run 都没有使用真实密钥，因此没有模型回复。dry-run 打印的 429、401、超时和成功 JSON，都是脚本里的固定模拟。

环境：系统 `python3 --version` 打印 `Python 3.12.3`。系统解释器没有安装 `pydantic`，也没有安装 `openai`。编写时因为当前环境无法创建带 `ensurepip` 的临时虚拟环境，改为把 `pydantic 2.14.4` 安装到仓库外的临时目录，再用 `PYTHONPATH` 指向该目录来运行示例 B。为了核对远程失败路径，同一临时目录后来又安装了 `openai 3.74.1`。临时目录没有放进仓库。`LANG` 是 `en_US.UTF-8`。编写 dry-run 时，环境里没有 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。

下面两份 Python 是从本文件的代码块原样抽出后再运行的。抽出后的文件先通过了 `python3 -m py_compile`，退出码 0。抽出内容与编写时保存的脚本一致。

示例 A 不依赖 Pydantic。执行 `python3 example_a.py`，退出码 0，标准错误为空。输出全文：

```text
下面演示 Prompt 模板渲染。没有调用真实接口。
模板编号：code_review_v1，版本：1.0.0

—— 1. str.format() 遇到 JSON 花括号 ——
模板里既有 {code}，也有 JSON 示例里的 {"summary": ...}。
渲染失败：KeyError: '"summary"'
原因：str.format() 把 JSON 里的花括号也当成了占位符名字。

—— 2. 把 Java 代码拼进 format 模板后再调用 format() ——
Java 方法体里有单独的 { 。str.format() 会把它当成占位符开头。
渲染失败：KeyError: '\n    String id = req'

—— 3. 模板里留下未配对的花括号 ——
渲染失败：ValueError: Single '{' encountered in format string

—— 4. string.Template 安全渲染 ——
template_id=code_review_v1
version=1.0.0
请审查下面的代码，并只输出 JSON。
待审查代码：
public User find(HttpServletRequest req) {
    String id = req.getParameter("id");
    String sql = "select * from users where id = " + id;
    return jdbc.query(sql);
}

输出形状示例（花括号原样保留，不会被当成占位符）：
{"summary": "一句话", "has_issues": true, "issues": []}

Java 代码里的花括号还在： True
JSON 示例里的花括号还在： True
日志可追踪字段：template_id=code_review_v1 version=1.0.0

—— 5. 缺少占位符时立刻失败，避免把 $code 原样发给模型 ——
substitute 失败：KeyError: 'code'
这里用 substitute，不用 safe_substitute。缺变量时宁可停下，也不要把未替换的占位符送出去。

本地演示结束。上面只做了字符串渲染，没有调用真实接口。
```

系统 `python3` 在未安装 Pydantic 时直接执行示例 B，退出码 1，标准输出为空，标准错误：

```text
当前解释器里没有 pydantic 包。请先激活虚拟环境，再执行：python -m pip install pydantic
```

示例 B 在已安装 Pydantic 的解释器中执行 `python3 example_b.py --dry-run --scenario retry-success --backoff-base 0.05 --jitter-seed 6`，退出码 0，标准错误为空。输出全文：

```text
未读取到 LLM_API_KEY。下面是本地 dry-run，没有调用真实接口。
场景：retry-success。
模拟顺序：第 1 次 429，第 2 次超时，第 3 次返回合格 JSON。
template_id=code_review_v1 version=1.0.0
采样参数：temperature=0.2 top_p=None max_tokens=512 seed=None
重试参数：timeout=8.0s max_retries=2 backoff_base=0.05s jitter_ratio=0.2
渲染后的 Prompt 开头：
template_id=code_review_v1
version=1.0.0
你是代码审查助手。只根据下面的代码给出 JSON，不要输出 Markdown 围栏。
字段：summary（字符串）、has_issues（布尔）、issues（数组）。

—— 第 1 次尝试（最多 3 次）——
本次失败：error_type=rate_limit retryable=True status=429
服务端返回 429，请求被限流。可以在上限内退避后重试。
这是可重试错误。按指数退避等待 0.058 秒后再试。 基准 0.05 秒，当前是第 1 次失败后的等待。

—— 第 2 次尝试（最多 3 次）——
本次失败：error_type=timeout retryable=True
单次请求超过 timeout，这次等待被切断。可以在上限内退避后重试。
这是可重试错误。按指数退避等待 0.116 秒后再试。 基准 0.05 秒，当前是第 2 次失败后的等待。

—— 第 3 次尝试（最多 3 次）——
本地模拟：这次得到一份模型输出。
{"summary": "发现 1 处 SQL 拼接。", "has_issues": true, "issues": [{"line": 3, "severity": "high", "reason": "外部参数被直接拼进 SQL 字符串。", "suggestion": "改成占位符参数，不要拼接用户输入。"}]}
审查完成。结构化结果：
{
  "summary": "发现 1 处 SQL 拼接。",
  "has_issues": true,
  "issues": [
    {
      "line": 3,
      "severity": "high",
      "reason": "外部参数被直接拼进 SQL 字符串。",
      "suggestion": "改成占位符参数，不要拼接用户输入。"
    }
  ]
}
本地 dry-run 结束。上面的成功输出是脚本内置的模拟文本，没有调用真实接口。
```

同一脚本执行 `--dry-run --scenario auth-error --backoff-base 0.05 --jitter-seed 6`，退出码 0，标准错误为空。输出全文：

```text
未读取到 LLM_API_KEY。下面是本地 dry-run，没有调用真实接口。
场景：auth-error。
模拟顺序：第 1 次 401。这是不可重试错误，立即停止。
template_id=code_review_v1 version=1.0.0
采样参数：temperature=0.2 top_p=None max_tokens=512 seed=None
重试参数：timeout=8.0s max_retries=2 backoff_base=0.05s jitter_ratio=0.2
渲染后的 Prompt 开头：
template_id=code_review_v1
version=1.0.0
你是代码审查助手。只根据下面的代码给出 JSON，不要输出 Markdown 围栏。
字段：summary（字符串）、has_issues（布尔）、issues（数组）。

—— 第 1 次尝试（最多 3 次）——
本次失败：error_type=auth_error retryable=False status=401
服务端返回 401，密钥或权限不对。立即停止，不要重试。
走明确失败兜底。这次审查没有完成，不能当成「无问题通过」。
{
  "status": "incomplete",
  "review_completed": false,
  "error_type": "auth_error",
  "attempts": 1,
  "retryable": false,
  "message": "遇到不可重试错误，已经立即停止。服务端返回 401，密钥或权限不对。立即停止，不要重试。"
}
本地 dry-run 结束。上面的失败是脚本内置的模拟，没有调用真实接口。
```

`--dry-run --scenario fallback --backoff-base 0.05 --jitter-seed 6` 退出码 0，标准错误为空。输出全文：

```text
未读取到 LLM_API_KEY。下面是本地 dry-run，没有调用真实接口。
场景：fallback。
模拟顺序：每一次都超时。重试耗尽后走明确结构化兜底。
template_id=code_review_v1 version=1.0.0
采样参数：temperature=0.2 top_p=None max_tokens=512 seed=None
重试参数：timeout=8.0s max_retries=2 backoff_base=0.05s jitter_ratio=0.2
渲染后的 Prompt 开头：
template_id=code_review_v1
version=1.0.0
你是代码审查助手。只根据下面的代码给出 JSON，不要输出 Markdown 围栏。
字段：summary（字符串）、has_issues（布尔）、issues（数组）。

—— 第 1 次尝试（最多 3 次）——
本次失败：error_type=timeout retryable=True
单次请求超过 timeout，这次等待被切断。可以在上限内退避后重试。
这是可重试错误。按指数退避等待 0.058 秒后再试。 基准 0.05 秒，当前是第 1 次失败后的等待。

—— 第 2 次尝试（最多 3 次）——
本次失败：error_type=timeout retryable=True
单次请求超过 timeout，这次等待被切断。可以在上限内退避后重试。
这是可重试错误。按指数退避等待 0.116 秒后再试。 基准 0.05 秒，当前是第 2 次失败后的等待。

—— 第 3 次尝试（最多 3 次）——
本次失败：error_type=timeout retryable=True
单次请求超过 timeout，这次等待被切断。可以在上限内退避后重试。
走明确失败兜底。这次审查没有完成，不能当成「无问题通过」。
{
  "status": "incomplete",
  "review_completed": false,
  "error_type": "timeout",
  "attempts": 3,
  "retryable": true,
  "message": "可重试错误已经达到上限，审查未完成。最后一次原因：单次请求超过 timeout，这次等待被切断。可以在上限内退避后重试。"
}
本地 dry-run 结束。失败兜底也是演示的一部分，没有调用真实接口。
```

未设置 `LLM_API_KEY` 时直接执行 `python3 example_b.py --backoff-base 0.05 --jitter-seed 6`，退出码 0。输出与上面这一份 `retry-success` 相同，因为默认场景就是 `retry-success`。

不改退避基准、只执行 `--dry-run --scenario retry-success` 时，退出码 0。这一次没有固定抖动种子，实际打印的等待是 `0.557` 秒和 `1.160` 秒，基准分别是默认的 `0.5` 秒和它的两倍。成功 JSON 与上面相同。

`--code` 传入三个空格。退出码 1，标准输出为空，标准错误：

```text
待审查代码不能为空
```

`--temperature 3` 退出码 1，标准输出为空，标准错误：

```text
采样或重试参数不合法：Input should be less than or equal to 2
```

`--max-retries -1` 退出码 1，标准输出为空，标准错误：

```text
采样或重试参数不合法：Input should be greater than or equal to 0
```

把 `LLM_API_KEY` 设成三个空格后执行示例 B。脚本先去掉首尾空白，因此仍然走本地 dry-run。退出码 0，第一行是：

```text
未读取到 LLM_API_KEY。下面是本地 dry-run，没有调用真实接口。
```

把 `LLM_API_KEY` 设成占位字符串 `placeholder-not-a-real-key`，并加上 `--dry-run --scenario auth-error`。退出码 0，第一行是：

```text
已指定 --dry-run。下面只跑本地模拟，没有调用真实接口。
```

同一占位字符串在尚未安装 `openai`、并且没有 `--dry-run` 时，退出码 1，标准输出为空，标准错误：

```text
当前解释器里没有 openai 包。请先激活虚拟环境，再执行：python -m pip install openai
```

安装 `openai 3.74.1` 之后，只设置占位密钥、不设置 `LLM_BASE_URL` 和 `LLM_MODEL`，退出码 1，标准错误：

```text
缺少环境变量 LLM_BASE_URL 或 LLM_MODEL。值不打印。
```

再把 `LLM_BASE_URL` 指到 `http://127.0.0.1:9`，`LLM_MODEL` 设为 `demo-model`，并加上 `--timeout 1 --max-retries 0 --backoff-base 0`。本机这个端口没有服务在听。退出码 1。标准错误只说明密钥和根地址已读取、内容不打印，并打印模型名 `demo-model`。标准输出摘要：

```text
本次失败：error_type=network_error retryable=True
网络连接失败。可以在上限内退避后重试。
走明确失败兜底。这次审查没有完成，不能当成「无问题通过」。
```

兜底 JSON 里 `status` 为 `incomplete`，`review_completed` 为 `false`，`error_type` 为 `network_error`，`attempts` 为 1。终端没有打印占位密钥，也没有打印根地址。

编写本页时没有配置可用的模型服务，因此没有真实模型审查结果可记录。上面这些 dry-run 都没有调用真实接口。

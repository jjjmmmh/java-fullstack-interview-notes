# 第 1 周第 1 天：Python 工程环境 + 大模型 API 对话结构与最小请求脚本

- 日期：2026-12-17
- 读者：写过 Java（JDK、Maven、Spring），Python 还没怎么写过
- 状态：进行中 / 待提交作业
- 作业放到：[homework/](homework/)
- 验收报告会写到：[review.md](review.md)

今天把两块地基放平。第一块是 Python 项目怎么隔离依赖、怎么放密钥。第二块是一次大模型对话在程序里长什么样。后面的 Agent 工具调用循环，就是在今天这份 `messages` 列表上一次次追加、一次次再请求。

## 今天结束时你手里有什么

1. 本机有一个虚拟环境，仓库不会收进 `.venv/` 和 `.env`。
2. 你读过并能运行「示例 A」。它不需要 API Key。
3. 你读懂「示例 B」：它用环境变量调用任意 OpenAI 兼容接口，并流式打印。有密钥就可以跑；没有密钥不要为了交作业把密钥写进文件。
4. `homework/solution.py` 能在终端里多轮对话，记住历史，并设置 `system` 提示词。
5. `homework/notes.md` 用自己的话回答文末三道题。

## 1. Python 工程环境

Java 项目通常已经有三样东西：一台机器上的 JDK、`pom.xml` 里的依赖、Spring 配置里的环境差异。Python 这边今天对齐五样：解释器、`venv`、`pip`、`requirements.txt`、类型标注，再加上密钥用的环境变量。

### 1.1 虚拟环境 `venv`

**是什么。** `venv` 是标准库里的一个模块，用来给当前项目造一间单独的小房间。小房间里有自己的 `python` 和自己的第三方包目录 `site-packages`。命令是 `python3 -m venv .venv`。`.venv` 是这间房间的目录名，可以换，本课程统一用这个名字。

**为什么要管它。** 系统自带的 Python 会被很多工具共用。项目 A 需要某个包的 1 号版本，项目 B 需要 2 号版本时，装在同一间房间里会互相覆盖。虚拟环境让每个项目带一套自己的包。这和「这台机器装了一个 JDK，但每个项目在构建文件里声明自己的依赖」是同一类问题：解释器可以共用，依赖要分开。

**怎么做。**

```bash
cd agent-study
python3 -m venv .venv
```

激活之后，当前终端里的 `python` 和 `python -m pip` 会指向这间小房间。

```bash
# macOS 或 Linux 的 bash / zsh
source .venv/bin/activate
```

```text
Windows 命令提示符：
.venv\Scripts\activate.bat

Windows PowerShell：
.venv\Scripts\Activate.ps1
```

离开这间房间用 `deactivate`。关掉终端也会离开。目录 `.venv` 还在，下次再 `source` 一次即可。

**一个具体例子。** 激活前执行 `which python3`（Windows 上看 `where python`），看到的是系统解释器。激活后再执行 `which python`，路径会落在 `agent-study/.venv/` 里面。随后用 `python -m pip install openai` 装上的包，只出现在这间房间里。

**边界。**

- `venv` 隔离的是 Python 包和这个环境使用的解释器，不隔离操作系统、网络和文件。它不是 Docker 容器。
- 请把房间建在 `agent-study/.venv`。`agent-study/.gitignore` 忽略的是 `agent-study/` 这棵目录树里的 `.venv/`。建在仓库根目录的 `.venv` 不在这份规则里。
- 编写本页时，这台 Ubuntu 上第一次执行 `python3 -m venv /tmp/day1-venv` 失败了，原话是：`ensurepip is not available`。安装发行版包 `python3.12-venv` 之后，同一条命令创建成功。你的环境如果没有这句报错，就不需要装这个包。出现这句报错时，再安装该系统对应的 `python3-venv` 包，然后重新执行创建命令。

### 1.2 `pip`

**是什么。** `pip` 是 Python 的包安装器。`python -m pip install 包名` 会下载这个包以及它声明的依赖，放进**当前解释器**的 `site-packages`。

**为什么要管它。** 第三方库（例如 `openai`）不在标准库里。标准库随解释器自带，例如今天示例 A 用到的 `json`、`dataclasses`。`openai` 需要单独安装。

**怎么做。** 先激活虚拟环境，再安装：

```bash
python -m pip install --upgrade pip
python -m pip install openai
```

这里用 `python -m pip`，是为了让安装器跟着当前这间房间的解释器走。直接敲 `pip` 时，有可能打到系统里另一个 `pip`。

**一个具体例子。** 激活 `agent-study/.venv` 之后执行上面的安装命令，`openai` 会出现在 `.venv/lib/` 下面。换一个没激活的终端，系统的 `python3` 仍然 `import openai` 失败。这就是房间生效的标志。

**边界。** 默认下载源是 PyPI。公司内网源、镜像源是额外配置，今天不展开。安装会访问网络。把包装进系统解释器会让以后的项目很难分清「这台机器为什么有这个包」，所以今天的安装都在已激活的 `.venv` 里做。

编写本页时，在临时虚拟环境里执行 `python -m pip install openai`，装到的版本是 **3.72.0**。你机器上的版本以自己的安装结果为准。

### 1.3 `requirements.txt`

**是什么。** 一个纯文本清单，一行一个「包名 + 版本」。别人拿到项目后，用这一张清单把包装回来。

**为什么要管它。** 只把源代码交给别人时，对方不知道该装哪些包。Java 里这个角色主要落在 `pom.xml` 的依赖声明上。`requirements.txt` 只管「安装哪些包、哪个版本」。Maven 同时还负责编译、测试、打包；那些事今天先不用 Python 的构建工具来做。

**怎么做。** 在已经装好包的虚拟环境里生成清单：

```bash
python -m pip freeze > requirements.txt
```

在一台新机器上、新的虚拟环境里装回去：

```bash
python -m pip install -r requirements.txt
```

**一个具体例子。** 清单里的一行长这样（版本号是格式示意，请用你自己 `pip freeze` 打印出来的那一行）：

```text
openai==1.2.3
```

**边界。**

- `pip freeze` 会把间接依赖也列出来，所以清单往往比你亲手安装的包名更长。
- 清单锁定的是你生成它那一刻的版本。解释器大版本差太多时，个别包可能装不上。
- 私有源的 URL 里有时夹着令牌。这种 URL 不要写进清单，也不要提交。
- 今天的作业不要求提交 `requirements.txt`。如果你提交了，里面只放包名和版本。

### 1.4 类型标注（type hints）

**是什么。** 写在函数和变量旁边的类型说明，例如 `name: str`、`-> int`。它告诉读代码的人和编辑器：这里期望什么类型。

**为什么要管它。** Java 的类型会参与编译，对不上就编不过。Python 的类型标注默认只是说明。标清楚之后，后面写 Agent 时，`messages: list[dict[str, str]]` 这种签名能让人一眼看出「这是一组消息」，编辑器也能跟着提示字段。

**怎么做。** 在参数后面写冒号和类型，在函数括号后面写箭头和返回类型：

```python
def add(left: int, right: int) -> int:
    return left + right


print(repr(add("1", "2")))
```

**一个具体例子。** 上面这个函数把参数标成 `int`。调用时传入两个字符串，Python 仍会执行函数体，两个字符串拼成一个更长的字符串。编写本页时用 `python3` 运行了这段小实验，标准输出是 `'12'`，退出码是 0。命令和原文见文末验证记录。

**边界。** 类型标注默认不阻止函数运行，也不会在运行时自动抛类型错误。想在运行时强制校验，需要另加库（例如以后会见到的 Pydantic）。今天先养成「公开函数写上类型」的习惯，同时记得：写了 `int` 不等于调用者传不进字符串。

`dataclass` 也放在这里一起认识。它是标准库，用来声明「一类有名字的数据」。下面的类会按字段生成初始化方法，效果接近 Java 里一个只有字段的简单数据类。默认生成的对象可以改字段；想创建后禁止修改，可以加 `frozen=True`，今天的示例保持默认可变。

```python
from dataclasses import dataclass


@dataclass
class ChatMessage:
    role: str
    content: str
```

`ChatMessage("user", "你好")` 会得到一个对象。`dataclasses.asdict` 能把它拷成字典。字典就是键值对，JSON 对象进到 Python 里就是字典。HTTP 请求体常用 JSON 这种文本格式，所以示例 A 会把消息从 `dataclass` 走到字典，再走到 JSON 字符串。

### 1.5 `.env` 与环境变量

**是什么。** 环境变量是操作系统交给进程的一组「名字 = 值」。Python 用 `os.environ["LLM_API_KEY"]` 读取。`.env` 是一个放在项目里的文本文件，每一行写一个赋值，用来在本机准备这些值。

**为什么要管它。** API Key 是一串能花钱、能访问你账号的秘密。它一旦出现在源代码或 Git 历史里，看到仓库的人都能拿走。Spring 项目里常见的做法，是把密码留在环境变量或未提交的本地配置里，`application.yml` 只保留非秘密项。Python 今天用同一条规则：秘密只进入进程的环境变量，本地草稿放在 `.env`，并且这个文件被 Git 忽略。

**怎么做。** 在 `agent-study/.env` 写入三行（这是文件内容的样子，不要把真实密钥提交上来）：

```text
LLM_API_KEY=替换成你自己的密钥
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=替换成服务商文档里的模型名
```

`LLM_BASE_URL` 这个例子来自本机安装的 `openai` 3.72.0：库在未单独指定地址时使用的 OpenAI 官方根地址是 `https://api.openai.com/v1`。其他服务商会给你另一个根地址，以那份文档为准。模型名同样以文档为准，本页不指定某一个型号。

程序不会自动去读 `.env` 文件。示例 B 只读进程已经拿到的环境变量。在 bash / zsh 里，可以这样把文件载入当前终端：

```bash
cd agent-study
set -a
source .env
set +a
```

`set -a` 让随后的赋值进入环境，子进程 `python` 才能读到。`set +a` 把这个开关关掉。PowerShell 可以逐个设置，例如 `$env:LLM_API_KEY="替换成你自己的密钥"`。

**一个具体例子。** 密钥放在 `agent-study/.env`。`solution.py` 里只有 `os.environ["LLM_API_KEY"]` 这种读取，没有那串密钥本身。`git status` 里看不到 `.env`。换一台电脑时，重新创建 `.env`，不从 Git 历史里找回它。

**边界。**

- `.env` 是明文，不是加密。它只是「不要提交」这一层。密钥出现在聊天记录、截图、shell 历史里，同样会离开你的电脑。
- `source .env` 按 shell 语法解析。值里有空格、引号或 `#` 时，可能被 shell 拆开或当成注释。那种值要用引号包起来。
- `agent-study/.gitignore` 忽略的文件名是 `.env`。改名叫 `.env.local` 时，要先把新名字写进忽略规则。
- 这份忽略规则只管 `agent-study/` 下面的 `.env`。放在仓库根目录的 `.env` 仍可能被 `git add` 收进去。
- 第三方包 `python-dotenv` 可以在 Python 里加载 `.env`。今天的示例 B 不安装、不调用它。

三个变量各管一件事：

| 变量 | 是什么 |
| --- | --- |
| `LLM_API_KEY` | 接口密钥。客户端把它放进认证信息里发给服务 |
| `LLM_BASE_URL` | 兼容接口的根地址。`openai` 3.72.0 会在它后面拼接路径 `/chat/completions` |
| `LLM_MODEL` | 模型名。同一次代码换模型时，通常只改这个值 |

根地址要写成服务商说的那一层，例如 `https://api.openai.com/v1`。再额外拼上 `/chat/completions` 会和库自己拼接的路径叠在一起。

## 2. Chat Completions：一次对话在程序里长什么样

**Chat Completions** 是一类 HTTP 接口：你把到目前为止的对话交出去，服务返回模型新说的那一段。`openai` 这个 Python 包把这次 HTTP 调用包成了 `client.chat.completions.create(...)`。很多别的服务也实现了同一套字段，所以称为 OpenAI 兼容接口。把 `base_url` 指到那些服务，调用代码可以保持这一套。

一次请求在概念上是这样一份 JSON。这是字段形状，不是本次编写抓到的真实响应：

```json
{
  "model": "服务商文档里的模型名",
  "messages": [
    {"role": "system", "content": "你是一个耐心的 Python 助教。"},
    {"role": "user", "content": "venv 是什么？"}
  ],
  "temperature": 0.2,
  "max_tokens": 300,
  "stream": false
}
```

### 2.1 `messages` 与三种角色

**是什么。** `messages` 是一个列表，里面每一项是一条发言。一条发言至少有 `role`（谁说的）和 `content`（说了什么）。今天使用的三种角色：

| 角色 | 是什么 | 为什么单独存在 |
| --- | --- | --- |
| `system` | 给模型的工作说明：身份、语言、回答格式、禁止事项 | 它和用户的问题分开，模型把它当作这次对话的规矩。放在列表第一条 |
| `user` | 使用这个程序的人说的话 | 每一轮新问题追加一条 |
| `assistant` | 模型之前说过的话 | 你要把上一轮回复写回来，模型才看得到自己刚说过什么 |

**为什么要自己保存这份列表。** 这个 HTTP 接口按「这一次请求里你交来的 messages」来回答。它不会像登录后的 `HttpSession` 那样，在服务端替你记住上一段聊天。服务可以不为每个用户保存会话，程序也就必须在每次请求里带上完整上下文。这就是脚本里要有一个列表，并且一轮一轮 `append` 的原因。

**怎么做。** 对话开始时放入一条 `system`。之后每轮：

1. 用户输入一句，追加 `{"role": "user", "content": 这句话}`。
2. 拿到模型的完整回复，追加 `{"role": "assistant", "content": 回复}`。
3. 下一轮请求把整个列表再送出去。

**一个具体例子。** 两轮之后，列表里有 1 条 system、第 1 轮的 user、第 1 轮的 assistant、第 2 轮的 user。条数是 4。若第 2 轮请求只送最新的那句 user，模型就看不到第 1 轮说过什么。

**边界。**

- 空字符串和只含空白的内容不要追加。列表会被垃圾发言占满，模型也会对着空白发呆。
- `system` 说明在对话开始时放一次。每一轮都再追加一条新的 system，会把规矩和闲聊混在一起。今天的作业保持「开头一条 system」。
- 请求失败时，不要追加一条空的 assistant。否则下一轮会把「失败」伪装成「模型说过空话」。
- 本机安装的 `openai` 3.72.0 在流式增量的类型里，还列出了 `developer` 和 `tool` 两种角色。`developer` 是另一套系统级说明；`tool` 是工具执行结果。今天的校验只接受 `system`、`user`、`assistant`。

### 2.2 `model`、`temperature`、`max_tokens`

**`model` 是什么。** 一串服务商定义的模型名。同一个兼容接口后面可以挂很多模型，这个字段挑选其中一台。

**为什么要单独配置。** 把模型名写死在代码里，换模型就要改代码再提交。放进 `LLM_MODEL` 之后，换模型只改环境变量。

**边界。** 名字写错时，服务会拒绝这次请求。错误信息通常会提到模型不存在或没有权限。本页不列举「哪些名字现在可用」，因为那会过时，而且编写时没有对任何模型发起真实调用。

**`temperature` 是什么。** 采样温度，控制回复的随机程度。`openai` 3.72.0 的参数说明写着：取值在 0 到 2 之间；更高的值（说明里的例子是 0.8）让输出更随机，更低的值（说明里的例子是 0.2）让输出更集中、更稳定。说明还建议：要调它，就不要同时再调 `top_p`。今天的示例只用 `temperature=0.2`。

**为什么 Agent 在意它。** 工具调用时，模型需要稳定地给出函数名和参数。温度低，同样的问题更容易得到同样结构的回复，后面的解析更省事。写诗、起名字时才需要把它调高。它不表示模型「更聪明」或「更笨」。

**边界。** 一部分推理模型不接受这个参数，请求会直接报参数错误。遇到这种报错，先去掉 `temperature`，再对照该模型的文档。温度再低也不等于逐字可复现。

**`max_tokens` 是什么。** 这次回复最多生成多少 token 的上限，用来卡住长度和费用。token 是模型切分文本的小碎片：计费和长度限制都按碎片算，不按「一个汉字」或「一个英文单词」固定换算。精确切分由该模型的分词器决定，今天不用手算。

**为什么要设上限。** 不设上限时，一次跑偏的长回复会把配额用完。设一个够用的上限，例如示例里的 300，短问答足够，长文章会被截断。

**边界。** 这个上限管的是**生成出来的回复**，不管你输入有多长。输入过长会撞上上下文窗口，那是另一个限制，报错也不同。

本机 `openai` 3.72.0 的参数说明同时写了两件事，这里原文照注释转述：

- `max_tokens`：一次 chat completion 里最多生成多少 token，可用来控制费用。
- 同一段注释写明：该值已建议改用 `max_completion_tokens`，并且和 o 系列模型不兼容。`max_completion_tokens` 的说明是：一次完成最多生成的 token 上限，其中包含可见输出和推理用的 token。

所以今天的概念仍然要认识 `max_tokens`，它在大量旧文档和兼容服务里就是这个字段。示例 B 的真实调用使用 `max_completion_tokens=300`，与这份 3.72.0 注释的建议一致。你的服务商如果只认旧字段，再改回 `max_tokens`。作业的思考题问的是这个概念：它限制回复有多长。

### 2.3 普通输出与流式输出（SSE）

**普通输出是什么。** `stream` 不打开时，你的程序发出请求后等待，直到服务生成完整回复，一次拿回一个完整结果。在这个 Python 库里，文本位于最终对象的消息正文。等待期间终端上没有字。

**流式输出是什么。** `stream=True` 时，服务边生成边往外推。`openai` 3.72.0 的参数说明写明：这时使用 **server-sent events**（服务器发送事件，缩写 SSE）。SSE 是一种 HTTP 响应方式：连接保持着，服务器按事件把小块数据推给客户端。

同一库的流式选项注释还写明：事件流在结束时有一条 `data: [DONE]`。若另外打开 `include_usage`，`[DONE]` 之前会多来一块，其中 `choices` 是空数组，用来报告 token 用量。示例 B **没有**打开 `include_usage`，但循环里仍然跳过空的 `choices`，因为库注释已经说明空列表会出现。

**为什么要认识它。** 聊天界面需要「一个字一个字冒出来」。Agent 的工具调用则常常先要一整段结构化结果（函数名和参数都到齐了）再执行工具。两种接收方式服务的是两种产品形态，请求里的 `messages` 是同一份。

**怎么做。** 示例 B 把 `stream=True` 交给库，库把每个事件收成对象。文本在 `chunk.choices[0].delta.content`。3.72.0 的类型里，这个字段是可选字符串，所以代码用 `or ""` 处理空值。你今天不自己解析 SSE 的原始字节。

**一个具体例子。** 普通输出：终端停顿一下，然后整段出现。流式输出：终端里先出现「助手：」，随后文字逐渐接上，最后换行。编写本页时没有发起真实的流式调用，因此这里不贴任何模型回复。

**边界。** 流到一半断网，你手里是半句话。半句话不要当作完整 assistant 消息写进历史，除非你明确把它标成中断。示例 B 只负责打印；多轮历史是作业 `solution.py` 的职责。

### 2.4 为什么这是 Agent 工具调用的地基

Agent 的一轮，在数据上仍然是「交出 `messages`，拿回模型的下一步」。区别只在于模型的下一步有时不是给人看的句子，而是「请调用某个工具」。

下面这份结构来自 `openai` 3.72.0 的类型定义，不是一次真实调用的记录。今天的脚本不发送它。它用来看清：工具循环是在同一份列表上追加。

```python
[
    {"role": "system", "content": "需要查订单时，使用查询订单的工具。"},
    {"role": "user", "content": "订单 1001 到哪了？"},
    {
        "role": "assistant",
        "tool_calls": [
            {
                "id": "call_示例",
                "type": "function",
                "function": {
                    "name": "query_order",
                    "arguments": "{\"order_id\": \"1001\"}",
                },
            }
        ],
    },
    {
        "role": "tool",
        "tool_call_id": "call_示例",
        "content": "订单 1001 已发货",
    },
]
```

类型定义里和今天有关的几点：

- assistant 消息在带有 `tool_calls` 时，`content` 可以不出现。每个工具调用有 `id`、`type`（目前类型注释写的是 `function`）以及 `function.name`、`function.arguments`。
- `arguments` 是模型生成的一串 JSON 文本。同一份类型注释写明：模型不一定生成合法 JSON，也可能编出你没定义过的参数。执行前要在你的代码里校验。这是后几周的事，今天先知道有这道坎。
- 工具结果是另一条消息：`role` 为 `tool`，用 `tool_call_id` 对上那次调用，`content` 放你的程序查到的结果。
- 追加完这条结果，程序用**整个列表**再请求一次，模型才能根据查询结果说出人能读的回答。

今天先把「列表、三种角色、自己保存历史、温度和长度、流式与非流式」握稳。工具调用从第 2 周的路线开始，今天的作业不要求实现 `tool`。

## 3. 示例 A：对话消息构造与校验

这个脚本只使用标准库，不访问网络，不读取密钥。它演示四件事：用 `dataclass` 表示一条消息，转成字典，校验角色和正文，再序列化成 JSON。

把下面整段保存成一个 `.py` 文件后执行：

```bash
python3 你保存的文件名.py
```

```python
"""示例 A：对话消息构造与校验（无需 API Key）。

这个文件只使用 Python 标准库。
它不访问网络，也不读取密钥。
运行：python3 本文件.py
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Literal


# Literal 把 role 收成三个允许的字符串，编辑器可以提示。
# Python 默认不会在运行时因为写错角色而自动报错，所以下面还有 validate_messages。
Role = Literal["system", "user", "assistant"]

ALLOWED_ROLES: set[str] = {"system", "user", "assistant"}


@dataclass
class ChatMessage:
    """一条对话消息，对应接口 messages 数组里的一个对象。

    dataclass 会按字段生成初始化方法。
    默认可变：创建之后还能改 content。
    """

    role: Role
    content: str

    def to_dict(self) -> dict[str, str]:
        """变成普通字典，方便放进 JSON。asdict 会按字段名拷贝。"""
        return asdict(self)


def validate_messages(messages: list[dict[str, str]]) -> None:
    """检查这份列表能不能当作 Chat Completions 的 messages。

    通不过就抛出 ValueError，并说明是第几条。
    """
    if not messages:
        raise ValueError("messages 不能为空")

    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            raise ValueError(
                f"第 {index} 条消息必须是字典，实际是 {type(message).__name__}"
            )

        role = message.get("role")
        content = message.get("content")
        if role not in ALLOWED_ROLES:
            raise ValueError(f"第 {index} 条消息的 role 不合法: {role!r}")
        if not isinstance(content, str) or content.strip() == "":
            raise ValueError(f"第 {index} 条消息的 content 必须是非空字符串")


def build_conversation(
    system_prompt: str,
    turns: list[tuple[Role, str]],
) -> list[dict[str, str]]:
    """system 放在第一条，后面按发生顺序放每一轮。"""
    messages = [ChatMessage(role="system", content=system_prompt)]
    for role, content in turns:
        messages.append(ChatMessage(role=role, content=content))

    payload = [message.to_dict() for message in messages]
    validate_messages(payload)
    return payload


def main() -> None:
    system_prompt = (
        "你是一个耐心的 Python 助教。"
        "用简体中文回答。先用一句话说明概念，再给一个很小的例子。"
    )
    turns: list[tuple[Role, str]] = [
        ("user", "venv 是什么？"),
        (
            "assistant",
            "venv 是项目自己的一套 Python 环境，装进去的包不会写进系统 Python。",
        ),
        ("user", "它解决的问题和 Java 里单独管理依赖有什么对应关系？"),
    ]

    messages = build_conversation(system_prompt, turns)
    request_body = {
        "model": "example-model",
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 300,
        "stream": False,
    }

    print("消息条数:", len(messages))
    print("角色顺序:", [item["role"] for item in messages])
    print("请求体 JSON（只打印，不发送）:")
    print(json.dumps(request_body, ensure_ascii=False, indent=2))

    round_trip = json.loads(json.dumps(messages, ensure_ascii=False))
    validate_messages(round_trip)
    print("JSON 往返后再次校验通过")

    try:
        validate_messages([{"role": "tool", "content": "工具结果留到后面几周"}])
    except ValueError as exc:
        print("非法角色已被拦住:", exc)
    else:
        raise AssertionError("非法角色应该被拦住")

    try:
        validate_messages([{"role": "user", "content": "   "}])
    except ValueError as exc:
        print("空白内容已被拦住:", exc)
    else:
        raise AssertionError("空白内容应该被拦住")

    print("本地校验通过")


if __name__ == "__main__":
    main()
```

`example-model` 是打印用的占位名字，脚本没有把它发给任何服务器。`max_tokens` 出现在这份**未发送**的 JSON 里，是为了让你看见旧字段在请求体中的位置。真正安装了 `openai` 3.72.0 之后的调用示例在下一节，使用的是 `max_completion_tokens`。

## 4. 示例 B：OpenAI 兼容接口的流式对话

这个脚本会在你提供了三个环境变量、并且当前解释器安装了 `openai` 时，发起一次真实请求。编写本页时只核对了库的参数，并用「没装包」和「没设环境变量」两条路径运行过它，**没有**用真实密钥调用模型，所以这里没有模型回复可供粘贴。

```python
"""示例 B：用 OpenAI 兼容接口做一次带 system 提示词的流式对话。

运行前：
1. 在虚拟环境里安装客户端：python -m pip install openai
2. 设置三个环境变量（不要把值写进这个文件）：
   LLM_API_KEY
   LLM_BASE_URL
   LLM_MODEL

编写本示例时，在临时虚拟环境里安装到的库版本是 openai 3.72.0。
参数名按这个版本的构造函数和 chat.completions.create 核对过。
本文件不会打印密钥。
"""

from __future__ import annotations

import os
import sys


def require_env(name: str) -> str:
    """读取必填环境变量。没有值就停下来，避免发出一个空密钥请求。"""
    value = os.environ.get(name, "").strip()
    if value == "":
        print(
            f"缺少环境变量 {name}。请先在当前终端设置它，或从一个未被 Git 跟踪的 .env 载入。",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return value


def main() -> None:
    try:
        from openai import APIError, OpenAI
    except ImportError:
        print(
            "当前解释器里没有 openai 包。请先激活虚拟环境，再执行：python -m pip install openai",
            file=sys.stderr,
        )
        raise SystemExit(1)

    api_key = require_env("LLM_API_KEY")
    base_url = require_env("LLM_BASE_URL")
    model = require_env("LLM_MODEL")

    # 只确认「读到了」，不打印内容。base_url 有时会夹带内部地址，也不打印。
    print("LLM_API_KEY 与 LLM_BASE_URL 已读取，内容不打印。", file=sys.stderr)
    print(f"模型：{model}", file=sys.stderr)

    # timeout 的单位是秒。这个参数在 openai 3.72.0 的 OpenAI() 构造函数里存在。
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=30.0)

    messages: list[dict[str, str]] = [
        {
            "role": "system",
            "content": (
                "你是一个面向 Java 程序员的 Python 助教。"
                "用简体中文，先用一句话解释概念，再给一个不超过 5 行的例子。"
            ),
        },
        {
            "role": "user",
            "content": "用一句话说明：为什么调用大模型时要自己保存 messages 历史？",
        },
    ]

    # stream=True 时，库用服务器发送事件（SSE）把回答一段段推过来。
    # max_completion_tokens 是 openai 3.72.0 注释里建议使用的回答长度上限。
    # 旧名字 max_tokens 仍在这个版本的参数列表里；同一段注释写明它已建议改用新名字，
    # 并且和 o 系列模型不兼容。
    try:
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.2,
            max_completion_tokens=300,
            stream=True,
        )
    except APIError as exc:
        print(f"接口调用失败：{type(exc).__name__}: {exc.message}", file=sys.stderr)
        raise SystemExit(1)

    print("助手：", end="", flush=True)
    try:
        for chunk in stream:
            # 库注释写明：打开 include_usage 时，收尾分片的 choices 可以是空列表。
            if not chunk.choices:
                continue
            text = chunk.choices[0].delta.content or ""
            if text:
                print(text, end="", flush=True)
    except APIError as exc:
        print(file=sys.stderr)
        print(f"流式输出中断：{type(exc).__name__}: {exc.message}", file=sys.stderr)
        raise SystemExit(1)
    print()


if __name__ == "__main__":
    main()
```

有密钥时的运行顺序：

```bash
cd agent-study
source .venv/bin/activate
python -m pip install openai
set -a
source .env
set +a
python 你保存的示例B.py
```

脚本打印到标准错误的只有两句确认：密钥和根地址已读取但内容不打印，以及模型名。模型回复打印到标准输出。`APIError` 在这个版本里是连接错误和 HTTP 状态错误的共同父类；失败时只打印异常类型和 `message`，不打印请求对象，避免把认证头带出来。

## 5. 今日实操任务

按顺序做。作业文件的详细提交方式写在 [homework/README.md](homework/README.md)。

1. 确认 `python3` 可用。在 `agent-study/` 下创建 `.venv` 并激活。若遇到 `ensurepip is not available`，先按上一节安装对应系统的 venv 包，再重新创建。
2. 把示例 A 存成文件，用 `python3` 运行，看到角色顺序、一份未发送的 JSON，以及最后一行「本地校验通过」。
3. 阅读示例 B。准备好三个环境变量再运行。没有密钥就停在读懂代码，不要把密钥写进任何会被提交的文件。
4. 在 [homework/](homework/) 里新增 `solution.py`，行为见下一节验收点 2。
5. 把 [homework/README.md](homework/README.md) 里的模板复制为 `homework/notes.md`，用自己的话回答三道题。
6. `git status` 确认没有 `.env` 和 `.venv`，然后把这两个作业文件 commit 并 push 到 `main`。

## 6. 作业验收标准

次日验收只看你 push 到 `main` 的 `homework/`。三条都要满足。

1. **虚拟环境与忽略规则。** 你在本机建好了 `venv`。提交进仓库的内容里，`.venv/` 和 `.env` 被忽略，作业文件中不出现真实 API Key。本课程已经在 [`agent-study/.gitignore`](../../.gitignore) 写好这些规则；你的 `homework/` 里不要出现 `.env` 或 `.venv`。若你在笔记里提到创建虚拟环境的命令，写你实际执行过的那条即可。
2. **`homework/solution.py`。** 一个命令行脚本，满足下面的行为：
   - 启动时确定一条 `system` 提示词。写在常量里，或启动时输入一次，都可以。
   - 循环读取终端输入。输入 `exit`（不区分大小写）时结束。
   - 只输入空白时，提示再输入一次，不把空白推进 `messages`。
   - 每一轮把这句话以 `user` 追加；得到一条助手回复后，以 `assistant` 追加；然后打印当前条数和角色顺序。
   - 助手回复可以来自兼容接口，环境变量用 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。读不到密钥时，允许使用一句本地占位回复把结构跑通，并在终端写明这是本地占位、没有调用接口。
   - 调用失败时给出能读懂的错误说明，不打印密钥，也不追加空的 assistant 消息。
3. **`homework/notes.md`。** 用自己的话回答下一节三道理解检查题。每题都要写出「是什么」和「为什么」。

## 7. 理解检查题

这三题的空白模板在 [homework/README.md](homework/README.md)，复制到 `homework/notes.md` 再写。

1. 大模型的 Chat Completions 接口为什么通常记不住上一轮？脚本为什么要自己保存 `messages`？
2. `system`、`user`、`assistant` 三种角色各负责什么？API Key 应该放在哪里，怎样避免被 `git push` 送进仓库？
3. `temperature` 和 `max_tokens` 各控制什么？流式输出（SSE）和一次性返回完整结果，差别在哪里？

## 编写时的验证记录

这一节只记录编写本页时在这台环境里实际跑过的命令和输出。示例 B 没有使用真实密钥，因此没有模型回复。

环境：`python3 --version` 打印 `Python 3.12.3`。`LANG` 是 `en_US.UTF-8`。下面的脚本是从本文件的 Python 代码块原样抽出后再运行的。

类型标注小实验（`add` 那一段）退出码 0，标准输出：

```text
'12'
```

示例 A 退出码 0，标准输出：

```text
消息条数: 4
角色顺序: ['system', 'user', 'assistant', 'user']
请求体 JSON（只打印，不发送）:
{
  "model": "example-model",
  "messages": [
    {
      "role": "system",
      "content": "你是一个耐心的 Python 助教。用简体中文回答。先用一句话说明概念，再给一个很小的例子。"
    },
    {
      "role": "user",
      "content": "venv 是什么？"
    },
    {
      "role": "assistant",
      "content": "venv 是项目自己的一套 Python 环境，装进去的包不会写进系统 Python。"
    },
    {
      "role": "user",
      "content": "它解决的问题和 Java 里单独管理依赖有什么对应关系？"
    }
  ],
  "temperature": 0.2,
  "max_tokens": 300,
  "stream": false
}
JSON 往返后再次校验通过
非法角色已被拦住: 第 0 条消息的 role 不合法: 'tool'
空白内容已被拦住: 第 0 条消息的 content 必须是非空字符串
本地校验通过
```

本文件里的 5 段 Python 代码块都通过了 `python3 -m py_compile`，退出码 0。

示例 B 在系统自带的 `python3`（这个解释器里没有安装 `openai`）上运行，退出码 1，标准错误：

```text
当前解释器里没有 openai 包。请先激活虚拟环境，再执行：python -m pip install openai
```

示例 B 再交给已经安装 `openai` 3.72.0 的临时虚拟环境解释器，并且不设置 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。退出码 1，标准错误：

```text
缺少环境变量 LLM_API_KEY。请先在当前终端设置它，或从一个未被 Git 跟踪的 .env 载入。
```

另一次把 `LLM_API_KEY` 设成两个空格，把 `LLM_BASE_URL` 和 `LLM_MODEL` 设成空字符串。脚本会先去掉首尾空白，因此仍然在 `LLM_API_KEY` 处停下。退出码是 1，标准错误与上面这一行相同。这两次都没有发出网络请求。

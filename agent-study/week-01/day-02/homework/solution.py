import os
import sys
from dotenv import load_dotenv
from typing import Literal
from dataclasses import asdict, dataclass

SYSTEM_PROMPT = "你是喜羊羊，回答必须用喜羊羊与灰太狼里面喜羊羊的口吻回答问题"
EXIT_TAG = "EXIT"
Role = Literal["system", "user", "assistant"]
ALLOWED_ROLES: set[str] = {"system", "user", "assistant"}
LLM_MAX_ROUNDS = 6
MAX_TOKENS = 512
    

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

def require_env(name: str) -> str:
    """读取必填环境变量。没有值就停下来，避免发出一个空密钥请求。"""
    load_dotenv()
    value = os.environ.get(name, "").strip()
    if value == "":
        print(
            f"缺少环境变量 {name}。请先在当前终端设置它，或从一个未被 Git 跟踪的 .env 载入。",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return value

def build_conversation(
    system_prompt: str,
    turns: list[tuple[Role, str]],
) -> list[dict[str, str]]:
    """system 放在第一条，后面按发生顺序放每一轮。"""
    messages = [ChatMessage(role="system", content=system_prompt)]
    pairs = 0
    index = 0
    while (
        index + 1 < len(turns)
        and turns[index][0] == "user"
        and turns[index + 1][0] == "assistant"
    ):
        pairs += 1
        index += 2
    extra_pairs = pairs - LLM_MAX_ROUNDS
    if extra_pairs > 0:
        cut = extra_pairs * 2
        removed = turns[:cut]
        del turns[:cut]
        print("删掉了：", removed)
    for role, content in turns:
        messages.append(ChatMessage(role=role, content=content))
    payload = [message.to_dict() for message in messages]
    print(payload)
    validate_messages(payload)
    return payload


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
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=30.0, default_headers={"x-opencode-session": "day-01-demo"})

    trim_messages: list[tuple[Role, str]] = []

    while True:
        s = input("请输入")
        if s.strip() == "":
            print("请输入非空问题")
            continue
        if s.upper() == EXIT_TAG:
            break
        trim_messages.append(("user", s))
        payload = build_conversation(SYSTEM_PROMPT, trim_messages)

        try:
            stream = client.chat.completions.create(
                model=model,
                messages=payload,
                temperature=0.2,
                max_completion_tokens=MAX_TOKENS,
                stream=True,
            )
        except APIError as exc:
            print(f"接口调用失败：{type(exc).__name__}: {exc.message}", file=sys.stderr)
            raise SystemExit(1)

        print("助手：", end="", flush=True)
        answer = ""
        finish_reason = None
        try:
            for chunk in stream:
                # 库注释写明：打开 include_usage 时，收尾分片的 choices 可以是空列表。
                if not chunk.choices:
                    continue
                choice = chunk.choices[0]
                text = choice.delta.content or ""
                if text:
                    print(text, end="", flush=True)
                    answer += text
                if choice.finish_reason:
                    finish_reason = choice.finish_reason
            if finish_reason == "length":
                print("\n回复因达到 max_tokens 上限被截断")
            if answer == "":
                print("这一轮没有可保存的正文，不追加 assistant。")
            else:
                trim_messages.append(("assistant", answer))
        except APIError as exc:
            print(file=sys.stderr)
            print(f"流式输出中断：{type(exc).__name__}: {exc.message}", file=sys.stderr)
            raise SystemExit(1)
        print()



if __name__ == "__main__":
    main()

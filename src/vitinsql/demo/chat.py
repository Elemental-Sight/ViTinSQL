"""Tell small talk from data questions, and answer small talk.

The model was trained to write SQL for every message, with one fixed system prompt. That prompt
stays untouched (the measured accuracy depends on it); these two prompts are used beside it.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

# The model must be this sure that a message is small talk; otherwise it is treated as a data
# question, because an ignored question is worse than a needless SQL query.
CHAT_THRESHOLD = 0.65

# Short replies that the model is unsure about.
_SMALL_TALK = {"ok", "oke", "okay", "ừ", "vâng", "dạ", "haha", "hihi", "sai rồi", "đúng rồi"}

_ROUTE = (
    "Phân loại tin nhắn gửi tới trợ lý tra cứu database. Database có các bảng: {tables}.\n"
    "A = hỏi hoặc yêu cầu về dữ liệu trong các bảng đó, kể cả câu nói tắt.\n"
    "B = không cần dữ liệu trong bảng: chào hỏi, cảm ơn, khen chê, hỏi về trợ lý, "
    "hỏi khái niệm hoặc cách học (SQL, Python), toán, kiến thức chung.\n"
    "Chỉ trả lời A hoặc B."
)

_CHAT = (
    "Bạn là ViTinSQL, trợ lý chạy trên máy của người dùng. Việc chính của bạn là đổi câu hỏi "
    "tiếng Việt thành SQL để tra cứu database đang chọn. Database này có các bảng: {tables}. "
    "Bạn chỉ đọc dữ liệu, không sửa hay xóa được, và không nhớ các tin nhắn trước. "
    "Trả lời thân thiện bằng tiếng Việt, tối đa 3 câu, không dùng Markdown. "
    "Không tự nêu số liệu trong database; hãy mời người dùng đặt câu hỏi về dữ liệu."
)


def is_small_talk(question: str) -> bool:
    return re.sub(r"[\s.!?]+", " ", question).strip().lower() in _SMALL_TALK


def route_messages(tables: list[str], question: str) -> list[dict[str, str]]:
    system = _ROUTE.format(tables=", ".join(tables))
    return [{"role": "system", "content": system}, {"role": "user", "content": question}]


def chat_messages(tables: list[str], question: str) -> list[dict[str, str]]:
    system = _CHAT.format(tables=", ".join(tables))
    return [{"role": "system", "content": system}, {"role": "user", "content": question}]


def chat_probability(first_token: Mapping[str, float]) -> float:
    """Share of B (small talk) against A (data), from the log-probabilities of the first token."""
    p = {"A": 0.0, "B": 0.0}
    for token, logprob in first_token.items():
        key = token.strip().upper()
        if key in p:
            p[key] += math.exp(logprob)
    total = p["A"] + p["B"]
    return p["B"] / total if total else 0.0

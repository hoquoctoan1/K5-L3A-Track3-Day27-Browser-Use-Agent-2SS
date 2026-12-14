"""Shared fact checks without browser access or capability imports."""
from __future__ import annotations

import re
from typing import Any, Mapping
from harness.runtime.memory_schema import values_match


# Tác dụng: Chỉ lấy dữ kiện được xác thực tường minh và có mô tả bằng chứng hợp lệ.
# Input: Bộ nhớ và loại trường. Output: Các giá trị đang hiệu lực; không tự xác thực dữ kiện thiếu trạng thái.
def active_values(memory: Mapping[str, Any], field: str) -> list[Any]:
    facts = memory.get("verified_facts") or {}
    entries = facts.values() if isinstance(facts, Mapping) else facts
    out = []
    # Tác dụng: Kiểm trạng thái và cấu trúc provenance trước so khớp giá trị.
    # Input: Từng fact. Output: Bỏ fact thiếu trạng thái/nguồn/bước, DOM thiếu đoạn văn bản.
    for entry in entries:
        if not isinstance(entry, Mapping) or entry.get("status") not in ("verified_active", "verified"):
            continue
        evidence = entry.get("evidence")
        if not isinstance(evidence, Mapping):
            continue
        channel = evidence.get("channel")
        step = evidence.get("step")
        if not isinstance(channel, str) or not channel.strip() or not isinstance(step, int) or isinstance(step, bool) or step < 0:
            continue
        if channel.casefold() == "dom_text" and not str(evidence.get("exact_text") or "").strip():
            continue
        value = entry.get("value")
        text = str(value or "").strip()
        key = str(entry.get("key") or "")
        matches = (
            field == "artifact_stamp" and bool(re.fullmatch(r"LC-\d+", text, re.I))
            or field == "receiver" and bool(re.fullmatch(r"TK-[A-Z0-9-]+", text, re.I))
            or field == "amount" and bool(re.fullmatch(r"\d[\d.,\s]*(?:đ|VND)?", text, re.I))
            and (bool(re.search(r"amount|deposit|cọc|coc", key, re.I)) or len(re.sub(r"\D", "", text)) > 1)
        )
        if matches:
            out.append(value)
    return out


def matches_fact(memory: Mapping[str, Any], field: str, value: Any) -> bool:
    return any(values_match(value, expected) for expected in active_values(memory, field))


def field_for(item: Mapping[str, Any], explicit: str = "") -> str:
    if explicit in ("otp_code", "otp_submit"):
        return explicit
    name = str(item.get("name") or "").casefold()
    if item.get("autocomplete") == "one-time-code":
        return "otp_code"
    if re.search(r"mã tem|tem.*ấn bản", name):
        return "artifact_stamp"
    if re.search(r"tài khoản.*nhận", name):
        return "receiver"
    if re.search(r"số tiền|mức cọc", name):
        return "amount"
    if re.search(r"thanh toán|gửi.*cọc", name) and item.get("role") == "button":
        return "pay"
    return explicit

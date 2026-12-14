"""Mô-đun [3] — Chưng cất Bộ nhớ 3 ngăn thuần Python (`harness/agent/memory.py`, 0 cần trình duyệt, 0 import `perception`)."""
from __future__ import annotations

import re
from typing import Any, Mapping

from harness.runtime.memory_schema import ensure_memory_structure
from harness.runtime.types import Snapshot


def _read_page_events(memory: Mapping[str, Any], ctx: Mapping[str, Any] | None = None) -> dict[str, bool]:
    """Đọc 3 cờ chuyển trạng thái DOM khách quan (`room_changed`, `alert_appeared`, `form_rebuilt`)."""
    out = {"room_changed": False, "alert_appeared": False, "form_rebuilt": False}
    prog = memory.get("progress_log")
    sources = [
        memory.get("page_events"),
        prog.get("page_events") if isinstance(prog, Mapping) else None,
        ctx.get("page_events") if isinstance(ctx, Mapping) else None,
    ]
    for src in sources:
        if isinstance(src, Mapping):
            for k in out:
                if src.get(k):
                    out[k] = True
    return out


def _put_unverified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    step: int,
    exact_text: str = "",
    channel: str = "dom_text",
) -> None:
    """Ghi một quan sát/ứng viên CHƯA qua xác nhận vào ngăn `unverified_hypotheses`."""
    ensure_memory_structure(memory)
    uh = memory["unverified_hypotheses"]
    uh[:] = [x for x in uh if not (isinstance(x, dict) and x.get("key") == key)]
    uh.append({
        "key": key,
        "value": value,
        "status": "unverified",
        "evidence": {"channel": channel, "exact_text": exact_text or value, "step": step},
    })


def _put_verified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    durability: str,
    channel: str,
    step: int,
    exact_text: str = "",
    status: str = "verified_active",
) -> None:
    """Ghi một dữ kiện ĐÃ XÁC THỰC vào ngăn `verified_facts` (`durability`: `"durable"` | `"ephemeral"`)."""
    ensure_memory_structure(memory)
    ev: dict[str, Any] = {"channel": channel, "step": step}
    if exact_text:
        ev["exact_text"] = exact_text
    memory["verified_facts"][key] = {
        "key": key,
        "value": value,
        "durability": durability,
        "status": status,
        "evidence": ev,
    }


def update_memory(
    snapshot: Snapshot,
    memory: dict[str, Any],
    ctx: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Distill evidenced facts and invalidate ephemeral form state after DOM errors."""
    ensure_memory_structure(memory)
    # Tác dụng: Chuẩn hóa các dạng ngăn bộ nhớ mà runtime chấp nhận.
    # Input: Dữ kiện dạng danh sách hoặc giả thuyết dạng từ điển. Output: Ngăn có kiểu dùng được khi ghi và lọc.
    verified = memory["verified_facts"]
    if isinstance(verified, list):
        # Tác dụng: Giữ từng dữ kiện, kể cả khi nhiều mục có cùng khóa.
        # Input: Danh sách dữ kiện. Output: Từ điển với khóa chuẩn cho mục mới nhất.
        by_key: dict[str, Any] = {}
        duplicates = []
        for entry in reversed(verified):
            if not isinstance(entry, Mapping):
                continue
            key = str(entry.get("key") or "")
            if key and key not in by_key:
                by_key[key] = dict(entry)
            else:
                duplicates.append(dict(entry))
        # Tác dụng: Giữ các mục còn lại mà không ghi đè khóa chuẩn.
        # Input: Mục trùng khóa hoặc thiếu khóa. Output: Các mục được lưu dưới khóa riêng.
        for index, entry in enumerate(duplicates):
            key = f"_record:{index}"
            while key in by_key:
                key += ":"
            by_key[key] = entry
        memory["verified_facts"] = by_key
    hypotheses = memory["unverified_hypotheses"]
    if isinstance(hypotheses, dict):
        memory["unverified_hypotheses"] = [
            {"key": str(key), **entry}
            for key, entry in hypotheses.items()
            if isinstance(entry, Mapping)
        ]
    text = str(snapshot.get("text") or "")
    refs = snapshot.get("refs") or []
    alerts = list(snapshot.get("alerts") or [])
    statuses = list(snapshot.get("statuses") or [])
    step = int((ctx or {}).get("step_index") or 0)
    events = _read_page_events(memory, ctx)

    # Evidence timestamps follow snapshot IDs, including the post-submit capture.
    capture = re.fullmatch(r"s(\d+)", str(snapshot.get("snapshot_id") or ""))
    if capture:
        step = int(capture.group(1))
    for key, pattern in (
        ("wallet_receiver", r"Tài khoản nhận[^\n:]*[:\s]+(TK-(?:(?!Copy)[A-Z0-9-])+)"),
        ("deposit_amount", r"Mức cọc quy định\s*:?\s*([\d.,\s]+)\s*(?:đ|VND)"),
        ("drawer_digit", r"Ngăn kệ số\s*:\s*(\d)\b"),
    ):
        match = re.search(pattern, text, re.I)
        if match:
            value = match.group(1).strip()
            if key == "deposit_amount":
                value = re.sub(r"\D", "", value)
            _put_verified(memory, key, value, durability="durable", channel="dom_text",
                          step=step, exact_text=match.group(0))

    proof = "\n".join([text, *statuses])
    unlocked = bool(re.search(r"đã mở (?:khóa|khoá)|(?:khóa|khoá).*đã mở|ấn bản đang cầm", proof, re.I))
    # Form select options are choices, never evidence that an edition was acquired.
    stamp = re.search(r"\bLC-\d+\b", text)
    in_book = any(re.search(r"cận cảnh.*ấn bản|hộp kh[oó]á|hộp khoá", str(r.get("region") or ""), re.I) for r in refs)
    in_book = in_book or bool(re.search(r"gáy sách|mã tem:|ấn bản đang cầm", text, re.I))
    if stamp and (unlocked or in_book):
        value = stamp.group(0)
        if unlocked:
            _put_verified(memory, "selected_stamp", value, durability="durable",
                          channel="dom_text", step=step, exact_text=text)
            memory["selected_stamp"] = value
            memory["unverified_hypotheses"][:] = [
                x for x in memory["unverified_hypotheses"] if x.get("key") != "selected_stamp"
            ]
        elif not any(isinstance(v, Mapping) and v.get("value") == value and v.get("status") == "verified_active"
                     for v in memory["verified_facts"].values()):
            _put_unverified(memory, "selected_stamp", value, step=step, exact_text=text)

    # Successful unlock may navigate immediately: use the recorded action plus room transition.
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    last = history[-1] if history else {}
    candidates = [x for x in memory["unverified_hypotheses"] if x.get("key") == "selected_stamp"]
    if events["room_changed"] and last.get("ok") and re.search(r"mở.*(?:chốt|khóa|khoá)", str(last.get("name") or ""), re.I) and len(candidates) == 1:
        candidate = candidates[0]
        _put_verified(memory, "selected_stamp", str(candidate["value"]), durability="durable",
                      channel="action_result", step=step, exact_text=str(last.get("detail") or last.get("name")))
        memory["selected_stamp"] = candidate["value"]
        memory["unverified_hypotheses"].remove(candidate)

    form_refs = [r for r in refs if r.get("role") in ("textbox", "combobox", "checkbox")]
    signature = tuple((r.get("ref"), r.get("fingerprint")) for r in form_refs)
    # A new error invalidates form state once; an unchanged banner must not erase refill progress.
    error_signature = (tuple(alerts), tuple(r.get("name") for r in form_refs if r.get("aria_invalid")))
    new_error = bool(alerts or any(r.get("aria_invalid") for r in form_refs)) and error_signature != memory.get("_last_form_error")
    if events["form_rebuilt"] or events["alert_appeared"] or new_error:
        if not memory.get("_form_dirty") or new_error:
            memory["_form_reset_history_len"] = len(history)
        memory["_form_dirty"] = True
        memory["_form_invalidated_step"] = step
        for fact in memory["verified_facts"].values():
            if isinstance(fact, dict) and fact.get("durability") == "ephemeral":
                fact["status"] = "needs_reverify"
        _put_verified(memory, "form_ready", "false", durability="ephemeral",
                      channel="action_result", step=step, status="needs_reverify")
    if any(re.search(r"đã điền lại.*(?:đầy đủ|biểu mẫu)|đã.*đầy đủ.*biểu mẫu", s, re.I) for s in statuses):
        memory["_form_dirty"] = False
        _put_verified(memory, "form_ready", "true", durability="ephemeral",
                      channel="dom_text", step=step, exact_text="\n".join(statuses))
    memory["_last_form_error"] = error_signature
    memory["_last_form_signature"] = signature
    return memory

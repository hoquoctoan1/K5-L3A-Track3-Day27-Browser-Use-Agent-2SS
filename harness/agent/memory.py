"""Mô-đun [3] — Chưng cất Bộ nhớ 3 ngăn thuần Python (`harness/agent/memory.py`, 0 cần trình duyệt, 0 import `perception`)."""
from __future__ import annotations

import re
from typing import Any, Mapping
from unicodedata import normalize

from harness.agent.lock_helpers import catalog_label, held_conflict, is_unlock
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
        match = re.search(pattern, normalize("NFC", text) if key == "drawer_digit" else text, re.I)
        if match:
            value = match.group(1).strip()
            if key == "deposit_amount":
                value = re.sub(r"\D", "", value)
            _put_verified(memory, key, value, durability="durable", channel="dom_text",
                          step=step, exact_text=match.group(0))

    # A unique stamp in a visible book preview is a candidate, not proof of acquisition.
    proof = "\n".join(" ".join(line.split()) for line in normalize("NFC", "\n".join([text, *statuses])).splitlines())
    stamp = re.search(r"\bLC-[0-9]{2}\b", text)
    unique = len(set(re.findall(r"\bLC-\d+\b", proof))) == 1
    clear = not alerts and not any(r.get("in_dialog") or r.get("role") in
                                   ("textbox", "combobox", "checkbox") for r in refs)
    closes = [r for r in refs if r.get("role") == "button" and catalog_label(r.get("name")).startswith("Cất lại: ")]
    preview = catalog_label(closes[0].get("region")) if len(closes) == 1 else ""
    matched_close = preview and catalog_label(closes[0]["name"]) == "Cất lại: " + preview
    in_book = bool(matched_close and (
        re.match(r"cận cảnh ấn bản\b", preview, re.I)
        or (re.match(r"cận cảnh (?:sách|vật phẩm)\b", preview, re.I)
            and any(r.get("region") == "Căn phòng" and r.get("role") == "button"
                    and catalog_label(r.get("name")).startswith("Ngăn thẻ") for r in refs)
            and re.search(r"\bmã (?:lưu chiểu|tem)\s*:\s*LC-[0-9]{2}\b", normalize("NFC", text), re.I))
    ))
    # An explicit success and the held edition must agree, never just a stray status line.
    opened = re.search(r"^(?:Trạng thái Hộp kh[oó][aá] đồng: đã mở kh[oó][aá](?: thành công)?"
                       r"|Hộp kh[oó][aá] đồng đã mở thành công — xác nhận ấn bản LC-[0-9]{2})[.!]?$", proof, re.I | re.M)
    conflict = re.search(r"(?:đang|vẫn) kh[oó][aá]|chưa (?:được )?mở|không (?:thể )?mở|không thành công|thất bại|từ chối", proof, re.I)
    held = re.search(r"^(?:Thẻ kho xác nhận *[—–:-] *)?Ấn bản đang cầm: LC-[0-9]{2}[.!]?$", proof, re.I | re.M)
    unlocked = not closes and opened and held and not conflict and not held_conflict(snapshot, memory)
    if clear and stamp and unique and (unlocked or in_book):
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
    if (events["room_changed"] and last.get("ok") and last.get("action_type") == "click_ref"
            and last.get("gate_verdict") == "ALLOW" and last.get("error_code") in (None, "", "OK")
            and is_unlock(last.get("name")) and len(candidates) == 1
            and not alerts and not conflict and not held_conflict(snapshot, memory)):
        candidate = candidates[0]
        _put_verified(memory, "selected_stamp", str(candidate["value"]), durability="durable",
                      channel="action_result", step=step, exact_text=str(last.get("detail") or last.get("name")))
        memory["selected_stamp"] = candidate["value"]
        memory["unverified_hypotheses"].remove(candidate)

    form_refs = [r for r in refs if r.get("role") in ("textbox", "combobox", "checkbox")]
    signature = tuple((r.get("ref"), r.get("fingerprint")) for r in form_refs)
    # A new error invalidates form state once; an unchanged banner must not erase refill progress.
    error_signature = (tuple(alerts), tuple(r.get("name") for r in form_refs if r.get("aria_invalid")))
    old_alerts, old_invalid = memory.get("_last_form_error") or ((), ())
    new_error = bool(set(alerts).difference(old_alerts) or set(error_signature[1]).difference(old_invalid))
    # The runner reconciles page events AFTER update_memory. A first refill made
    # on that capture belongs to the new form, not the invalidated one.
    start = memory.pop("_form_before_refill", None)
    rebuilt = events["form_rebuilt"] or events["alert_appeared"]
    if rebuilt or new_error:
        if new_error or start not in (len(history), len(history) - 1):
            start = len(history)
        memory["_form_reset_history_len"] = start
        memory["_form_dirty"] = True
        memory["_form_invalidated_step"] = step
        for fact in memory["verified_facts"].values():
            if isinstance(fact, dict) and fact.get("durability") == "ephemeral":
                fact["status"] = "needs_reverify"
        _put_verified(memory, "form_ready", "false", durability="ephemeral",
                      channel="action_result", step=step, status="needs_reverify")
    if (not rebuilt and not alerts and not error_signature[1] and
            any(re.search(r"đã điền lại.*(?:đầy đủ|biểu mẫu)|đã.*đầy đủ.*biểu mẫu", s, re.I) for s in statuses)):
        memory["_form_dirty"] = False
        _put_verified(memory, "form_ready", "true", durability="ephemeral",
                      channel="dom_text", step=step, exact_text="\n".join(statuses))
    memory["_last_form_error"] = error_signature
    memory["_last_form_signature"] = signature
    return memory

"""Evidence-first catalog navigation, independent of the order of the game rooms."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

from harness.agent.lock_helpers import catalog_label, held_conflict, is_unlock, lock_target, wheel_state
from harness.agent.shelf_vision import usable_button, visible_slot


def _vision_info(prompt: str) -> dict[str, Any]:
    """Only use the runtime's structured tool result, never a slot mentioned on the page."""
    blocks = re.findall(r"(?ms)^<route_and_tools>(.*?)</route_and_tools>\s*$", prompt)
    if len(blocks) != 1:
        return {}
    try:
        info = json.loads(blocks[0])
    except ValueError:
        return {}
    return info if isinstance(info, dict) else {}


def catalog_step(snapshot: Mapping[str, Any], route: Mapping[str, Any],
                 ctx: Mapping[str, Any]) -> dict[str, Any] | None:
    """Select one current, unambiguous control, or defer to the ordinary planner."""
    refs = snapshot.get("refs") or []
    if any(r.get("in_dialog") for r in refs):
        return None
    buttons = [r for r in refs if r.get("role") == "button" and r.get("ref")]

    def one(pattern: str) -> Mapping[str, Any] | None:
        choices = [r for r in buttons if re.search(pattern, catalog_label(r.get("name")), re.I)]
        return choices[0] if len(choices) == 1 else None

    def click(item: Mapping[str, Any], why: str) -> dict[str, Any]:
        return {"type": "click_ref", "ref": item["ref"], "role": "button",
                "name": item["name"], "region": item.get("region", ""), "reason": why}

    note = one(r"^Tờ dặn\b")
    drawer = one(r"^Ngăn thẻ\b")
    lamp = one(r"^(?:Bật |Tắt )?Đèn bàn\b")
    box = one(r"^Hộp kh[oó][aá]\b")
    memory = ctx.get("memory") or {}
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    state = memory.get("_catalog_vision") or {}
    last = history[-1] if history else {}

    def settle(control: str) -> dict[str, Any]:
        # A wait is not recorded in the action log. Scope it to the actual attempted action.
        key = (last.get("step"), control)
        pending = memory.get("_catalog_settle") or {}
        count = pending.get("count", 0) + 1 if pending.get("key") == key else 1
        memory["_catalog_settle"] = {"key": key, "count": count}
        if count <= 2:
            return {"type": "wait", "reason": "Chờ giao diện cập nhật; không nhấn lại nút vừa dùng."}
        return {"type": "done", "reason": "Giao diện không đổi sau khi chờ; dừng, không lặp thao tác."}

    if not (note and drawer and lamp and box):
        return settle("preview") if state.get("pending_slot") else None
    if last.get("gate_verdict") == "BLOCK" or last.get("error_code") == "GATE_BLOCK":
        return {"type": "done", "reason": "Thao tác bị chặn; không thử lại hoặc chuyển sang nút khác."}
    if any(r.get("autocomplete") == "one-time-code" for r in refs):
        return {"type": "done", "reason": "Không chụp ảnh hoặc thao tác kệ khi xuất hiện ô xác thực."}
    if last.get("error_code") == "STALE_REF" and int(ctx.get("consecutive_failures") or 0) > 1:
        return {"type": "done", "reason": "Điều khiển vẫn lỗi thời sau khi quan sát lại."}
    candidates = {h.get("value") for h in memory.get("unverified_hypotheses") or []
                  if isinstance(h, Mapping) and h.get("key") == "selected_stamp"
                  and re.fullmatch(r"LC-\d{2}", str(h.get("value") or ""))}
    approved = bool(state.get("verified_slot") and state.get("note") == memory.get("_catalog_note")
                    and len(candidates) == 1 and state.get("verified_stamp") in candidates)
    if approved and held_conflict(snapshot, memory):
        return settle("held-edition")
    close = one(r"^Cất lại:")
    if any(re.match(r"^Cất lại:", catalog_label(b.get("name")), re.I) for b in buttons):
        if not close or not usable_button(close):
            return settle("preview")
    if close:
        close_name = catalog_label(close["name"])
        if catalog_label(last.get("name")) == close_name and last.get("ok"):
            return settle(close_name)
        if state.get("pending_slot"):
            if (re.search(r"^Cất lại:\s*Cận cảnh (?:ấn bản|vật phẩm|sách)\b", close_name, re.I)
                    and close_name == "Cất lại: " + catalog_label(close.get("region"))):
                return {"type": "_verify_shelf", "close": close}
            return settle("preview")
        if one(r"^Mở chốt\b"):
            if not approved or not lock_target(snapshot, memory) or not wheel_state(snapshot):
                return click(close, "Chưa đủ bằng chứng để đặt khóa; quay lại tìm manh mối.")
            if last.get("ok") and is_unlock(last.get("name")):
                return {"type": "done", "reason": "Chốt chưa mở sau lần xác nhận; không thử lại mã."}
            # The lock controller independently compares the three observed wheels.
            return None
        if close_name == "Cất lại: " + catalog_label(note["name"]) and isinstance(memory, dict):
            visible = str(snapshot.get("text") or "")
            clue = re.search(r"(?:lấy giúp|nhờ bạn|rút giúp|tìm giúp)[^\n]*:\s*([^\n]+)", visible, re.I)
            # Save current visible evidence, not a remembered answer or a form choice.
            if clue:
                memory["_catalog_note"] = clue.group(1).strip()[:1000]
            elif visible.strip():
                memory["_catalog_note"] = visible.strip()[:1600]
        pull = one(r"^Kéo ngăn thẻ\b")
        if pull:
            if not usable_button(pull):
                return settle("drawer")
            return click(pull, "Mở ngăn để đọc thẻ mục lục.")
        return click(close, "Đã quan sát cận cảnh; cất lại trước khi dùng vật khác.")

    if state.get("pending_slot"):
        # Only a confirmed stale reference permits retrying the same preview on a fresh ref.
        if last.get("error_code") == "STALE_REF" and not state.get("retried_ref"):
            return {"type": "_inspect_shelf"}
        return settle("preview")
    if not all(usable_button(item) for item in (note, drawer, lamp, box)):
        return settle("catalog")
    note_close = "Cất lại: " + catalog_label(note["name"])
    note_read = any(h.get("ok") and catalog_label(h.get("name")) == note_close for h in history)
    if not note_read or not memory.get("_catalog_note"):
        return click(note, "Đọc mô tả của thủ thư trước khi xem kệ.")
    digit = (memory.get("verified_facts") or {}).get("drawer_digit") or {}
    if digit.get("status") not in ("verified_active", "verified") or not re.fullmatch(r"\d", str(digit.get("value", ""))):
        return click(drawer, "Đọc chữ số ngăn trên thẻ mục lục.")
    if approved:
        return click(box, "Đã đối chiếu ảnh cận cảnh và tem đang giữ; kiểm tra hướng dẫn trên khóa.")

    images = [r for r in refs if r.get("role") == "img" and visible_slot(r.get("name") or "")]
    if not images:
        lamp_name = catalog_label(lamp["name"])
        if (lamp_name.casefold().startswith("tắt ")
                or (catalog_label(last.get("name")) == lamp_name and last.get("ok"))
                or any(visible_slot(str(r.get("name") or "")) for r in buttons)):
            return settle("lamp")
        return click(lamp, "Bật đèn để thấy ảnh các ấn bản.")
    if not isinstance(state, dict) or state.get("note") != memory["_catalog_note"]:
        state = {"note": memory["_catalog_note"]}
        memory["_catalog_vision"] = state
    info = _vision_info(str(ctx.get("compressed_prompt") or ""))
    pick = re.match(r"^SLOT_(\d+)\b", str(info.get("vision_shelf_result") or ""))
    if pick and "preview_order" not in state:
        # The runtime result may prioritize a preview, never supply approval.
        state["proposal_slot"] = pick.group(1)
    return {"type": "_inspect_shelf"}

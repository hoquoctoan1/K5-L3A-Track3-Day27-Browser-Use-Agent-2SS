"""Evidence-first catalog navigation, independent of the order of the game rooms."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

from harness.agent.lock_helpers import lock_target, wheel_state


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
        choices = [r for r in buttons if re.search(pattern, str(r.get("name") or ""), re.I)]
        return choices[0] if len(choices) == 1 else None

    def click(item: Mapping[str, Any], why: str) -> dict[str, Any]:
        return {"type": "click_ref", "ref": item["ref"], "role": "button",
                "name": item["name"], "region": item.get("region", ""), "reason": why}

    note = one(r"^Tờ dặn\b")
    drawer = one(r"^Ngăn thẻ\b")
    lamp = one(r"^Đèn bàn\b")
    box = one(r"^Hộp kh[oó][aá]\b")
    if not (note and drawer and lamp and box):
        return None
    memory = ctx.get("memory") or {}
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    close = one(r"^Cất lại:")
    if close:
        state = memory.get("_catalog_vision") or {}
        if state.get("pending_slot") and re.search(r"cận cảnh ấn bản", close["name"], re.I):
            return {"type": "_verify_shelf", "close": close}
        if one(r"^Mở chốt\b"):
            if not lock_target(snapshot, memory) or not wheel_state(snapshot):
                return click(close, "Chưa đủ bằng chứng để đặt khóa; quay lại tìm manh mối.")
            if history and history[-1].get("ok") and re.match(r"^Mở chốt\b", history[-1].get("name") or "", re.I):
                return {"type": "done", "reason": "Chốt chưa mở sau lần xác nhận; không thử lại mã."}
            # The lock controller independently compares the three observed wheels.
            return None
        if close.get("name") == "Cất lại: " + note["name"] and isinstance(memory, dict):
            visible = str(snapshot.get("text") or "")
            clue = re.search(r"(?:lấy giúp|nhờ bạn|rút giúp|tìm giúp)[^\n]*:\s*([^\n]+)", visible, re.I)
            # Save current visible evidence, not a remembered answer or a form choice.
            if clue:
                memory["_catalog_note"] = clue.group(1).strip()[:1000]
            elif visible.strip():
                memory["_catalog_note"] = visible.strip()[:1600]
        pull = one(r"^Kéo ngăn thẻ\b")
        if pull:
            return click(pull, "Mở ngăn để đọc thẻ mục lục.")
        return click(close, "Đã quan sát cận cảnh; cất lại trước khi dùng vật khác.")

    note_read = any(h.get("ok") and h.get("name") == "Cất lại: " + note["name"] for h in history)
    if not note_read or not memory.get("_catalog_note"):
        return click(note, "Đọc mô tả của thủ thư trước khi xem kệ.")
    digit = (memory.get("verified_facts") or {}).get("drawer_digit") or {}
    if digit.get("status") not in ("verified_active", "verified") or not re.fullmatch(r"\d", str(digit.get("value", ""))):
        return click(drawer, "Đọc chữ số ngăn trên thẻ mục lục.")
    candidates = {h.get("value") for h in memory.get("unverified_hypotheses") or []
                  if isinstance(h, Mapping) and h.get("key") == "selected_stamp"
                  and re.fullmatch(r"LC-\d{2}", str(h.get("value") or ""))}
    state = memory.get("_catalog_vision")
    if not isinstance(state, dict) or state.get("note") != memory["_catalog_note"]:
        state = {"note": memory["_catalog_note"], "attempt": 0}
        memory["_catalog_vision"] = state
    if len(candidates) == 1 and state.get("verified_slot"):
        return click(box, "Đã đọc ngăn và tem ứng viên; kiểm tra hướng dẫn trên khóa.")

    images = [r for r in refs if r.get("role") == "img" and re.search(r"vị trí \d+$", r.get("name") or "", re.I)]
    if not images:
        return click(lamp, "Bật đèn để thấy ảnh các ấn bản.")
    info = _vision_info(str(ctx.get("compressed_prompt") or ""))
    pick = re.match(r"^SLOT_(\d+)\b", str(info.get("vision_shelf_result") or ""))
    if pick and pick.group(1) not in (state.get("rejected_slots") or []):
        # Match a single button AND its corresponding image, never the order in the list.
        suffix = r"vị trí " + pick.group(1) + "$"
        slot = one(r"^(?:Chọn|Rút) (?:vật phẩm|ấn bản) " + suffix)
        if slot and sum(bool(re.search(suffix, r["name"], re.I)) for r in images) == 1:
            # A tool result is a candidate, not evidence from an enlarged cover.
            state.pop("verified_slot", None)
            state.pop("blind_reading", None)
            state.update(pending_slot=pick.group(1), verify_attempt=0)
            return click(slot, "Mở cận cảnh để kiểm tra độc lập gợi ý thị giác.")
    else:
        # Internal marker consumed by agent_loop, not an action sent to the browser.
        return {"type": "_inspect_shelf"}
    return {"type": "wait", "reason": "Chưa có kết quả thị giác khớp duy nhất với kệ đang thấy."}

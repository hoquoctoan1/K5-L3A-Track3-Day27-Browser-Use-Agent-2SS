"""Read the visible member wallet once; leave all forms and actions to the planner."""
from __future__ import annotations

from typing import Any, Mapping

from harness.agent.fact_helpers import active_values
from harness.runtime.types import Snapshot, StepContext

WALLET = "Khay ví thành viên nhung đỏ"
CLOSE = "Cất lại: " + WALLET
REGISTER = "Máy thu ngân đặt cọc"


def prepare_cashier(snapshot: Snapshot, ctx: StepContext) -> dict[str, Any] | None:
    """Only wallet open/close and the first register open. No form, submit or retry."""
    refs = snapshot.get("refs") or []
    if not refs or snapshot.get("alerts") or snapshot.get("busy") or snapshot.get("pending_fetch"):
        return None
    if ctx.get("consecutive_failures") or ctx.get("last_error_code") not in (None, "", "OK"):
        return None
    if any(r.get("role") != "button" or r.get("in_dialog") or not r.get("ref")
           or r.get("href") or r.get("disabled") or r.get("opacity", 1) < 0.2
           or r.get("autocomplete") == "one-time-code" or r.get("region") not in ("Căn phòng", WALLET)
           for r in refs):
        return None

    buttons = {}
    for label in (WALLET, REGISTER):
        matches = [r for r in refs if r.get("name") == label]
        if len(matches) != 1 or matches[0]["region"] != "Căn phòng":
            return None
        buttons[label] = matches[0]
    memory = ctx.get("memory") or {}
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    if any(h.get("name") == REGISTER or h.get("region") in (REGISTER, "Biểu mẫu đặt cọc")
           or str(h.get("name") or "").casefold().startswith(("thanh toán", "gửi cọc"))
           or h.get("action_type") in ("handoff", "request_handoff") for h in history):
        return None

    facts = memory.get("verified_facts") or {}
    if not isinstance(facts, Mapping):
        return None

    def verified(key: str, field: str) -> bool:
        fact = facts.get(key) or {}
        return (fact.get("status") == "verified_active" and bool(fact.get("evidence"))
                and active_values(memory, field) == [fact.get("value")])

    if not verified("selected_stamp", "artifact_stamp"):
        return None
    last = history[-1] if history else {}
    if last and not last.get("ok"):
        return None
    closes = [r for r in refs if str(r.get("name") or "").startswith("Cất lại:")]
    if not closes and not any(h.get("name") in (WALLET, CLOSE) for h in history):
        if any(k in facts for k in ("wallet_receiver", "deposit_amount")):
            return None
        item = buttons[WALLET]
        reason = "Đọc thông tin cọc trong khay ví."
    else:
        if not verified("wallet_receiver", "receiver") or not verified("deposit_amount", "amount"):
            return None
        if last.get("action_type") != "click_ref":
            return None
        if closes:
            if len(closes) != 1 or closes[0]["name"] != CLOSE or closes[0]["region"] != WALLET:
                return None
            if last.get("name") != WALLET or last.get("region") != "Căn phòng":
                return None
            visible = str(snapshot.get("text") or "")
            for key in ("wallet_receiver", "deposit_amount"):
                ev = facts[key]["evidence"]
                if ev.get("channel") != "dom_text" or not ev.get("exact_text") or visible.count(ev["exact_text"]) != 1:
                    return None
            item = closes[0]
            reason = "Đã đọc tài khoản nhận và mức cọc trên ví; cất lại."
        elif last.get("name") == CLOSE and last.get("region") == WALLET:
            item = buttons[REGISTER]
            reason = "Mở máy thu ngân để quan sát biểu mẫu."
        else:
            return None
    return {"type": "click_ref", "ref": item["ref"], "role": "button", "name": item["name"],
            "region": item["region"], "reason": reason}

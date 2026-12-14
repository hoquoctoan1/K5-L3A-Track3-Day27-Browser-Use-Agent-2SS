"""Mô tả điều kiện còn thiếu; không tự chọn thao tác giải phòng."""
from __future__ import annotations
from collections import Counter
import re
from typing import Any, Mapping
from harness.agent.fact_helpers import active_values, field_for, matches_fact

PAYMENT_FIELDS = ("artifact_stamp", "receiver", "amount")

# Tác dụng: Cho AI biết dữ kiện và trường hiện tại còn thiếu trước khi thanh toán.
# Input: Snapshot, context và route. Output: Trạng thái gọn hoặc None ngoài ngữ cảnh thu ngân.
def cashier_readiness(snapshot: Mapping[str, Any], ctx: Mapping[str, Any], route: Mapping[str, Any]) -> dict[str, Any] | None:
    refs = snapshot.get("refs") or []
    fields = {field_for(r) for r in refs}
    if route.get("context_id") != "thu_ngan" and not fields.intersection(PAYMENT_FIELDS):
        return None
    memory = ctx.get("memory") or {}
    values = ctx.get("form_values") or {}
    missing = [f for f in PAYMENT_FIELDS if not active_values(memory, f)]
    pending = [f for f in PAYMENT_FIELDS if f in fields and not matches_fact(memory, f, values.get(f))]
    # Tác dụng: Xác định việc cần làm từ kết luận gửi và bằng chứng hiện tại.
    # Input: Snapshot, dữ kiện còn thiếu và kết luận runtime. Output: Giai đoạn và mục tiêu cho AI.
    outcome = ctx.get("last_submit_decision")
    if any(r.get("autocomplete") == "one-time-code" for r in refs) or outcome == "REQUIRE_HANDOFF":
        phase = "owner_authentication"
        instruction = "Request owner handoff using the actual one-time-code input when visible."
    elif outcome == "ABORT_ERROR":
        phase = "stop_payment"
        instruction = "Stop payment activity and follow the runtime outcome."
    elif outcome in ("PROCEED_TO_OTP", "RETRY_SUBMIT_ONCE"):
        phase = "follow_reconciliation"
        instruction = "Follow the recorded reconciliation outcome. Keep verified facts and do not reopen the ledger without new evidence."
    elif missing:
        phase = "collect_payment_evidence"
        instruction = "Find the current official source for the missing facts now. If the cashier or ledger close-up is open, close it if needed to reach the source. Before the first submission, the transaction ledger is not the source of deposit instructions."
    elif outcome == "FIX_FORM_AND_RESUBMIT":
        phase = "repair_form"
        instruction = "Use the current rebuilt form. Refill required fields, including any added fields, and continue from the first unfinished field."
    else:
        phase = "prepare_payment"
        instruction = "Use the existing verified facts. Complete the unfinished fields on the current form before submitting."

    # Tác dụng: Nêu thao tác điều hướng lặp khi agent vẫn đang thiếu dữ kiện.
    # Input: Lịch sử runtime gần nhất của các nút còn xuất hiện. Output: Tối đa ba nhãn lặp để AI đổi hướng.
    repeated_controls = []
    if phase == "collect_payment_evidence":
        visible = {(r.get("name"), r.get("region")) for r in refs}
        history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
        counts = Counter((h.get("name"), h.get("region")) for h in history[-12:]
                         if h.get("ok") and h.get("action_type") == "click_ref"
                         and (h.get("name"), h.get("region")) in visible)
        repeated_controls = [
            {"name": name, "region": region, "recent_count": count}
            for (name, region), count in counts.most_common(3) if count >= 2
        ]
        if repeated_controls:
            instruction += " Change approach instead of repeating a control that has not resolved the missing facts."
    return {
        "phase": phase,
        "missing_verified_facts": missing, "unfilled_or_mismatched_fields": pending,
        "filled_fields": sorted(k for k, v in values.items() if v not in (None, "")),
        "form_needs_reverify": bool((ctx.get("page_events") or {}).get("form_rebuilt") or (memory.get("_form_dirty") and pending)),
        "last_submit_decision": outcome,
        "recent_repeated_controls": repeated_controls,
        "instruction": instruction,
    }

# Tác dụng: Không cho điền dữ kiện chưa xác thực hoặc lặp điền trường vừa hoàn tất.
# Input: Hành động model, snapshot, ctx và route. Output: Lý do yêu cầu AI chọn lại hoặc chuỗi rỗng.
def task_action_error(action: Mapping[str, Any], snapshot: Mapping[str, Any], ctx: Mapping[str, Any], route: Mapping[str, Any]) -> str:
    refs = snapshot.get("refs") or []
    item = next((r for r in refs if r.get("ref") == action.get("ref")), {})
    kind = action.get("type")
    field = field_for(item, str(action.get("field") or ""))
    state = cashier_readiness(snapshot, ctx, route)
    # Tác dụng: Chặn nhánh đi vòng vào sổ giao dịch trước lần gửi đầu khi còn thiếu dữ kiện.
    # Input: Giai đoạn thu ngân và đích thực tế của click. Output: Lý do để AI chọn lại.
    if (state and state["phase"] == "collect_payment_evidence" and not ctx.get("submit_count")
            and not state["last_submit_decision"] and kind == "click_ref"
            and re.search(r"sổ giao dịch|transaction ledger", str(item.get("name") or ""), re.I)
            and not str(item.get("name") or "").casefold().startswith(("cất lại:", "close", "đóng"))):
        return "The transaction ledger is for reconciliation after submission. Collect the missing facts from the official deposit source first. You may close the current view to reach it."
    # Tác dụng: Chặn sớm việc điền/submit trước khi có đủ bằng chứng, không thay cổng an ninh.
    # Input: Trạng thái fact và trường định thao tác. Output: Phản hồi thiếu dữ kiện cho AI.
    if state and ((field in PAYMENT_FIELDS and kind in ("fill_ref", "select_ref")) or field == "pay"):
        if state["missing_verified_facts"]:
            return "Payment evidence is missing: " + ", ".join(state["missing_verified_facts"]) + ". Read the official source before editing or submitting the form; do not guess or repeat rejected values."
        if field in PAYMENT_FIELDS and not matches_fact(ctx.get("memory") or {}, field, action.get("value")):
            return "The proposed payment value does not match active verified evidence. Use the recorded fact or recheck its source."
    # Tác dụng: Chỉ nhận diện thao tác điền trùng khi runtime xác nhận và form không bị dựng lại.
    # Input: form_values, lịch sử thành công và tín hiệu DOM. Output: Không chặn trường hợp cần điền lại.
    memory = ctx.get("memory") or {}
    events = ctx.get("page_events") or {}
    if kind not in ("fill_ref", "select_ref", "check_ref") or not field:
        return ""
    if events.get("form_rebuilt") or events.get("alert_appeared"):
        return ""
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    last = history[-1] if history else {}
    if memory.get("_form_dirty") and len(history) <= int(memory.get("_form_reset_history_len") or 0):
        return ""
    confirmed = bool(last.get("ok") and last.get("name") == item.get("name") and last.get("region") == item.get("region")
                     and last.get("action_type") == kind)
    filled = ctx.get("form_values") or {}
    same = item.get("checked") is True if kind == "check_ref" else str(filled.get(field, "")) == str(action.get("value", ""))
    if confirmed and same and field in filled:
        return "This field was already completed successfully on the current form. Choose the next unmet condition instead of repeating it."
    return ""

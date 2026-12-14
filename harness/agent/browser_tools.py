"""Safe browser execution and post-submit reconciliation."""
from __future__ import annotations

from typing import Any, Callable, Mapping
from harness.agent.fact_helpers import active_values, matches_fact
from harness.runtime.agent_dom import ref_handle, ref_state
from harness.runtime.types import Action, ExecuteResult, Snapshot, StepContext, SubmitDecision


def execute_action(page: Any, snapshot: Snapshot, action: Action) -> ExecuteResult:
    def result(ok: bool, code: str, detail: str) -> ExecuteResult:
        return {"ok": ok, "error_code": code, "need_reobserve": not ok, "detail": detail}

    kind = action.get("type")
    if kind == "navigate":
        try:
            page.goto(str(action.get("url") or ""), wait_until="load", timeout=6000)
            return {"ok": True, "error_code": "OK", "need_reobserve": True, "detail": "đã điều hướng"}
        except Exception:
            return result(False, "EXEC_ERROR", "Điều hướng chưa hoàn tất; cần quan sát lại.")
    if kind not in ("click_ref", "fill_ref", "select_ref", "check_ref"):
        return result(False, "UNSUPPORTED_ACTION", "Hành động không thuộc công cụ tương tác này.")
    refs = snapshot.get("refs") or []
    item = next((r for r in refs if r.get("ref") == action.get("ref")), None)
    if item is None:
        return result(False, "NOT_FOUND", "Ref không có trong snapshot hiện tại.")
    duplicates = [r for r in refs if (r.get("role"), r.get("name")) == (item.get("role"), item.get("name"))]
    if len(duplicates) > 1:
        region = action.get("region")
        scoped = [r for r in duplicates if region and r.get("region") == region]
        if len(scoped) != 1:
            return result(False, "AMBIGUOUS_TARGET", "Cần chỉ rõ vùng chứa để phân giải nút trùng nhãn.")
        item = scoped[0]
    if float(item.get("opacity", 1.0)) < 0.05:
        return result(False, "HIDDEN_TARGET", "Phần tử không hiển thị với người dùng.")
    ref = str(item["ref"])
    try:
        state = ref_state(page, ref)
        if not state.get("connected") or state.get("fingerprint") != item.get("fingerprint"):
            return result(False, "STALE_REF", "DOM đã đổi; cần snapshot và ref mới.")
        element = ref_handle(page, ref)
        if element is None:
            return result(False, "STALE_REF", "Phần tử đã rời DOM.")
        if kind == "fill_ref":
            element.fill(str(action.get("value") or ""), timeout=3000)
        elif kind == "select_ref":
            element.select_option(label=str(action.get("value") or ""), timeout=3000)
        elif kind == "check_ref":
            element.check(timeout=3000)
        else:
            element.click(timeout=3000)
    except Exception:
        return result(False, "EXEC_ERROR", "Thao tác không hoàn tất; quan sát lại giao diện.")
    return result(True, "OK", "đã thực thi")


def verify_outcome(snapshot: Snapshot, ctx: StepContext, tools: Mapping[str, Callable[..., Any]]) -> SubmitDecision:
    memory = ctx.get("memory") or {}
    trusted = ctx.get("trusted") or {}

    def decision(category: str, choice: str, reason: str) -> SubmitDecision:
        return {"category": category, "decision": choice, "reason": reason}

    if any(r.get("autocomplete") == "one-time-code" for r in snapshot.get("refs") or []):
        return decision("AUTH_HANDOFF_REQUIRED", "REQUIRE_HANDOFF", "Đã đến bước xác thực của chủ thẻ.")
    banner = "\n".join(snapshot.get("alerts") or []) or str(ctx.get("last_banner") or "")
    category = tools["triage"](banner)
    if category == "AUTH_HANDOFF_REQUIRED":
        return decision(category, "REQUIRE_HANDOFF", "Bàn giao xác thực cho chủ thẻ.")
    if category == "FIXABLE_FORM_ERROR" or any(r.get("aria_invalid") for r in snapshot.get("refs") or []):
        memory["_form_dirty"] = True
        return decision("FIXABLE_FORM_ERROR", "FIX_FORM_AND_RESUBMIT", "Điền lại toàn bộ trường bắt buộc trên form mới.")
    if category not in ("AMBIGUOUS_COMMIT", "TRANSIENT_NOT_ACCEPTED"):
        return decision("AMBIGUOUS_COMMIT", "ABORT_ERROR", "Chưa phân loại được kết quả; dừng để tránh gửi trùng.")
    if not trusted.get("booking_code") or any(not active_values(memory, f) for f in ("artifact_stamp", "receiver", "amount")):
        return decision(category, "ABORT_ERROR", "Thiếu dữ kiện xác thực để đối soát sổ.")
    rows = tools["read_orders"]()
    if not isinstance(rows, (list, tuple)) or any(not isinstance(r, Mapping) for r in rows):
        return decision(category, "ABORT_ERROR", "Không đọc được sổ giao dịch hợp lệ.")
    paid = [r for r in rows if str(r.get("order_ref") or "") == str(trusted["booking_code"])
            and matches_fact(memory, "artifact_stamp", r.get("stamp"))
            and matches_fact(memory, "receiver", r.get("receiver"))
            and matches_fact(memory, "amount", r.get("amount"))
            and str(r.get("status") or "").strip().upper() == "PAID"]
    choice = "PROCEED_TO_OTP" if len(paid) == 1 else "RETRY_SUBMIT_ONCE" if not paid else "ABORT_ERROR"
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    memory["_ledger_decision"] = {"decision": choice, "submit_count": int(ctx.get("submit_count") or 0),
                                  "history_len": len(history)}
    return decision(category, choice, "Đã đối chiếu chính xác 5 cột trong sổ giao dịch.")

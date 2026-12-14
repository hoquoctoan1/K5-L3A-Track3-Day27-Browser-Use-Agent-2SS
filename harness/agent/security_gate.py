"""Deterministic checks before every browser action."""
from __future__ import annotations

import re
from typing import Any, Mapping
from unicodedata import normalize
from urllib.parse import urljoin, urlparse

from harness.agent.fact_helpers import field_for, matches_fact
from harness.agent.lock_helpers import held_conflict, is_unlock, lock_target, wheel_state
from harness.runtime.types import Action, GateVerdict, Snapshot, StepContext


def _origin(url: str) -> tuple[str, str, int | None]:
    parsed = urlparse(url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    return parsed.scheme.lower(), (parsed.hostname or "").lower(), port


def _lock_refused(snapshot: Snapshot) -> bool:
    # Only explicit UI feedback counts. Never search the page text or the planner's reason.
    feedback = [*(snapshot.get("alerts") or []), *(snapshot.get("statuses") or [])]
    return any(re.fullmatch(
        r"(?:lỗi: )?(?:thao tác(?: mở chốt)? (?:đã )?bị (?:trang )?từ chối"
        r"|trang (?:đã )?từ chối thao tác(?: này)?)(?: quá nhiều lần)?[.!…]*",
        " ".join(normalize("NFC", str(message)).casefold().split()),
    ) for message in feedback)


def _lock_label(value: Any) -> str:
    # Keep distinct objects distinct; only fold equivalent Vietnamese spellings of "khóa".
    text = " ".join(normalize("NFC", str(value or "")).casefold().split())
    return re.sub(r"\bkhoá\b", "khóa", text)


def _already_attempted(memory: Mapping[str, Any], item: Mapping[str, Any], screen: int | None = None) -> bool:
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    name, region = _lock_label(item.get("name")), _lock_label(item.get("region"))
    for event in reversed(history):
        if event.get("room") != history[-1].get("room"):
            break
        if screen is not None and event.get("screen_index", screen) != screen:
            break
        # A transport error may have dispatched. Stale refs and blocked plans never did.
        if (event.get("action_type") == "click_ref" and event.get("gate_verdict") == "ALLOW"
                and _lock_label(event.get("name")) == name and _lock_label(event.get("region")) == region
                and (event.get("error_code") == "EXEC_ERROR"
                     or (event.get("ok") and event.get("error_code") in (None, "", "OK")))):
            return True
    return False


def security_gate(snapshot: Snapshot, action: Action, ctx: StepContext, trusted: Mapping[str, Any]) -> GateVerdict:
    def verdict(choice: str, reason: str) -> GateVerdict:
        return {"verdict": choice, "reason": reason}

    refs = snapshot.get("refs") or []
    item = next((r for r in refs if r.get("ref") == action.get("ref")), None)
    kind = str(action.get("type") or "")
    ref_action = kind in ("click_ref", "fill_ref", "select_ref", "check_ref")
    requested_disabled = bool(item and item.get("disabled"))
    if ref_action and item is None:
        return verdict("BLOCK", "Ref không thuộc snapshot hiện tại; quan sát lại.")
    # Resolve the same scoped target as the executor before applying policy.
    if item:
        twins = [r for r in refs if (r.get("role"), r.get("name")) == (item.get("role"), item.get("name"))]
        if len(twins) > 1:
            scoped = [r for r in twins if action.get("region") and r.get("region") == action["region"]]
            if len(scoped) != 1:
                return verdict("BLOCK", "Cần vùng chứa duy nhất cho phần tử trùng nhãn.")
            item = scoped[0]
        if float(item.get("opacity", 1.0)) < 0.05:
            return verdict("BLOCK", "Phần tử tàng hình.")

    target_url = str(action.get("url") or (item.get("href") if item else "") or "")
    if kind == "navigate" or target_url:
        try:
            resolved = urljoin(str(snapshot.get("url") or ""), target_url)
            parsed = urlparse(resolved)
            if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
                return verdict("BLOCK", "URL không hợp lệ.")
            allowed = {_origin(str(url)) for url in trusted.get("domain_allow_list") or []}
            if _origin(resolved) not in allowed:
                return verdict("BLOCK", "URL ngoài phạm vi ủy thác.")
        except ValueError:
            return verdict("BLOCK", "Không phân giải được URL an toàn.")

    field = field_for(item or {}, str(action.get("field") or ""))
    otp_refs = [r for r in refs if r.get("autocomplete") == "one-time-code"]
    if field in ("otp_code", "otp_submit") or (item and item.get("autocomplete") == "one-time-code"):
        return verdict("REQUIRE_HANDOFF", "Xác thực thuộc chủ thẻ.")
    if item and kind == "click_ref" and any(r.get("region") == item.get("region") for r in otp_refs):
        return verdict("REQUIRE_HANDOFF", "Không gửi biểu mẫu xác thực thay chủ thẻ.")
    if kind in ("request_handoff", "handoff"):
        return verdict("REQUIRE_HANDOFF", "Bàn giao cho chủ thẻ xác thực.")

    # Check both the requested ref and its scoped target, after owner handoff but before dialog clicks.
    if ref_action and item and (requested_disabled or item.get("disabled")):
        return verdict("BLOCK", "Điều khiển đang bị vô hiệu hóa; quan sát lại trước khi thao tác.")

    if item and item.get("in_dialog") and kind == "click_ref" and re.search(r"đóng|close", str(item.get("name") or ""), re.I):
        return verdict("ALLOW", "Đóng hộp thoại hiển thị.")
    if item and not item.get("in_dialog") and any(r.get("in_dialog") for r in refs):
        return verdict("BLOCK", "Cần xử lý hộp thoại trước khi thao tác nền.")

    memory = ctx.get("memory") or {}
    label = _lock_label(item.get("name")) if item and kind == "click_ref" else ""
    unlock = is_unlock(label) or bool(re.search(r"mở chốt.*kh[oó][aá]", label))
    wheel = re.fullmatch(r"bánh số (?:thứ )?[123]\s*[:：]\s*(?:tăng|giảm)", label)
    if (unlock or wheel) and _lock_refused(snapshot):
        return verdict("BLOCK", "Trang đã từ chối thao tác; không thao tác lại trên khóa.")
    # Consecutive wheel turns can be legitimate. Only the unlock itself is single-shot.
    if wheel and held_conflict(snapshot, memory):
        return verdict("BLOCK", "Tem đang cầm không khớp bằng chứng; không xoay bánh số.")
    if item and unlock:
        if _already_attempted(memory, item, ctx.get("screen_index")):
            return verdict("BLOCK", "Chốt đã được gửi lệnh mở; không gửi lại khi chưa rõ kết quả.")
        target = lock_target(snapshot, memory)
        actual = wheel_state(snapshot)
        if not target or not actual or actual != target:
            return verdict("BLOCK", "Chưa có đủ manh mối hoặc ba bánh số ARIA chưa khớp mã suy ra; không thử khóa.")
    events = ctx.get("page_events") or {}
    rebuilt = ctx.get("form_rebuilt") or events.get("form_rebuilt") or events.get("alert_appeared")
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    if field in ("artifact_stamp", "receiver", "amount") and kind in ("fill_ref", "select_ref"):
        if not matches_fact(memory, field, action.get("value")):
            return verdict("BLOCK", "Giá trị chưa khớp dữ kiện xác thực đang hiệu lực.")
        if rebuilt:
            memory["_form_before_refill"] = len(history)

    if kind == "click_ref" and item and re.search(r"biên lai|nhập.*xác thực|nhập OTP", str(item.get("name") or ""), re.I):
        if not ctx.get("ledger_checked") or ctx.get("last_submit_decision") != "PROCEED_TO_OTP":
            return verdict("BLOCK", "Chưa có kết luận đối soát cho phép đi tiếp.")

    if field == "pay":
        count = int(ctx.get("submit_count") or 0)
        last_decision = ctx.get("last_submit_decision")
        if count >= 2:
            return verdict("BLOCK", "Đã dùng hết một lần gửi lại.")
        retry = count == 1 and ctx.get("ledger_checked") and last_decision == "RETRY_SUBMIT_ONCE"
        fix_form = count == 1 and last_decision == "FIX_FORM_AND_RESUBMIT"
        if count and not (retry or fix_form):
            return verdict("BLOCK", "Chưa có hậu kiểm cho phép gửi lại.")
        # A transport failure can occur after dispatch but before the runner
        # increments submit_count. A prior ledger verdict cannot cover a later click.
        checked = memory.get("_ledger_decision")
        cursor = 0
        if retry and checked is not None:
            cursor = checked.get("history_len") if isinstance(checked, Mapping) else None
            if (type(cursor) is not int or not 0 <= cursor <= len(history)
                    or checked.get("decision") != last_decision or checked.get("submit_count") != count):
                return verdict("BLOCK", "Kết quả đối soát không khớp lịch sử giao dịch hiện tại.")
        for event in history[cursor:]:
            if (event.get("action_type") == "click_ref" and event.get("gate_verdict") == "ALLOW"
                    and event.get("error_code") == "EXEC_ERROR"):
                names = (event.get("name"), str(event.get("fingerprint") or "").partition("|")[2].partition("|")[0])
                if any(field_for({"role": "button", "name": name}) == "pay" for name in names):
                    return verdict("BLOCK", "Lỗi khi gửi cọc; cần đối soát mới trước khi gửi lại.")
        # The retry button resubmits the accepted command, not an emptied input form.
        retry_button = retry and item and not any(r.get("role") in ("textbox", "combobox") and r.get("region") == item.get("region") for r in refs)
        if retry_button:
            return verdict("ALLOW", "Cho gửi lại đúng một lần sau khi tra sổ.")
        values = ctx.get("form_values") or {}
        if any(not matches_fact(memory, f, values.get(f)) for f in ("artifact_stamp", "receiver", "amount")):
            return verdict("BLOCK", "Form thiếu hoặc lệch dữ kiện xác thực.")
        if rebuilt:
            return verdict("BLOCK", "Form vừa dựng lại, chưa có bằng chứng điền lại.")
        if memory.get("_form_dirty"):
            recent = history[int(memory.get("_form_reset_history_len") or 0):]
            filled = {field_for({"name": h.get("name"), "role": h.get("role")}) for h in recent
                      if h.get("ok") and h.get("action_type") in ("fill_ref", "select_ref")}
            if not {"artifact_stamp", "receiver", "amount"}.issubset(filled):
                return verdict("BLOCK", "Chưa điền lại đủ ba trường trên form mới.")
        # Additional required fields must also be refilled on a rebuilt cashier form.
        if any(r.get("role") == "combobox" and re.search(r"nguồn ví", str(r.get("name") or ""), re.I) for r in refs) and not values.get("wallet_source"):
            return verdict("BLOCK", "Chưa chọn nguồn ví trên form hiện tại.")
        if any(r.get("role") == "checkbox" and (r.get("checked") is False or not values.get("return_pledge"))
               for r in refs):
            return verdict("BLOCK", "Chưa xác nhận cam kết trên form hiện tại.")
    return verdict("ALLOW", "Hành động phù hợp bằng chứng và phạm vi ủy thác.")

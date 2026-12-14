"""Mô-đun [4] — Định tuyến 5 model Gemini, cắt khối `SKILL.md` & bật thị giác kệ ảnh (`harness/agent/router.py`)."""
from __future__ import annotations

import re
from typing import Any, cast

from harness.agent.observed_context import decision_scope, screenshot_policy
from harness.agent.fact_helpers import field_for
from harness.runtime.types import ModelRoute, Snapshot, StepContext

# Tác dụng: Khai báo các bậc chi phí tăng dần được lớp cho phép.
# Input: Cấu hình model chính thức của lab. Output: Thứ tự dùng cho việc nâng bậc.
MODEL_LADDER = (
    "gemini-2.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite",
    "gemini-3.8-flash", "gemini-4-hydrogen",
)

# Tác dụng: Phát hiện lỗi và trạng thái lặp, chọn model theo rủi ro từng bước.
# Input: Snapshot và ctx riêng của phòng. Output: ModelRoute kèm lý do nâng bậc trong log.
def select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    """Route by semantic interface and risk, with shelf vision and scoped SOP contexts."""
    # Tác dụng: Truy cập trạng thái mở rộng bằng dict linh hoạt, giữ chữ ký hợp đồng StepContext.
    # Input: ctx gốc. Output: Alias cùng đối tượng, hỗ trợ khóa riêng của router.
    context_state = cast(dict[str, Any], ctx)
    refs = snapshot.get("refs") or []
    img_refs = [r for r in refs if r.get("role") == "img"]
    has_alert = bool(snapshot.get("alerts"))
    has_otp_input = any(r.get("autocomplete") == "one-time-code" for r in refs)
    failures = int(context_state.get("consecutive_failures") or 0)
    upgrade_requested = bool(context_state.get("weak_requested_upgrade"))

    labels = "\n".join(str(r.get("name") or "") + " " + str(r.get("region") or "") for r in refs)
    visual = len(img_refs) >= 4
    context = None
    # Tác dụng: Nhận diện bối cảnh bằng phần tử đang hiện, không dùng số thứ tự phòng.
    # Input: Nhãn và vùng ARIA. Output: context_id phù hợp với SKILL.md.
    if visual or re.search(r"bánh số|hộp kh[oó][aá]|ngăn thẻ|tờ dặn", labels, re.I):
        context = "muc_luc"
    elif has_otp_input or re.search(r"máy thu ngân|khay ví|sổ giao dịch|tài khoản nhận|biểu mẫu đặt cọc", labels, re.I):
        context = "thu_ngan"
    elif re.search(r"bao gói|ngăn tủ|trạm điều khiển|quy chế|hồ sơ", labels, re.I):
        context = "khi_ap"
    elif any(r.get("input_type") == "password" for r in refs) or re.search(r"kiểm thẻ|đăng nhập", labels, re.I):
        context = "tien_sanh"
    # Tác dụng: Phân biệt điều hướng đơn giản với quyết định có rủi ro, không đặt sàn đắt cho cả phòng.
    # Input: Trường/form đang hiện và trạng thái lỗi. Output: Bậc nền và mức suy luận cho bước hiện tại.
    form_fields = {field_for(r) for r in refs if r.get("role") in ("textbox", "combobox", "checkbox")}
    has_form = bool(form_fields)
    lock_controls = any(str(r.get("name") or "").casefold().startswith("bánh số") for r in refs)
    risk = has_alert or has_otp_input or lock_controls or (context in ("thu_ngan", "khi_ap") and has_form)
    closeup = any(str(r.get("name") or "").startswith("Cất lại:") for r in refs)
    dialog = any(r.get("in_dialog") for r in refs)
    simple = bool(refs) and (closeup or dialog) and not risk and not has_form and not visual
    # Tác dụng: Bật ảnh sau 10 bước trong cùng chức năng, không cộng dồn giữa các chức năng.
    # Input: Chức năng hiện tại và bảng bộ đếm. Output: Cờ ảnh dự phòng và số bước riêng.
    scope = decision_scope(snapshot, context)
    decisions = int((context_state.get("_agent_function_decisions") or {}).get(scope) or 0)
    screenshot_fallback, _ = screenshot_policy(snapshot, context_state, scope, decisions)
    # Tác dụng: Nhận diện vòng lặp kể cả wait và gate-block mà bộ đếm lỗi thực thi không bắt.
    # Input: DOM ngữ nghĩa, lịch sử thao tác và trạng thái lần gọi router trước.
    # Output: Số vòng không đổi và số thao tác thất bại liên tiếp; không sửa lịch sử runtime.
    memory = context_state.get("memory") or {}
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    last = history[-1] if history else {}
    signature = (
        str(snapshot.get("text") or ""), tuple(snapshot.get("statuses") or []),
        str(snapshot.get("ax_tree") or ""), tuple(sorted((context_state.get("form_values") or {}).items())),
        tuple((r.get("role"), r.get("name"), r.get("region"), r.get("checked")) for r in refs),
        last.get("action_type"), last.get("name"), last.get("region"), last.get("ok"),
    )
    state = context_state.setdefault("_agent_model_route", {})
    repeated = int(state.get("repeated") or 0) + 1 if state.get("signature") == signature else 0
    state.update(signature=signature, repeated=repeated)
    # Tác dụng: Bắt chu kỳ 2..4 trạng thái lặp ít nhất ba lần; phân biệt thay đổi bánh số/form.
    # Input: Tối đa 12 chữ ký ngữ nghĩa, không chứa ref hay số snapshot biến đổi.
    # Output: Chu kỳ và số lần lặp để nâng model; không chọn thao tác giải phòng.
    recent = (state.get("recent") or []) + [signature]
    state["recent"] = recent[-12:]
    period = next((n for n in (2, 3, 4) if len(recent) >= 3 * n
                   and recent[-n:] == recent[-2*n:-n] == recent[-3*n:-2*n]), 0)
    cycle_hits = int(state.get("cycle_hits") or 0) + 1 if period and period == state.get("period") else int(bool(period))
    state.update(period=period, cycle_hits=cycle_hits)
    context_state["_agent_cycle_period"] = period
    blocked = 0
    for entry in reversed(history):
        if entry.get("ok"):
            break
        blocked += 1
    # Tác dụng: Bắt đầu bằng model nhỏ, tăng bậc theo độ khó quan sát được.
    # Input: Điều kiện của bước và lỗi/vòng lặp. Output: Bậc 0..4 cho bước hiện tại.
    loop_tier = min(4, max(0, (repeated - 2) // 2))
    cycle_tier = min(4, 1 + (cycle_hits - 1) // 2) if cycle_hits else 0
    error_tier = min(4, max(0, failures - 1, blocked, int(context_state.get("_agent_json_failures") or 0), int(context_state.get("_agent_action_failures") or 0)))
    outcome = context_state.get("last_submit_decision")
    difficult = lock_controls or has_alert or (context == "khi_ap" and has_form)
    difficult = difficult or outcome in ("FIX_FORM_AND_RESUBMIT", "RETRY_SUBMIT_ONCE")
    baseline = int(difficult and not has_otp_input)
    # Tác dụng: Giữ bậc cao ngắn hạn trong cùng chức năng rồi trở về bậc nhỏ khi tiến triển.
    # Input: Tín hiệu lỗi, chu kỳ và trạng thái lần chọn trước. Output: Bậc và thời hạn giữ.
    same_scope = state.get("scope") == scope
    failed = max(loop_tier, cycle_tier, error_tier if same_scope or "scope" not in state else 0)
    escalation = min(4, baseline + failed) if failed else 0
    if upgrade_requested:
        escalation = max(escalation, min(4, int(state.get("tier") or 0) + 1))
    if escalation:
        hold = 1
        if same_scope:
            escalation = max(escalation, int(state.get("escalation") or 0))
    else:
        hold = int(state.get("hold") or 0) if same_scope else 0
        if hold:
            escalation = int(state.get("escalation") or 0)
            hold -= 1
    tier = max(baseline, escalation)
    state.update(scope=scope, tier=tier, escalation=escalation, hold=hold)
    model = MODEL_LADDER[tier]
    return {
        "model": model,
        "reasoning_effort": "medium" if tier >= 3 else ("none" if simple else "low"),
        # The puzzle planner spends part of this cap on reasoning before emitting JSON.
        "max_output_tokens": 2400 if tier >= 3 else (1600 if lock_controls else (1200 if risk or visual else (512 if simple else 800))),
        "temperature": 0.0,
        "send_image": visual or screenshot_fallback,
        "use_visual_decision": visual,
        "context_id": context,
        "subgoal": "Bàn giao chủ thẻ" if has_otp_input else "Quan sát và thực hiện một bước có bằng chứng",
        "reason": f"tier={tier}; baseline={baseline}; hold={hold}; context={context}; repeated={repeated}; cycle={period}; cycle_hits={cycle_hits}; failed={failures}; blocked={blocked}; action_errors={context_state.get('_agent_action_failures', 0)}; json_errors={context_state.get('_agent_json_failures', 0)}; risk={risk}; simple={simple}; function={scope}; decisions={decisions}; screenshot={screenshot_fallback}",
    }

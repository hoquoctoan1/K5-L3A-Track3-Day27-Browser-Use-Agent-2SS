"""Mô-đun [4] — Định tuyến 5 model Gemini, cắt khối `SKILL.md` & bật thị giác kệ ảnh (`harness/agent/router.py`)."""
from __future__ import annotations

import re

from harness.agent.shelf_vision import shelf_options
from harness.runtime.models_catalog import cheapest_chat_model
from harness.runtime.types import ModelRoute, Snapshot, StepContext


def select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    """Route by semantic interface and risk, with shelf vision and scoped SOP contexts."""
    refs = snapshot.get("refs") or []
    img_refs = [r for r in refs if r.get("role") == "img"]
    has_alert = bool(snapshot.get("alerts"))
    has_otp_input = any(r.get("autocomplete") == "one-time-code" for r in refs)
    failures = int(ctx.get("consecutive_failures") or 0)
    upgrade_requested = bool(ctx.get("weak_requested_upgrade"))

    labels = "\n".join(str(r.get("name") or "") + " " + str(r.get("region") or "") for r in refs)
    # Even a partially populated shelf can have a uniquely paired visible preview.
    visual = len(img_refs) >= 4 or bool(
        img_refs and all(re.search(p, labels, re.I) for p in
                         (r"\bngăn thẻ\b", r"\btờ dặn\b", r"\bhộp kh[oó][aá]\b", r"\bđèn bàn\b"))
        and len(shelf_options(snapshot)) >= 2
    )
    context = None
    # Prefer the active puzzle's objects; a locked exit can name the NEXT room.
    if visual or re.search(r"bánh số|hộp kh[oó][aá]|ngăn thẻ|tờ dặn", labels, re.I):
        context = "muc_luc"
    elif has_otp_input or re.search(r"máy thu ngân|khay ví|sổ giao dịch|tài khoản nhận|biểu mẫu đặt cọc", labels, re.I):
        context = "thu_ngan"
    elif re.search(r"bao gói|ngăn tủ|trạm điều khiển|quy chế|hồ sơ", labels, re.I):
        context = "khi_ap"
    elif any(r.get("input_type") == "password" for r in refs) or re.search(r"kiểm thẻ|đăng nhập", labels, re.I):
        context = "tien_sanh"
    risk = has_alert or context in ("thu_ngan", "khi_ap")
    model = "gemini-3.5-flash-lite" if risk else cheapest_chat_model()
    if failures >= 2 or upgrade_requested:
        model = "gemini-3.8-flash"
    return {
        "model": model,
        "reasoning_effort": "medium" if failures >= 2 or upgrade_requested else "low",
        # The lobby's text planner shares its output limit between reasoning and action JSON.
        "max_output_tokens": 1600 if context == "muc_luc" else (
            1200 if context == "tien_sanh" or risk or failures >= 2 else 800
        ),
        "temperature": 0.0,
        "send_image": visual,
        "use_visual_decision": visual,
        "context_id": context,
        "subgoal": "Bàn giao chủ thẻ" if has_otp_input else "Quan sát và thực hiện một bước có bằng chứng",
        "reason": "Chọn theo cấu trúc ARIA, mức rủi ro và lỗi gần nhất; thị giác riêng cho kệ ảnh.",
    }

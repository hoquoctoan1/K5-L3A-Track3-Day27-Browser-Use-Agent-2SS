"""Kiểm hợp đồng hành động và điều kiện công cụ, không chọn hành động thay AI."""
from __future__ import annotations
import re
from typing import Any, Mapping

ACTION_TYPES = frozenset({
    "click_ref", "fill_ref", "select_ref", "check_ref", "navigate", "visual_triage_shelf",
    "set_lock_wheels", "request_handoff", "handoff", "wait", "done",
})

# Tác dụng: Từ chối hành động sai trường hoặc công cụ chưa đủ điều kiện quan sát.
# Input: Phản hồi model, snapshot và route. Output: Lý do lỗi hoặc chuỗi rỗng khi hợp lệ.
def action_error(action: Any, snapshot: Mapping[str, Any], route: Mapping[str, Any]) -> str:
    if not isinstance(action, Mapping) or not isinstance(action.get("type"), str) or action["type"] not in ACTION_TYPES:
        return "Cần đúng một JSON với type thuộc giao thức hành động."
    kind = action["type"]
    refs = snapshot.get("refs") or []
    # Tác dụng: Chỉ bàn giao tại input OTP thật, không dùng người để giải câu đố.
    # Input: Hành động handoff và refs hiện tại. Output: Lỗi nếu sai thời điểm hoặc sai đích.
    if kind in ("request_handoff", "handoff"):
        otp = [r for r in refs if r.get("autocomplete") == "one-time-code"]
        if not otp or not any(r.get("ref") == action.get("ref") for r in otp):
            return "Handoff is only allowed for the current one-time-code input. Puzzle clues and lock codes must be investigated by the agent; choose another evidence-gathering action."
    # Tác dụng: Kiểm ref hiện tại và giá trị bắt buộc. Input: Hành động DOM. Output: Lỗi nếu thiếu/sai.
    if kind in ("click_ref", "fill_ref", "select_ref", "check_ref"):
        ref = action.get("ref")
        if not isinstance(ref, str) or not ref.strip():
            return "Hành động tương tác phải có ref từ snapshot hiện tại."
        if not any(r.get("ref") == ref for r in refs):
            return "Ref không còn trong snapshot; chọn lại ref hiện tại, không dùng ref cũ."
        if kind in ("fill_ref", "select_ref") and not isinstance(action.get("value"), str):
            return "Hành động điền/chọn phải có value kiểu chuỗi."
    if kind == "navigate" and (not isinstance(action.get("url"), str) or not action["url"].strip()):
        return "Điều hướng phải có url không rỗng; URL vẫn phải qua cổng an ninh."
    if kind == "set_lock_wheels" and (isinstance(action.get("code"), bool) or not re.fullmatch(r"[0-9]{3}", str(action.get("code", "")))):
        return "set_lock_wheels cần code gồm đúng ba chữ số suy ra từ bằng chứng."
    # Tác dụng: Không cho công cụ kệ ảnh chạy với ảnh rỗng hoặc phía sau lớp che.
    # Input: Cờ route và sáu ảnh ARIA có nguồn tải. Output: Lý do để model tự chọn thao tác chuẩn bị.
    if kind == "visual_triage_shelf":
        images = [r for r in refs if r.get("role") == "img"
                  and re.search(r"vị trí \d$", str(r.get("name") or ""), re.I)]
        positions = {str(r["name"])[-1] for r in images}
        covered = any(r.get("in_dialog") or str(r.get("name") or "").startswith("Cất lại:") for r in refs)
        # Tác dụng: Xác nhận toàn bộ ảnh mà runtime sẽ đọc, kể cả phần tử dư hoặc chưa hiện.
        # Input: Danh sách ảnh khớp bộ chọn runtime. Output: Cờ sáu vị trí duy nhất, có nguồn và hiển thị.
        ready = (
            len(images) == 6 and positions == set("123456")
            and all(r.get("src") and float(r.get("opacity", 1.0)) >= 0.05 for r in images)
        )
        if not route.get("use_visual_decision") or not ready or covered:
            return "Chưa thể dùng visual_triage_shelf: cần thấy đủ sáu ảnh kệ, không có lớp che và công cụ được route cho phép. Quan sát DOM và tự chọn thao tác hiển thị kệ trước; không gọi lại công cụ lúc thiếu ảnh."
    return ""

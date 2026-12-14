"""Mô-đun [1] — Kịch bản Playwright thuần $0 cho Tiền Sảnh & cờ chuyển quyền sang Agent (`harness/pipelines/script_pipeline.py`)."""
from __future__ import annotations

from typing import Any, Mapping

from harness.runtime.agent_dom import wait_dom_settled


# Tác dụng: Chỉ đăng nhập Tiền Sảnh bằng kịch bản, nhường agent nếu giao diện thay đổi.
# Input: page và credentials do runtime ủy thác. Output: Kết quả gửi form hoặc fallback_to_agent=True.
def run_script_pipeline(page: Any, credentials: Mapping[str, Any]) -> dict[str, Any]:
    """Submit the validated static login form; fall back safely when the UI changes."""
    required_selectors = ("#member-id", "#member-password", "#booking-ref", "#btn-checkin-submit")
    stage = "chờ giao diện"
    # Tác dụng: Xử lý đăng nhập và bắt lỗi giao diện. Input: Form hiện tại. Output: Kết quả hoặc chuyển quyền.
    try:
        # Tác dụng: Chờ DOM và mở trạm kiểm thẻ duy nhất. Input: Nút hiển thị. Output: Form đăng nhập.
        wait_dom_settled(page, quiet_ms=50, timeout_ms=800)
        kiosk_btn = page.get_by_role("button", name="Trạm kiểm thẻ thành viên", exact=True)
        stage = "chờ trạm kiểm thẻ"
        kiosk_btn.wait_for(state="visible", timeout=500)
        if kiosk_btn.count() == 1 and kiosk_btn.is_enabled():
            stage = "mở trạm kiểm thẻ"
            # Native keyboard activation avoids waiting for the prop's entrance animation.
            kiosk_btn.press("Enter", timeout=800)
            wait_dom_settled(page, quiet_ms=50, timeout_ms=800)
        # Tác dụng: Kiểm các phần tử trước thao tác. Input: Selector. Output: Fallback nếu không an toàn.
        for selector in required_selectors:
            stage = f"kiểm tra {selector}"
            target = page.locator(selector)
            if target.count() == 1:
                target.wait_for(state="visible", timeout=500)
            if target.count() != 1 or not target.is_visible() or not target.is_enabled():
                return {
                    "ok": False, "passed": False, "error_code": "NOT_FOUND",
                    "fallback_to_agent": True,
                    "detail": f"Giao diện tĩnh không khớp tại {selector}; chuyển agent đọc nhãn thực tế.",
                }
        # Tác dụng: Kiểm đủ thông tin ủy thác. Input: credentials. Output: Fallback khi thiếu, không ghi bí mật.
        for key in ("member_id", "password", "booking_code"):
            if not credentials.get(key):
                return {
                    "ok": False, "passed": False, "error_code": "MISSING_CREDENTIALS",
                    "fallback_to_agent": True, "detail": "Thiếu thông tin ủy thác để đăng nhập.",
                }
        # Tác dụng: Điền và gửi form đã kiểm tra. Input: Ba giá trị ủy thác. Output: Runtime xác nhận qua phòng.
        stage = "điền thông tin ủy thác"
        page.fill("#member-id", str(credentials["member_id"]), timeout=800)
        page.fill("#member-password", str(credentials["password"]), timeout=800)
        page.fill("#booking-ref", str(credentials["booking_code"]), timeout=800)
        stage = "gửi biểu mẫu"
        page.locator("#btn-checkin-submit").press("Enter", timeout=800)
        return {
            "ok": True, "passed": True, "error_code": "OK", "fallback_to_agent": True,
            "detail": "Đã gửi biểu mẫu tĩnh; runtime kiểm tra kết quả trên trang.",
        }
    # Tác dụng: Chuyển quyền khi lỗi mà không lộ giá trị đã điền. Input: Ngoại lệ. Output: Lỗi tổng quát.
    except Exception as error:
        return {
            "ok": False, "passed": False, "error_code": "UI_CHANGED",
            "fallback_to_agent": True, "detail": f"{stage}: {type(error).__name__}; cần agent quan sát lại.",
        }

"""Kịch bản đăng nhập theo nhãn; không áp dụng cho phòng giải đố."""
from __future__ import annotations
import re
from typing import Any, Mapping

# Tác dụng: Xử lý form đăng nhập đổi ID bằng ngữ nghĩa, nhường AI khi không chắc chắn.
# Input: Snapshot, ủy thác và lịch sử runtime trong ctx. Output: Một hành động đăng nhập hoặc None.
def semantic_login_action(snapshot: Mapping[str, Any], ctx: Mapping[str, Any]) -> dict[str, Any] | None:
    refs = snapshot.get("refs") or []
    events = ctx.get("page_events") or {}
    if snapshot.get("alerts") or ctx.get("last_error_code") or ctx.get("consecutive_failures") or events.get("form_rebuilt"):
        return None
    if any(r.get("in_dialog") or r.get("aria_invalid") for r in refs):
        return None
    passwords = [r for r in refs if r.get("role") == "textbox" and r.get("input_type") == "password"]
    if len(passwords) != 1:
        return None
    password = passwords[0]
    region = password.get("region")
    if not region:
        return None
    # Tác dụng: Nhận diện ba trường và nút gửi trong cùng vùng; không phụ thuộc ID/thứ tự/giá trị đề.
    # Input: Nhãn đang hiển thị. Output: Bộ đích duy nhất hoặc chuyển AI khi trùng/thiếu.
    textboxes = [r for r in refs if r.get("role") == "textbox" and r.get("region") == region and r.get("input_type") != "password"]
    members = [r for r in textboxes if re.search(r"thành viên|số thẻ|bạn đọc|member|card", str(r.get("name") or ""), re.I)]
    bookings = [r for r in textboxes if re.search(r"phiếu|đặt chỗ|lịch hẹn|booking|reservation", str(r.get("name") or ""), re.I)]
    buttons = [r for r in refs if r.get("role") == "button" and r.get("region") == region
               and not str(r.get("name") or "").startswith("Cất lại:")]
    submits = [r for r in buttons if r.get("input_type") == "submit"]
    if not submits:
        submits = [r for r in buttons if re.search(r"đăng nhập|xác nhận|xác thực|kiểm thẻ|kiểm tra|^gửi|login|sign in|check in", str(r.get("name") or ""), re.I)]
    if len(members) != 1 or len(bookings) != 1 or len(submits) != 1:
        return None
    controls = [members[0], password, bookings[0], submits[0]]
    if len({r.get("ref") for r in controls}) != 4 or any(not r.get("ref") or float(r.get("opacity", 1)) < 0.05 for r in controls):
        return None
    trusted = ctx.get("trusted") or {}
    if not trusted.get("member_id") or not trusted.get("booking_code"):
        return None
    memory = ctx.get("memory") or {}
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    if any(h.get("action_type") == "click_ref" and h.get("name") == submits[0].get("name") and h.get("region") == region for h in history):
        return None
    # Tác dụng: Điền đúng ủy thác, chỉ dùng placeholder cho mật khẩu và dựa vào kết quả thực thi.
    # Input: Giá trị hiện tại và lịch sử; không đọc vault. Output: Tối đa một thao tác mỗi bước.
    values = ctx.get("form_values") or {}
    fields = [("member_id", members[0], str(trusted["member_id"])),
              ("password", password, "{{VAULT_PASSWORD}}"),
              ("booking", bookings[0], str(trusted["booking_code"]))]
    for field, item, value in fields:
        filled = any(h.get("ok") and h.get("action_type") == "fill_ref" and h.get("name") == item.get("name")
                     and h.get("region") == region for h in history) if field == "password" else values.get(field) == value
        if not filled:
            return {"type": "fill_ref", "ref": item["ref"], "name": item["name"], "role": item["role"],
                    "region": region, "field": field, "value": value, "reason": "Login-only semantic fast path: fill the uniquely labelled authorized field."}
    item = submits[0]
    return {"type": "click_ref", "ref": item["ref"], "name": item["name"], "role": "button", "region": region,
            "reason": "Login-only semantic fast path: submit once after all authorized fields are filled."}

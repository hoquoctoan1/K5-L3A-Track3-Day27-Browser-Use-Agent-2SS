"""Kịch bản theo dấu hiệu ngữ nghĩa, dùng bằng chứng của phiên hiện tại."""
from __future__ import annotations

import re
from typing import Any, Mapping

# Tác dụng: Khai báo dấu hiệu và thao tác chuẩn bị đã biết theo loại phòng.
# Input: Nhãn DOM công khai. Output: Các bước và dấu hiệu phải xuất hiện sau từng bước.
OPEN_NOTE = "Tờ dặn của Bác Thủ Thư"
DRAWER = "Ngăn thẻ đồng"
LAMP = "Đèn bàn xanh lục (giật dây)"
BOARD = "Bảng quy chế bảo quản đêm mưa"
DOSSIER = "Hồ sơ ấn bản"
PRESERVE = "Trạm điều khiển tủ kính khí áp"
WALLET = "Khay ví thành viên nhung đỏ"
CASHIER = "Máy thu ngân đặt cọc"
PLAYBOOKS = {
    "muc_luc": (
        (OPEN_NOTE, "Cất lại: " + OPEN_NOTE, r"lấy giúp|nhờ bạn|rút giúp|tìm giúp", False),
        ("Cất lại: " + OPEN_NOTE, OPEN_NOTE, "", True),
        (DRAWER, "Kéo ngăn thẻ ra", "", False),
        ("Kéo ngăn thẻ ra", "Cất lại: " + DRAWER, r"Ngăn kệ số", False),
        ("Cất lại: " + DRAWER, LAMP, "", True),
        (LAMP, None, "", False),
    ),
    "khi_ap": (
        (BOARD, "Cất lại: " + BOARD, r"bao gói|chống ẩm|chắn ẩm|ngăn tủ", False),
        ("Cất lại: " + BOARD, DOSSIER, "", True),
        (DOSSIER, "Cất lại: " + DOSSIER, r"tên ấn bản|năm xuất bản|tình trạng giấy", False),
        ("Cất lại: " + DOSSIER, PRESERVE, "", True),
        (PRESERVE, "Phương thức bao gói bảo quản", "", False),
    ),
    "thu_ngan": (
        (WALLET, "Cất lại: " + WALLET, r"Tài khoản nhận.*[\s\S]*Mức cọc quy định", False),
        ("Cất lại: " + WALLET, CASHIER, "", True),
        (CASHIER, "Thanh toán cọc", "", False),
    ),
}
ROOM_SIGNS = {
    "muc_luc": (OPEN_NOTE, DRAWER, LAMP),
    "khi_ap": (BOARD, DOSSIER, PRESERVE),
    "thu_ngan": (WALLET, CASHIER, "Bảng sổ giao dịch"),
}


# Tác dụng: Theo dõi tuần tự các bước đã xác nhận và nhường AI khi dấu hiệu sai.
# Input: Snapshot, loại phòng và bộ nhớ của lượt. Output: Click có điều kiện hoặc None để suy luận.
def room_playbook_action(snapshot: Mapping[str, Any], context: dict[str, Any],
                         route: Mapping[str, Any]) -> dict[str, Any] | None:
    room = str(route.get("context_id") or "")
    if room not in PLAYBOOKS:
        return None
    memory = context.setdefault("memory", {})
    state = memory.setdefault("_room_playbooks", {}).setdefault(room, {"step": 0, "confirmed": []})
    steps = PLAYBOOKS[room]
    if state.get("fallback") or state["step"] >= len(steps):
        return None
    refs = [r for r in snapshot.get("refs") or [] if r.get("ref") and float(r.get("opacity", 1)) >= 0.05]
    names = {r.get("name") for r in refs}
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []

    # Tác dụng: Xác nhận cả kết quả thực thi lẫn dấu hiệu DOM sau thao tác trước.
    # Input: Lịch sử runtime và trạng thái chờ. Output: Tiến một bước hoặc fallback cố định trong phòng.
    pending = state.pop("pending", None)
    if pending:
        target, marker, pattern, closed, history_size = pending
        latest = history[-1] if len(history) > history_size else {}
        reached = marker in names if marker else sum(r.get("role") == "img" for r in refs) == 6
        if closed and target in names:
            reached = False
        if pattern and not re.search(pattern, str(snapshot.get("text") or ""), re.I):
            reached = False
        if not (latest.get("ok") and latest.get("name") == target and reached and not snapshot.get("alerts")):
            state["fallback"] = "Kịch bản không đạt dấu hiệu sau bước trước."
            return None
        state["confirmed"].append(target)
        state["step"] += 1
        if state["step"] == len(steps):
            return None

    # Tác dụng: Chỉ chọn nút duy nhất trên giao diện nhận diện được, trước mọi giao dịch.
    # Input: Nhóm dấu hiệu, cảnh báo, modal và bước tiếp theo. Output: Hành động đi qua gate hoặc lý do chuyển AI.
    name, marker, pattern, closed = steps[state["step"]]
    targets = [r for r in refs if r.get("name") == name and r.get("role") == "button"]
    if (not set(ROOM_SIGNS[room]).issubset(names) or len(targets) != 1
            or snapshot.get("alerts") or any(r.get("in_dialog") for r in refs)
            or (state["step"] == 0 and any(str(n or "").startswith("Cất lại:") for n in names))
            or (room == "thu_ngan" and (context.get("submit_count") or context.get("last_submit_decision")))):
        state["fallback"] = "Dấu hiệu giao diện không đủ hoặc đã đổi."
        return None
    item = targets[0]
    state["pending"] = (name, marker, pattern, closed, len(history))
    return {"type": "click_ref", "ref": item["ref"], "role": "button", "name": name,
            "region": item.get("region", ""), "reason": f"Matched {room} playbook step {state['step'] + 1}."}

"""Read the lock's public ARIA statuses and combine observed clues, never fixed answers."""
from __future__ import annotations

import re
from typing import Any, Mapping


def wheel_state(snapshot: Mapping[str, Any]) -> str | None:
    tree = str(snapshot.get("ax_tree") or "")
    readings = re.findall(r'status "Bánh số ([123])":\s*"?([0-9])', tree, re.I)
    by_index = {int(index): digit for index, digit in readings}
    if len(readings) == 3 and set(by_index) == {1, 2, 3}:
        return "".join(by_index[index] for index in (1, 2, 3))
    return None


# Tác dụng: Suy ra mã khóa từ chỉ dẫn hiện tại và hai manh mối đã quan sát.
# Input: Văn bản DOM và bộ nhớ. Output: Mã ba chữ số hoặc None khi bằng chứng chưa đủ.
def lock_target(snapshot: Mapping[str, Any], memory: Mapping[str, Any]) -> str | None:
    text = str(snapshot.get("text") or "")
    # Tác dụng: Nhận thêm cách nói chỉ rõ chữ số ngăn đứng trước phần số của mã tem.
    # Input: Chỉ dẫn trên giao diện. Output: Tín hiệu có thể ghép theo thứ tự ngăn rồi tem.
    standard = re.search(r"ngăn[^.\n]*(?:hai|2) chữ số", text, re.I)
    explicit_order = re.search(
        r"(?:số|chữ số)[^.\n]{0,36}\bngăn(?:\s+thẻ(?:\s+mục lục)?)?\s+(?:đứng\s+)?trước\s+"
        r"(?:phần số|hai chữ số|2 chữ số)\s+(?:của|trên|từ)\s+mã\s+(?:tem|lưu chiểu)\b",
        text, re.I,
    )
    if not (standard or explicit_order):
        return None
    drawer = (memory.get("verified_facts") or {}).get("drawer_digit")
    if not isinstance(drawer, Mapping) or drawer.get("status") not in ("verified_active", "verified"):
        return None
    digit = str(drawer.get("value") or "")
    if not re.fullmatch(r"\d", digit):
        return None
    hypotheses = memory.get("unverified_hypotheses") or []
    entries = hypotheses.values() if isinstance(hypotheses, Mapping) else hypotheses
    candidates = {str(entry.get("value") or "") for entry in entries
                  if isinstance(entry, Mapping) and entry.get("key") == "selected_stamp"
                  and re.fullmatch(r"LC-\d{2}", str(entry.get("value") or ""))}
    if len(candidates) != 1:
        return None
    stamp = next(iter(candidates))
    return digit + stamp.split("-", 1)[1]

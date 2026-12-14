"""Read the lock's public ARIA statuses and combine observed clues, never fixed answers."""
from __future__ import annotations

import re
from typing import Any, Mapping


def wheel_state(snapshot: Mapping[str, Any]) -> str | None:
    tree = str(snapshot.get("ax_tree") or "")
    readings = re.findall(
        r'^[ \t]*(?:-[ \t]+)?status[ \t]+"Bánh số (?:thứ )?([123])"[ \t]*[:：][ \t]*(?:"([0-9])"|([0-9]))[ \t]*$',
        tree,
        re.I | re.M,
    )
    readings = [(index, quoted or plain) for index, quoted, plain in readings]
    by_index = {int(index): digit for index, digit in readings}
    if len(readings) == 3 and set(by_index) == {1, 2, 3}:
        return "".join(by_index[index] for index in (1, 2, 3))
    return None


def lock_target(snapshot: Mapping[str, Any], memory: Mapping[str, Any]) -> str | None:
    # Only interpret this combination when the current instruction describes it.
    text = " ".join(str(snapshot.get("text") or "").split())
    # The instruction must connect the drawer, two digits and the visible stamp in that order.
    # Accept equivalent wrapping and phrasing, but never infer a reversed or unspecified order.
    rule = re.search(
        r"\bngăn\b[^.!?]{0,110}?(?:hai|2)\s+(?:chữ\s+)?số[^.!?]{0,75}?(?:mã|tem)\b",
        text, re.I,
    )
    if not rule or re.search(r"(?:đứng|đặt|xếp)\s+sau|từ\s+phải\s+sang\s+trái", rule.group(), re.I):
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

"""Read the lock's public ARIA statuses and combine observed clues, never fixed answers."""
from __future__ import annotations

import re
from unicodedata import normalize
from typing import Any, Mapping


def catalog_label(value: Any) -> str:
    """Compare visible labels canonically without changing the browser's raw refs."""
    return " ".join(normalize("NFC", str(value or "")).split())


def is_unlock(value: Any) -> bool:
    return bool(re.match(r"^Mở chốt\b", catalog_label(value), re.I))


def wheel_state(snapshot: Mapping[str, Any]) -> str | None:
    # Canonicalize each ARIA line independently; preserve status boundaries and duplicates.
    tree = normalize("NFC", str(snapshot.get("ax_tree") or ""))
    tree = "\n".join(" ".join(line.split()) for line in tree.splitlines())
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


def _ordered_rule(text: str) -> bool:
    """Require a positive drawer-first formula, not just two co-occurring clues."""
    text = " ".join(normalize("NFC", text).casefold().split())
    drawer = r"\bngăn\b(?: (?:thẻ|kệ|tủ))?(?: mục lục)?"
    digits = r"(?:hai|2) (?:chữ )?số\b"
    stamp = r"(?:mã(?: tem| lưu chiểu)?|tem)\b"
    pair = (rf"(?:{digits}(?: cuối(?: cùng)?)? (?:in trên |lấy từ |trên |trong |của |ở )?{stamp}"
            rf"|(?:mã tem|mã lưu chiểu|tem)\b[ :,(]*(?:(?:gồm|có|là) )?{digits})")
    # Reject contrary instructions even when they appear after a plausible formula.
    if re.search(
        rf"{drawer} (?:đứng |nằm |ở |đặt |xếp |là )?(?:sau\b|cuối\b|vị trí cuối)"
        rf"|{pair} (?:đứng |nằm |ở |đặt |xếp )?(?:trước|đầu)\b"
        rf"|{pair} *(?:,|;)? (?:rồi|tiếp theo|sau đó)[^.!?]{{0,20}}{drawer}"
        r"|từ phải (?:sang|qua) trái|đảo (?:ngược|thứ tự)|đổi thứ tự"
        r"|\b(?:đừng|không|chưa|cấm)\b[^.!?]{0,60}(?:ngăn|thứ tự|ghép|đặt|mã tem)"
        rf"|{pair}\s*\?", text,
    ):
        return False
    direct = (r"(?:đứng |nằm |ở |đặt |xếp )?(?:trước|đầu(?: tiên)?|vị trí đầu)\b[.,;: ]*"
              r"(?:(?:rồi|sau đó|tiếp theo|theo sau|kế tiếp|và) )?(?:(?:là|đến|tới) )?"
              r"|(?:rồi|sau đó|tiếp theo|theo sau|kế tiếp)[, :]+(?:(?:là|đến|tới) )?"
              r"|ghép (?:với|cùng) |\+ *|→ *|-> *")
    formula = (r"(?:tổ hợp|kết hợp|ghép|theo thứ tự|lần lượt|từ trái sang phải|mã (?:gồm|là))"
               r"[: ]+(?:chữ )?(?:số )?(?:của )?")
    return bool(re.search(rf"{drawer}[ .,;:]*(?:{direct}){pair}", text)
                or re.search(rf"{formula}{drawer} *(?:và|với|,|;|–|—|-) +{pair}", text))


def _stamp_candidates(memory: Mapping[str, Any]) -> set[str]:
    hypotheses = memory.get("unverified_hypotheses") or []
    entries = hypotheses.values() if isinstance(hypotheses, Mapping) else hypotheses
    return {str(entry.get("value") or "") for entry in entries
            if isinstance(entry, Mapping) and entry.get("key") == "selected_stamp"
            and re.fullmatch(r"LC-\d{2}", str(entry.get("value") or ""))}


def held_conflict(snapshot: Mapping[str, Any], memory: Mapping[str, Any]) -> bool:
    """A visible held-edition statement can veto, never supply, the preview's stamp."""
    candidates = _stamp_candidates(memory)
    if len(candidates) != 1:
        return False
    for source in [snapshot.get("text"), *(snapshot.get("statuses") or [])]:
        for line in normalize("NFC", str(source or "")).splitlines():
            held = re.fullmatch(r"(?:Thẻ kho xác nhận *[—–:-] *)?Ấn bản đang cầm *[:：] *(LC-[0-9]{2})[.!]?",
                                " ".join(line.split()), re.I)
            if held and held[1].upper() not in candidates:
                return True
    return False


def lock_target(snapshot: Mapping[str, Any], memory: Mapping[str, Any]) -> str | None:
    if not _ordered_rule(str(snapshot.get("text") or "")):
        return None
    drawer = (memory.get("verified_facts") or {}).get("drawer_digit")
    if not isinstance(drawer, Mapping) or drawer.get("status") not in ("verified_active", "verified"):
        return None
    digit = str(drawer.get("value") or "")
    if not re.fullmatch(r"\d", digit):
        return None
    candidates = _stamp_candidates(memory)
    if len(candidates) != 1 or held_conflict(snapshot, memory):
        return None
    stamp = next(iter(candidates))
    # The live planner records cover verification. ScriptedLM has no vision state.
    if "_catalog_vision" in memory:
        vision = memory["_catalog_vision"]
        if (not isinstance(vision, Mapping) or not vision.get("verified_slot") or vision.get("pending_slot")
                or not vision.get("note") or vision["note"] != memory.get("_catalog_note")
                or vision.get("verified_stamp") != stamp):
            return None
    return digit + stamp.split("-", 1)[1]

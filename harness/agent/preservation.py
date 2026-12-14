"""Open the preservation references; leave every rules decision to the model."""
from __future__ import annotations

from typing import Any, Mapping

from harness.runtime.types import Snapshot, StepContext


DOCUMENTS = ("Bảng quy chế bảo quản đêm mưa", "Hồ sơ ấn bản")
STATION = "Trạm điều khiển tủ kính khí áp"
NOTE_LIMIT = 520  # LiveLLMPlanner records at most this many characters per visible close-up.


def prepare_preservation(snapshot: Snapshot, ctx: StepContext) -> dict[str, Any] | None:
    """Take one visible navigation step, never select values or confirm a form."""
    refs = snapshot.get("refs") or []
    if ctx.get("consecutive_failures") or snapshot.get("alerts") or not refs or any(
        r.get("role") != "button" or r.get("in_dialog") or not r.get("ref")
        or r.get("href") or r.get("disabled") or r.get("opacity", 1) < 0.2 for r in refs
    ):
        return None

    controls: dict[str, Mapping[str, Any]] = {}
    for label in (*DOCUMENTS, STATION):
        matches = [r for r in refs if r.get("name") == label]
        if len(matches) != 1 or matches[0].get("region") != "Căn phòng":
            return None
        controls[label] = matches[0]

    memory = ctx.get("memory", {})
    history = memory.get("tried_actions_log") or (memory.get("progress_log") or {}).get("tried_actions_log") or []
    completed = {h.get("name") for h in history if h.get("ok") and h.get("action_type") == "click_ref"
                 and h.get("region") in (*DOCUMENTS, "Căn phòng")}
    if STATION in completed:
        return None  # Let the planner own any revisits after the first inspection.

    closes = [r for r in refs if str(r.get("name") or "").startswith("Cất lại:")]
    if closes:
        # The runtime records visible close-up text in the room context before this hook runs.
        if len(closes) != 1:
            return None
        item = closes[0]
        if item.get("region") not in DOCUMENTS or item.get("name") != "Cất lại: " + item["region"]:
            return None
        text = str(snapshot.get("text") or "").strip()
        body = text.partition("Cất lại")[2].strip()
        if snapshot.get("busy") or snapshot.get("pending_fetch") or len(body.splitlines()) < 2:
            return {"type": "wait", "reason": "Đợi nội dung tài liệu hiển thị đầy đủ."}
        if isinstance(memory, dict) and len(text) > NOTE_LIMIT:
            memory.setdefault("_preservation_tails", {})[item["region"]] = {
                "role": item["role"], "source": snapshot.get("snapshot_id"),
                "anchor": text[NOTE_LIMIT - 24:NOTE_LIMIT], "tail": text[NOTE_LIMIT:NOTE_LIMIT + 512],
            }
        why = "Đã xem tài liệu trong phòng; cất lại."
    else:
        label = next((doc for doc in DOCUMENTS if "Cất lại: " + doc not in completed), STATION)
        item = controls[label]
        why = "Đọc tài liệu bảo quản." if label in DOCUMENTS else "Đã xem quy chế và hồ sơ; mở trạm để đối chiếu."

    return {"type": "click_ref", "ref": item["ref"], "role": "button", "name": item["name"],
            "region": item["region"], "reason": why}


def preservation_prompt(snapshot: Snapshot, ctx: StepContext, prompt: str) -> str:
    """Restore only truncated document endings, in-place in the station's existing room context."""
    tails = (ctx.get("memory") or {}).get("_preservation_tails") or {}
    refs = snapshot.get("refs") or []
    if not tails or any(r.get("in_dialog") for r in refs) or not any(
        r.get("role") == "button" and r.get("region") == STATION and r.get("name") == "Cất lại: " + STATION
        for r in refs
    ):
        return prompt
    before, opening, rest = prompt.partition("<room_context>")
    room, closing, after = rest.partition("</room_context>")
    if not opening or not closing:
        return prompt
    for doc in DOCUMENTS:
        evidence = tails.get(doc)
        marker = f"- [{doc}]: "
        if not evidence or room.count(marker) != 1:
            continue
        end = room.index(marker) + len(marker) + NOTE_LIMIT
        if room[:end].endswith(evidence["anchor"]) and room[end:end + 1] == "\n":
            tail = evidence["tail"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            room = room[:end] + tail + room[end:]
    return before + opening + room + closing + after

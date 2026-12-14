"""Compact repeated history and JSON while preserving delegation, clues and current controls."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping
from harness.agent.lock_helpers import wheel_state
from harness.runtime.types import Snapshot, StepContext


# Tác dụng: Nén prompt, giữ bằng chứng để model tự suy luận.
# Input: Snapshot, route, ctx, default_prompt. Output: Prompt hoặc nguyên bản khi không nén được.
def compress_context(snapshot: Snapshot, route: Mapping[str, Any], ctx: StepContext, default_prompt: str) -> str:
    # Tác dụng: Đọc khối. Input: Tên thẻ. Output: Nội dung hoặc chuỗi rỗng.
    def block(name: str) -> str:
        match = re.search(r"<" + name + r">(.*?)</" + name + r">", default_prompt, re.S)
        return match.group(1).strip() if match else ""

    # Tác dụng: Nén JSON. Input: Chuỗi. Output: JSON gọn hoặc nguyên văn.
    def compact(raw: str) -> str:
        try:
            return json.dumps(json.loads(raw), ensure_ascii=False, separators=(",", ":"))
        except (ValueError, TypeError):
            return raw

    delegation = block("delegation")
    if not delegation:
        return default_prompt
    progress_raw = block("progress_log")
    try:
        progress = json.loads(progress_raw)
        if isinstance(progress, dict) and isinstance(progress.get("tried_actions_log"), list):
            progress["tried_actions_log"] = progress["tried_actions_log"][-6:]
        progress_raw = json.dumps(progress, ensure_ascii=False, separators=(",", ":"))
    except (ValueError, TypeError):
        pass
    keys = ("ref", "role", "name", "region", "in_dialog", "input_type", "autocomplete",
            "aria_invalid", "described_by", "options", "checked", "href")
    refs = [{k: r[k] for k in keys if k in r and r[k] not in (None, "", [])
             and (r[k] is not False or k == "checked")}
            for r in snapshot.get("refs") or []]
    current = {"snapshot_id": snapshot.get("snapshot_id"), "text": snapshot.get("text", ""),
               "alerts": snapshot.get("alerts") or [], "statuses": snapshot.get("statuses") or [],
               "refs": refs}
    actual = wheel_state(snapshot)
    if actual:
        current["observed_lock_wheels"] = actual
    parts = [
        "<delegation>" + compact(delegation) + "</delegation>",
        "<progress_log>" + progress_raw + "</progress_log>",
        "<verified_facts>" + compact(block("verified_facts")) + "</verified_facts>",
        "<unverified_hypotheses>" + block("unverified_hypotheses") + "</unverified_hypotheses>",
        "<route_and_tools>" + compact(block("route_and_tools")) + "</route_and_tools>",
        "<room_context>" + block("room_context") + "</room_context>",
        "<current_snapshot>" + json.dumps(current, ensure_ascii=False, separators=(",", ":")) + "</current_snapshot>",
        "Chọn đúng một hành động JSON tiếp theo. Ưu tiên bằng chứng hiện tại; không bịa ref hoặc giá trị.",
    ]
    result = "\n".join(parts)
    # Fall back intact if an unexpected document is too large; never cut evidence mid-block.
    return result if len(result) <= 60000 else default_prompt

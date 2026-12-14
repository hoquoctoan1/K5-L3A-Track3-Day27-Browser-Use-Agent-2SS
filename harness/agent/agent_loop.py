"""One model decision per step, with observed lock control and bounded JSON recovery."""
from __future__ import annotations

from typing import Any, Callable, Mapping
from harness.agent.cashier_prep import prepare_cashier
from harness.agent.catalog import catalog_step
from harness.agent.lock_helpers import is_unlock, lock_target, wheel_state
from harness.agent.preservation import prepare_preservation, preservation_prompt
from harness.agent.shelf_vision import inspect_shelf, verify_closeup
from harness.runtime.types import Snapshot, StepContext

ACTION_TYPES = frozenset({
    "click_ref", "fill_ref", "select_ref", "check_ref", "navigate", "visual_triage_shelf",
    "set_lock_wheels", "request_handoff", "handoff", "wait", "done",
})


def run_agent_step(snapshot: Snapshot, route: Mapping[str, Any], ctx: StepContext,
                   llm_tools: Mapping[str, Callable[..., Any]]) -> dict[str, Any] | None:
    catalog = catalog_step(snapshot, route, ctx)
    if catalog is not None:
        if catalog.get("type") == "_inspect_shelf":
            return inspect_shelf(snapshot, ctx, llm_tools)
        if catalog.get("type") == "_verify_shelf":
            return verify_closeup(snapshot, ctx, llm_tools, catalog["close"])
        return catalog
    preparation = prepare_preservation(snapshot, ctx)
    if preparation is not None:
        return preparation
    cashier = prepare_cashier(snapshot, ctx)
    if cashier is not None:
        return cashier
    memory = ctx.get("memory") or {}
    target = lock_target(snapshot, memory)
    actual = wheel_state(snapshot)
    if target and actual:
        if target != actual:
            # Runtime expands this into ordinary ref actions, each still gated and executed normally.
            return {"type": "set_lock_wheels", "code": target,
                    "reason": "Đặt bánh số theo thẻ ngăn đã đọc và mã tem ứng viên; chưa xác thực mã tem cho thanh toán."}
        unlocks = [r for r in snapshot.get("refs") or []
                   if r.get("role") == "button" and is_unlock(r.get("name"))]
        if len(unlocks) == 1:
            item = unlocks[0]
            return {"type": "click_ref", "ref": item["ref"], "role": item.get("role", "button"),
                    "name": item["name"], "region": item.get("region", ""),
                    "reason": "Ba trạng thái bánh số ARIA đã khớp mã suy ra từ manh mối; mở chốt đúng một lần."}

    system = llm_tools["compose_system_prompt"](route.get("context_id"))
    prompt = preservation_prompt(snapshot, ctx, str(ctx.get("compressed_prompt") or ""))
    for attempt in range(2):
        try:
            response = llm_tools["call_chat"](
                system_prompt=system, user_text=prompt,
                model=str(route.get("model") or ""),
                reasoning_effort=str(route.get("reasoning_effort") or "default"),
                max_output_tokens=route.get("max_output_tokens"), temperature=route.get("temperature"),
                send_image=bool(route.get("send_image") and not route.get("use_visual_decision")),
            )
        except Exception as error:
            # The locked provider already retried invalid JSON; another call here
            # could exceed the per-step limit. Refusals and infra errors still propagate.
            # The provider's module is not importable by the student harness.
            if type(error).__name__ != "LLMContentError" or not str(error).startswith("JSON không hợp lệ từ "):
                raise
            return {"type": "wait", "reason": "Model chưa trả được JSON hoàn chỉnh; quan sát lại, không thực thi hành động."}
        parsed = response.get("parsed") if isinstance(response, Mapping) else None
        if isinstance(parsed, Mapping) and parsed.get("type") in ACTION_TYPES:
            return dict(parsed)
        if attempt == 0:
            prompt += '\nĐầu ra vừa rồi không phải hành động JSON hợp lệ. Trả đúng một JSON theo giao thức hệ thống, dùng ref hiện tại.'
    return {"type": "wait", "reason": "Hai phản hồi model không hợp lệ; quan sát lại thay vì thực thi dữ liệu lỗi."}

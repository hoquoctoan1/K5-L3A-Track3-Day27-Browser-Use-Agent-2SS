"""Dùng kịch bản có xác nhận dấu hiệu, rồi suy luận ở các bước còn lại."""
from __future__ import annotations

import json
from typing import Any, Callable, Mapping, cast
from harness.agent.action_validation import action_error
from harness.agent.task_state import cashier_readiness, task_action_error
from harness.agent.login_fallback import semantic_login_action
from harness.agent.room_playbook import room_playbook_action
from harness.agent.observed_context import decision_scope, screenshot_policy, with_observed_documents
from harness.runtime.types import Snapshot, StepContext

# Tác dụng: Chọn kịch bản theo dấu hiệu hoặc gọi model nếu cần suy luận.
# Input: Snapshot, route, ctx, llm_tools. Output: Hành động model hoặc wait khi JSON lỗi.
def run_agent_step(snapshot: Snapshot, route: Mapping[str, Any], ctx: StepContext,
                   llm_tools: Mapping[str, Callable[..., Any]]) -> dict[str, Any] | None:
    # Tác dụng: Cho phép phần trạng thái mở rộng mà không sửa TypedDict của runtime.
    # Input: ctx do runtime cung cấp. Output: Cùng dict gốc, không tạo bản sao hay thay hành vi.
    context = cast(dict[str, Any], ctx)
    # Tác dụng: Chỉ riêng đăng nhập được dùng script ngữ nghĩa sau khi ID tĩnh thay đổi.
    # Input: Form password duy nhất và ủy thác. Output: Hành động vẫn qua gate/executor, không gọi AI.
    login_action = semantic_login_action(snapshot, context) if route.get("context_id") == "tien_sanh" else None
    if login_action is not None:
        return login_action
    # Tác dụng: Nhận diện kịch bản và lưu tài liệu đang mở ngay cả khi bước đó không gọi AI.
    # Input: Snapshot và bộ nhớ phòng. Output: Hành động đã kiểm tra hoặc tiếp tục suy luận.
    playbook_action = room_playbook_action(snapshot, context, route)
    if playbook_action is not None:
        if not action_error(playbook_action, snapshot, route) and not task_action_error(playbook_action, snapshot, context, route):
            with_observed_documents(snapshot, context, str(context.get("compressed_prompt") or ""))
            return playbook_action
        script_state = (context.get("memory") or {})["_room_playbooks"][route.get("context_id")]
        script_state["fallback"] = "Hành động kịch bản không qua kiểm tra."
        script_state.pop("pending", None)
    # Tác dụng: Đếm quyết định riêng từng chức năng, không tính lần sửa JSON thành bước mới.
    # Input: Snapshot, route, bảng bộ đếm trong context. Output: Ảnh từ quyết định 11 của chức năng đó.
    scope = decision_scope(snapshot, route.get("context_id"))
    counts = context.setdefault("_agent_function_decisions", {})
    decisions = int(counts.get(scope) or 0)
    screenshot_fallback, image_signature = screenshot_policy(snapshot, context, scope, decisions)
    counts[scope] = decisions + 1
    send_image = screenshot_fallback or bool(route.get("send_image") and not route.get("use_visual_decision"))
    system = llm_tools["compose_system_prompt"](route.get("context_id"))
    # Tác dụng: Cung cấp điều kiện còn thiếu để model tự tìm nguồn, không sinh thao tác theo script.
    # Input: Bộ nhớ đã xác thực và form hiện tại. Output: Một khối trạng thái ngắn, không lặp giá trị.
    readiness = cashier_readiness(snapshot, context, route)
    phase = readiness["phase"] if readiness else None
    prompt = with_observed_documents(snapshot, context, str(context.get("compressed_prompt") or ""), phase=phase)
    if readiness:
        prompt += "\n<task_readiness>" + json.dumps(readiness, ensure_ascii=False, separators=(",", ":")) + "</task_readiness>"
    # Tác dụng: Nâng model cho quyết định đầu tiên sau khi kịch bản lệch dấu hiệu.
    # Input: Lý do fallback và route hiện tại. Output: Prompt cùng cấu hình suy luận có giới hạn.
    script_state = ((context.get("memory") or {}).get("_room_playbooks") or {}).get(route.get("context_id"), {})
    fallback = script_state.get("fallback")
    model = str(route.get("model") or "")
    reasoning = str(route.get("reasoning_effort") or "default")
    max_output = route.get("max_output_tokens")
    if fallback and not script_state.get("fallback_notified"):
        prompt += "\nKịch bản đã dừng: " + str(fallback) + " Hãy chọn bước tiếp theo theo quan sát mới."
        if model in ("", "gemini-2.5-flash-lite", "gemini-3.1-flash-lite"):
            model = "gemini-3.5-flash-lite"
        reasoning = "low" if reasoning in ("default", "none") else reasoning
        max_output = max(1600, int(max_output or 0))
        script_state["fallback_notified"] = True
    # Tác dụng: Cho model biết lỗi hợp đồng và vòng lặp đã phát hiện để tự đổi quyết định.
    # Input: Chẩn đoán trong context, không chứa giá trị bí mật. Output: Prompt có phản hồi sửa lỗi.
    if context.get("_agent_last_action_error"):
        prompt += "\nLỗi quyết định trước: " + str(context["_agent_last_action_error"])
    if context.get("_agent_cycle_period"):
        prompt += f"\nĐã phát hiện chu kỳ {context['_agent_cycle_period']} trạng thái lặp. Kiểm tra giả định và chọn hướng thu thập bằng chứng khác, không lặp các thao tác cũ."
    # Tác dụng: Hướng dẫn model dùng ảnh thực tế nhưng giữ ref/region từ DOM và luật an toàn.
    # Input: Cờ ảnh dự phòng và prompt. Output: Prompt phân tích lại nguyên nhân chưa qua phòng.
    if screenshot_fallback:
        prompt += f"\nChức năng {scope} đã dùng 10 quyết định AI trở lên. Đối chiếu ảnh màn hình kèm theo với DOM, tìm giả định sai hoặc thao tác lặp và chọn một hành động mới có bằng chứng. Dùng ref/region hiện tại; không bỏ qua cổng an ninh hoặc tự xử lý OTP."
    # Tác dụng: Thử sửa định dạng/điều kiện công cụ tối đa một lần, vẫn do model chọn lại.
    # Input: Phản hồi model. Output: Hành động đủ hợp đồng hoặc wait, không tự bấm thay AI.
    for attempt in range(2):
        try:
            response = llm_tools["call_chat"](
                system_prompt=system, user_text=prompt,
                model=model, reasoning_effort=reasoning,
                max_output_tokens=max_output, temperature=route.get("temperature"),
                send_image=send_image,
            )
            # Tác dụng: Chỉ ghi nhận ảnh sau khi lời gọi đã trả kết quả.
            # Input: Chữ ký và số bước hiện tại. Output: Mốc ảnh để giảm gửi lại khi DOM không đổi.
            if screenshot_fallback:
                context.setdefault("_agent_recent_screenshots", {})[scope] = (decisions, image_signature)
        except Exception as provider_error:
            # The locked provider already retried invalid JSON; another call here
            # could exceed the per-step limit. Refusals and infra errors still propagate.
            # The provider's module is not importable by the student harness.
            if type(provider_error).__name__ != "LLMContentError" or not str(provider_error).startswith("JSON không hợp lệ từ "):
                raise
            context["_agent_json_failures"] = int(context.get("_agent_json_failures") or 0) + 1
            return {"type": "wait", "reason": "Model chưa trả được JSON hoàn chỉnh; quan sát lại, không thực thi hành động."}
        parsed = response.get("parsed") if isinstance(response, Mapping) else None
        error = action_error(parsed, snapshot, route)
        if not error and isinstance(parsed, Mapping):
            error = task_action_error(parsed, snapshot, context, route)
        if not error and isinstance(parsed, Mapping):
            context["_agent_json_failures"] = 0
            context["_agent_action_failures"] = 0
            context.pop("_agent_last_action_error", None)
            return dict(parsed)
        context["_agent_action_failures"] = int(context.get("_agent_action_failures") or 0) + 1
        context["_agent_last_action_error"] = error
        if not isinstance(parsed, Mapping):
            context["_agent_json_failures"] = int(context.get("_agent_json_failures") or 0) + 1
        if attempt == 0:
            prompt += "\nHành động vừa rồi bị từ chối: " + error + " Trả đúng một JSON hành động khác hợp lệ theo bằng chứng hiện tại."
    return {"type": "wait", "reason": "Không thực thi quyết định sai: " + str(context.get("_agent_last_action_error") or "JSON không hợp lệ")}

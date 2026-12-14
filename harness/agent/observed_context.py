"""Giữ bằng chứng cận cảnh, không sinh hành động giải phòng."""
from __future__ import annotations
import json
from typing import Any, Mapping

# Tác dụng: Quy định lúc bổ sung ảnh sau nhiều quyết định AI trong cùng chức năng.
# Input: Số quyết định của chức năng hiện tại. Output: Ngưỡng chuyển sang ảnh từ bước 11.
SCREENSHOT_AFTER_DECISIONS = 10
SCREENSHOT_REFRESH_INTERVAL = 4

# Tác dụng: Giữ ảnh ở bước 11 và tránh gửi lại ảnh liên tiếp khi DOM không đổi.
# Input: Snapshot, bộ đếm chức năng và ảnh gần nhất. Output: Cờ gửi ảnh và chữ ký giao diện hiện tại.
def screenshot_policy(snapshot: Mapping[str, Any], ctx: Mapping[str, Any], scope: str, decisions: int) -> tuple[bool, tuple[Any, ...]]:
    if decisions < SCREENSHOT_AFTER_DECISIONS:
        return False, ()
    controls = tuple(
        (r.get("role"), r.get("name"), r.get("region"), r.get("checked"),
         r.get("in_dialog"), r.get("aria_invalid"), r.get("options"),
         r.get("src"), r.get("bbox"))
        for r in snapshot.get("refs") or []
    )
    signature = (snapshot.get("text"), snapshot.get("ax_tree"), snapshot.get("alerts"),
                 snapshot.get("statuses"), controls)
    previous = (ctx.get("_agent_recent_screenshots") or {}).get(scope)
    # Tác dụng: Chụp lại khi giao diện đổi hoặc đã chờ đủ bước để phát hiện cập nhật chỉ thấy bằng ảnh.
    # Input: Chữ ký gần nhất và số bước. Output: Quyết định gửi ảnh có giới hạn.
    if previous is None:
        return True, signature
    previous_step, previous_signature = previous
    return signature != previous_signature or decisions - previous_step >= SCREENSHOT_REFRESH_INTERVAL, signature

# Tác dụng: Nhận diện chức năng hiện tại từ giao diện, không dùng số phòng hoặc ref biến đổi.
# Input: Snapshot, context_id của router. Output: Khóa chức năng để đếm riêng từng tác vụ.
def decision_scope(snapshot: Mapping[str, Any], context_id: Any = None) -> str:
    refs = snapshot.get("refs") or []
    context = str(context_id or "general")
    # Tác dụng: Phân biệt xác thực, khóa, biểu mẫu, kệ ảnh và tài liệu đang đọc.
    # Input: Vai trò, vùng, loại trường và nhãn ngữ nghĩa. Output: Khóa ổn định qua lần dựng lại DOM.
    if any(r.get("autocomplete") == "one-time-code" for r in refs):
        return "authentication:handoff"
    if any(r.get("input_type") == "password" for r in refs):
        return "authentication:login"
    if any(str(r.get("name") or "").casefold().startswith("bánh số") for r in refs):
        return "catalog:lock"
    forms = [r for r in refs if r.get("role") in ("textbox", "combobox", "checkbox")]
    if forms:
        regions = sorted({str(r.get("region") or "form") for r in forms})
        return context + ":form:" + json.dumps(regions, ensure_ascii=False)
    dialogs = [r for r in refs if r.get("in_dialog")]
    if dialogs:
        return context + ":dialog:" + str(dialogs[0].get("region") or "dialog")
    closes = [r for r in refs if str(r.get("name") or "").startswith("Cất lại:")]
    if len(closes) == 1:
        return context + ":document:" + str(closes[0].get("region") or closes[0]["name"])
    if sum(r.get("role") == "img" for r in refs) >= 4:
        return "catalog:shelf"
    return context + ":navigation"

# Tác dụng: Giữ bản chụp đầy đủ trong ctx riêng của phòng và cung cấp cho model.
# Input: Snapshot, ctx, prompt. Output: Prompt kèm dữ liệu; không xác thực hay thực thi hành động.
def with_observed_documents(snapshot: Mapping[str, Any], ctx: dict[str, Any], prompt: str, *, phase: str | None = None) -> str:
    documents = ctx.setdefault("_agent_observed_documents", {})
    closes = [r for r in snapshot.get("refs") or [] if r.get("role") == "button"
              and str(r.get("name") or "").startswith("Cất lại:")]
    # Tác dụng: Ghi cận cảnh duy nhất; giới hạn dung lượng bằng cách bỏ bản cũ nhất.
    # Input: Nội dung đang hiển thị. Output: Tối đa 8 tài liệu và 36000 ký tự trong ctx.
    if len(closes) == 1 and not any(r.get("in_dialog") for r in snapshot.get("refs") or []):
        label = str(closes[0]["name"]).partition(":")[2].strip()
        text = str(snapshot.get("text") or "").strip()
        if text:
            documents.pop(label, None)
            documents[label] = {"source": snapshot.get("snapshot_id"), "text": text}
            while len(documents) > 8 or sum(len(d["text"]) for d in documents.values()) > 36000:
                documents.pop(next(iter(documents)))
    if not documents:
        return prompt
    # Tác dụng: Chỉ gửi bản đầy đủ một lần; không lặp bản tóm tắt khi nguồn đã có ở nơi khác.
    # Input: Prompt, snapshot và các bản chụp. Output: Context có đủ nguồn, không lặp cận cảnh hiện tại.
    compacted = prompt
    included = {}
    has_snapshot = "<current_snapshot>" in prompt and "</current_snapshot>" in prompt
    for label, document in documents.items():
        current = has_snapshot and document["text"] == str(snapshot.get("text") or "").strip()
        summary = "- [" + label + "]: " + document["text"][:520]
        # Tác dụng: Tra cứu bản đọc ví đã xác thực từ bộ nhớ khi đang điền form.
        # Input: Giai đoạn, tên tài liệu và prompt. Output: Bỏ bản lặp, giữ nguồn gốc trong verified_facts.
        wallet_in_facts = (
            phase in ("prepare_payment", "repair_form")
            and "<verified_facts>" in prompt and "</verified_facts>" in prompt
            and "khay ví" in label.casefold()
        )
        source = "current_snapshot" if current else ("verified_facts" if wallet_in_facts else "observed_documents")
        compacted = compacted.replace(summary, "- [" + label + "]: see " + source, 1)
        if not current and not wallet_in_facts:
            included[label] = document
    if not included:
        return compacted
    # Tác dụng: Đóng gói nguồn đầy đủ và giữ giới hạn; quá dài thì dùng prompt gốc chưa lược nguồn.
    # Input: Tài liệu chưa có trong snapshot. Output: Prompt không mất đoạn bằng chứng giữa chừng.
    evidence = json.dumps(included, ensure_ascii=False).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    addition = "\n<observed_documents>\n" + evidence + "\n</observed_documents>"
    result = compacted + addition
    return result if len(result) <= 60000 else prompt

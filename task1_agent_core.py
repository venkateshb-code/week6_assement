"""Task 1: Agent core, tool registry, bounded loop, and JSONL audit trail."""
from __future__ import annotations
import json
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

AUDIT_FILE = Path(__file__).with_name("task1_audit.jsonl")

def mask_emails(value: Any) -> Any:
    """Recursively mask email addresses before writing audit data."""
    if isinstance(value, dict):
        return {k: mask_emails(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask_emails(v) for v in value]
    if isinstance(value, str):
        return re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[EMAIL_MASKED]", value)
    return value

@dataclass
class Tool:
    name: str
    schema: dict
    risk: str
    handler: Callable[..., Any]

class ToolRegistry:
    def __init__(self):
        self.tools: dict[str, Tool] = {}
    def register(self, tool: Tool):
        self.tools[tool.name] = tool
    def call(self, name: str, **kwargs):
        if name not in self.tools:
            raise ValueError(f"Unknown tool: {name}")
        tool = self.tools[name]
        required = self._required(tool.schema)
        missing = required - kwargs.keys()
        if missing:
            raise ValueError(f"{name} missing required arguments: {sorted(missing)}")
        return tool.handler(**kwargs)
    @staticmethod
    def _required(schema):
        return set(schema.get("required", []))

class RefundAgent:
    def __init__(self, registry: ToolRegistry, audit_file: Path = AUDIT_FILE, max_iterations=8):
        self.registry, self.audit_file = registry, audit_file
        self.max_iterations = max_iterations
        self.run_id = str(uuid.uuid4())
        self.step = 0

    def log(self, thought, action, action_input, observation, tokens=0):
        self.step += 1
        row = {
            "run_id": self.run_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "step": self.step,
            "thought": thought,
            "action": action,
            "action_input": action_input,
            "observation": observation,
            "tokens": tokens,
        }
        row = mask_emails(row)
        with self.audit_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def run_refund_request(self, customer_id: int, order_id: int):
        # Deterministic demonstration plan: inspect order, check policy, request approval.
        plan = [
            ("Confirm the requested order exists.", "get_order", {"order_id": order_id}),
            ("Check refund eligibility using the order policy.", "check_policy", {"order_id": order_id}),
        ]
        result = None
        for thought, action, inputs in plan:
            if self.step >= self.max_iterations:
                break
            try:
                result = self.registry.call(action, **inputs)
            except Exception as exc:
                result = {"error": str(exc)}
            self.log(thought, action, inputs, result, tokens=35)
            if isinstance(result, dict) and result.get("eligible") is False:
                self.log("Stop because the order is not eligible.", "final", {}, "Refund not eligible.", 12)
                return "Refund not eligible."
        if result and result.get("eligible"):
            amount = result.get("refund_amount", 0)
            pending = self.registry.call("issue_refund", order_id=order_id, amount=amount)
            self.log("Refund is a high-risk action; request human approval.", "issue_refund",
                     {"order_id": order_id, "amount": amount}, pending, tokens=28)
            return pending["status"]
        return "Unable to determine refund eligibility."

def build_registry():
    registry = ToolRegistry()
    orders = {1042: {"order_id": 1042, "customer_id": 5, "total": 1299.0, "status": "delivered"}}
    customers = {5: {"customer_id": 5, "name": "Customer 5", "email": "customer5@example.com"}}
    def get_order(order_id):
        return orders.get(order_id, {"error": "order not found"})
    def get_customer(customer_id):
        return customers.get(customer_id, {"error": "customer not found"})
    def check_policy(order_id):
        order = orders.get(order_id)
        if not order:
            return {"eligible": False, "reason": "Order not found"}
        return {"eligible": True, "refund_amount": order["total"], "reason": "Within demo policy"}
    def draft_email(customer_id, text):
        customer = customers.get(customer_id)
        if not customer:
            return {"error": "customer not found"}
        return {"to": customer["email"], "subject": "Your refund request", "body": text}
    def issue_refund(order_id, amount):
        return {"status": "PENDING APPROVAL", "order_id": order_id, "amount": amount}
    specs = [
        ("get_order", {"type":"object","properties":{"order_id":{"type":"integer"}},"required":["order_id"]}, "READ", get_order),
        ("get_customer", {"type":"object","properties":{"customer_id":{"type":"integer"}},"required":["customer_id"]}, "READ", get_customer),
        ("check_policy", {"type":"object","properties":{"order_id":{"type":"integer"}},"required":["order_id"]}, "READ", check_policy),
        ("draft_email", {"type":"object","properties":{"customer_id":{"type":"integer"},"text":{"type":"string"}},"required":["customer_id","text"]}, "WRITE", draft_email),
        ("issue_refund", {"type":"object","properties":{"order_id":{"type":"integer"},"amount":{"type":"number"}},"required":["order_id","amount"]}, "DELETE/SEND", issue_refund),
    ]
    for name, schema, risk, handler in specs:
        registry.register(Tool(name, schema, risk, handler))
    return registry

def main():
    if AUDIT_FILE.exists():
        AUDIT_FILE.unlink()
    agent = RefundAgent(build_registry())
    print("Request: Customer 5 asks for a refund for order 1042")
    print("Result:", agent.run_refund_request(customer_id=5, order_id=1042))
    print("\nFull audit trail:")
    print(AUDIT_FILE.read_text(encoding="utf-8"))

if __name__ == "__main__":
    main()

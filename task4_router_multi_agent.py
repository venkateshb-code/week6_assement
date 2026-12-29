"""Task 4: Specialist router, 9-case evaluation, and parallel sub-agent aggregation."""
from __future__ import annotations
import asyncio
from dataclasses import dataclass

@dataclass
class RouteCase:
    request: str
    expected: str

KEYWORDS = {
    "refund": ("refund", "return", "money back", "reimburse", "charged twice"),
    "order-status": ("where is", "track", "tracking", "delivery", "arrived", "shipment"),
    "general-info": ("opening hours", "contact", "store policy", "payment methods", "address", "support"),
}

def route_request(request: str) -> str:
    text = request.lower()
    scores = {agent: sum(1 for phrase in phrases if phrase in text)
              for agent, phrases in KEYWORDS.items()}
    # Deterministic tie-break: general-info, then order-status, then refund.
    priority = ("general-info", "order-status", "refund")
    best_score = max(scores.values())
    if best_score == 0:
        return "general-info"
    return next(agent for agent in priority if scores[agent] == best_score)

def specialist(agent: str, request: str) -> str:
    if agent == "refund":
        return "Refund specialist: collect order ID, check refund policy, and request approval before refunding."
    if agent == "order-status":
        return "Order-status specialist: retrieve tracking details and provide the latest verified shipment status."
    return "General-info specialist: answer from the approved store FAQ and ask for clarification if needed."

async def order_lookup(order_id: int):
    await asyncio.sleep(0.2)
    return {"order": order_id, "status": "Delivered", "total": 1299.0}

async def policy_lookup(order_id: int):
    await asyncio.sleep(0.2)
    return {"eligible": order_id == 1042, "policy": "Refund eligible within demo policy."}

async def run_parallel_subtasks(order_id: int):
    order, policy = await asyncio.gather(order_lookup(order_id), policy_lookup(order_id))
    # Aggregator combines independent results without inventing missing facts.
    return (f"Order {order['order']} status: {order['status']}; "
            f"total: {order['total']:.2f}. Refund eligibility: "
            f"{'eligible' if policy['eligible'] else 'not eligible'}. {policy['policy']}")

def main():
    cases = [
        RouteCase("I want a refund for my damaged item", "refund"),
        RouteCase("Please return my order and give money back", "refund"),
        RouteCase("I was charged twice; reimburse one payment", "refund"),
        RouteCase("Where is my order right now?", "order-status"),
        RouteCase("Can you track my shipment?", "order-status"),
        RouteCase("My delivery has not arrived", "order-status"),
        RouteCase("What are your opening hours?", "general-info"),
        RouteCase("How can I contact customer support?", "general-info"),
        RouteCase("Which payment methods do you accept?", "general-info"),
    ]
    correct = 0
    print("Routing evaluation:")
    for index, case in enumerate(cases, 1):
        actual = route_request(case.request)
        passed = actual == case.expected
        correct += passed
        print(f"{index}. {case.request!r} -> {actual} | expected={case.expected} | {'PASS' if passed else 'FAIL'}")
    print(f"\nRouting accuracy: {correct}/{len(cases)} ({correct / len(cases) * 100:.1f}%)")
    print("\nParallel sub-agent aggregation:")
    print(asyncio.run(run_parallel_subtasks(1042)))
    print("\nOrchestrator / sub-agent design (6 lines):")
    design = [
        "1. The orchestrator receives the user request, validates it, and assigns a run ID.",
        "2. The router selects refund, order-status, or general-info specialist based on intent.",
        "3. The refund specialist checks order facts and policy, then pauses for human approval.",
        "4. The order-status specialist retrieves shipment data; the general-info specialist uses approved FAQs.",
        "5. Independent read-only subtasks run in parallel; the orchestrator validates and aggregates their results.",
        "6. Split into sub-agents when tasks need distinct tools, policies, scaling, or parallel execution; keep simple flows together.",
    ]
    print("\n".join(design))

if __name__ == "__main__":
    main()

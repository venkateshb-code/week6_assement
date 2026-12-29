"""Task 2: Async parallel lookups, timing comparison, and bounded retry."""
from __future__ import annotations
import asyncio
import random
import time

async def simulated_tool(name: str, delay: float = 1.0, fail_once: bool = False, state=None):
    await asyncio.sleep(delay)
    if fail_once and state is not None and not state["failed"]:
        state["failed"] = True
        raise TimeoutError(f"{name}: timeout")
    return {"tool": name, "result": f"{name} lookup successful"}

async def call_with_retry(name, delay=1.0, fail_once=False, max_retries=2):
    state = {"failed": False}
    for attempt in range(max_retries + 1):
        try:
            result = await simulated_tool(name, delay, fail_once, state)
            if attempt:
                print(f"{name}: retry {attempt} succeeded")
            return result
        except Exception as exc:
            # The failure is captured as an observation; the agent loop remains alive.
            print(f"Tool failed: {exc} -> retry {attempt + 1}")
            if attempt >= max_retries:
                return {"tool": name, "error": str(exc), "retries_exhausted": True}
    return {"tool": name, "error": "unknown"}

async def run_once(run_number: int):
    print(f"\n--- Run {run_number} ---")
    names = ["get_order", "get_customer", "check_policy"]

    start = time.perf_counter()
    sequential = []
    for name in names:
        sequential.append(await simulated_tool(name, delay=0.25))
    sequential_time = time.perf_counter() - start

    start = time.perf_counter()
    parallel = await asyncio.gather(
        call_with_retry("get_order", delay=0.25, fail_once=(run_number == 1)),
        call_with_retry("get_customer", delay=0.25),
        call_with_retry("check_policy", delay=0.25),
        return_exceptions=True,
    )
    parallel_time = time.perf_counter() - start

    print(f"Sequential: {sequential_time:.2f}s | Parallel with retry: {parallel_time:.2f}s")
    print("Aggregated observations:", parallel)
    assert len(parallel) == 3

async def main():
    for run_number in range(1, 4):
        try:
            await run_once(run_number)
        except Exception as exc:
            # Defensive outer boundary: one run must not crash the complete demonstration.
            print(f"Run {run_number} recovered from unexpected error: {exc}")
    print("\nCompleted 3 runs without crashing.")

if __name__ == "__main__":
    asyncio.run(main())

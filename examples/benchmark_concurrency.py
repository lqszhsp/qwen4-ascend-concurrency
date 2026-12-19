#!/usr/bin/env python3
"""Compare two sequential and concurrent Ollama-compatible chat calls."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from threading import Barrier
from time import monotonic
from urllib.request import build_opener, ProxyHandler, Request

BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
API_KEY = os.environ.get("OLLAMA_API_KEY")
MODEL = os.environ.get("OLLAMA_MODEL", "Qwen4-35B-A3B:latest")
OPENER = build_opener(ProxyHandler({}))


def request(index, barrier=None):
    if barrier:
        barrier.wait(timeout=20)
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": f"Starting from {index}, list 128 consecutive integers separated by commas."}],
        "stream": False,
        "options": {"num_predict": 128, "temperature": 0},
    }
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = "Bearer " + API_KEY
    req = Request(BASE_URL + "/api/chat", json.dumps(payload).encode(), headers=headers)
    start = monotonic()
    with OPENER.open(req, timeout=180) as response:
        result = json.load(response)
    elapsed = monotonic() - start
    count = result.get("eval_count")
    if result.get("done") is not True or count is None:
        raise RuntimeError(f"Request {index} did not return a complete response")
    return elapsed, count


def main():
    serial_started = monotonic()
    serial = [request(i + 1) for i in range(2)]
    serial_wall = monotonic() - serial_started

    barrier = Barrier(2)
    concurrent_started = monotonic()
    with ThreadPoolExecutor(max_workers=2) as pool:
        parallel = list(pool.map(lambda i: request(i + 1, barrier), range(2)))
    concurrent_wall = monotonic() - concurrent_started

    if any(count != 128 for _, count in serial + parallel):
        raise RuntimeError("A response did not generate the requested 128 tokens")
    print(f"serial wall: {serial_wall:.3f}s; requests: {[round(t, 3) for t, _ in serial]}")
    print(f"parallel wall: {concurrent_wall:.3f}s; requests: {[round(t, 3) for t, _ in parallel]}")
    print(f"pair speedup: {serial_wall / concurrent_wall:.2f}x")


if __name__ == "__main__":
    main()

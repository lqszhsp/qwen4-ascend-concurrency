#!/usr/bin/env python3
"""Safely execute independent Ollama tool calls concurrently."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from time import monotonic
from urllib.request import build_opener, ProxyHandler, Request

BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
API_KEY = os.environ.get("OLLAMA_API_KEY")
PACKAGES = ["vue", "react", "axios"]
TOOL = {
    "type": "function",
    "function": {
        "name": "npm_search",
        "description": "Look up one fixed package in the live npm registry.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "enum": PACKAGES}},
            "required": ["query"],
        },
    },
}
OPENER = build_opener(ProxyHandler({}))


def ollama(messages, *, allow_tools):
    payload = {
        "model": os.environ.get("OLLAMA_MODEL", "Qwen4-35B-A3B:latest"),
        "messages": messages,
        "tools": [TOOL],
        "tool_choice": "auto" if allow_tools else "none",
        "stream": True,
        "options": {"num_predict": 350},
    }
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = "Bearer " + API_KEY
    request = Request(BASE_URL + "/api/chat", json.dumps(payload).encode(), headers=headers)
    with OPENER.open(request, timeout=90) as response:
        frames = [json.loads(line) for line in response if line.strip()]
    if not frames or not frames[-1].get("done"):
        raise RuntimeError("Incomplete Ollama response")
    message = {"role": "assistant", "content": ""}
    for frame in frames:
        chunk = frame.get("message", {})
        message["content"] += chunk.get("content", "")
        message.setdefault("tool_calls", []).extend(chunk.get("tool_calls", []))
    if not message.get("tool_calls"):
        message.pop("tool_calls", None)
    return message


def search_package(name):
    if name not in PACKAGES:
        raise ValueError("Package is outside the fixed allowlist")
    url = f"https://registry.npmjs.org/-/v1/search?text={name}&size=5"
    started = monotonic()
    with OPENER.open(Request(url, headers={"User-Agent": "ascend-concurrency-demo/1.0"}), timeout=20) as response:
        objects = json.load(response)["objects"]
    package = next(obj["package"] for obj in objects if obj["package"]["name"] == name)
    return {"name": name, "version": package["version"], "source": url}, started, monotonic()


def main():
    history = [
        {
            "role": "system",
            "content": "Emit all independent tool calls in parallel in one assistant message.",
        },
        {
            "role": "user",
            "content": "Look up the latest npm versions of vue, react, and axios. Call npm_search once for each package in parallel, then report each package and version.",
        },
    ]
    assistant = ollama(history, allow_tools=True)
    calls = assistant.get("tool_calls", [])
    if len(calls) != len(PACKAGES):
        raise RuntimeError(f"Expected {len(PACKAGES)} parallel calls, received {len(calls)}")

    queries = []
    for index, call in enumerate(calls):
        function = call["function"]
        if (
            call.get("type") != "function"
            or function.get("name") != "npm_search"
            or function.get("index") != index
            or not call.get("id")
        ):
            raise ValueError("Unexpected or unassociated tool call")
        queries.append(function["arguments"]["query"])
    if sorted(queries) != sorted(PACKAGES):
        raise ValueError(f"Unexpected queries: {queries}")

    history.append(assistant)
    with ThreadPoolExecutor(max_workers=len(PACKAGES)) as pool:
        results = list(pool.map(search_package, queries))
    overlap = min(end for _, _, end in results) - max(start for _, start, _ in results)
    print(f"Search overlap: {max(0.0, overlap):.3f}s")
    for call, (result, started, ended) in zip(calls, results):
        print(f"{result['name']} {result['version']} ({ended - started:.3f}s)")
        history.append(
            {
                "role": "tool",
                "tool_name": "npm_search",
                "tool_call_id": call["id"],
                "content": json.dumps(result),
            }
        )

    answer = ollama(history, allow_tools=False)
    print(answer["content"])
    if answer.get("tool_calls") or not all(
        any(result["name"] in line.lower() and result["version"] in line
            for line in answer["content"].splitlines())
        for result, _, _ in results
    ):
        raise RuntimeError("Final answer did not match the registry results")


if __name__ == "__main__":
    main()

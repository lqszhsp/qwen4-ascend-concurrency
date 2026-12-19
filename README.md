# Qwen4 concurrency on Ascend: reproducible notes and client example

This small release package describes and measures a Qwen4 deployment using a custom Ascend inference service with an Ollama-compatible API. It also demonstrates how a client can execute independent tool calls concurrently and return their results to the model.

The model weights, vendor runtime image, deployment credentials, private network addresses, server logs, and machine-specific service files are not included. The production inference engine is coupled to the tested model package and CANN/PyTorch-NPU environment; this repository is a benchmark and integration reference, not a drop-in server installer.

## Measured configuration

- Model: Qwen4-35B-A3B, W8A8 Q4NZ package.
- Hardware: two Ascend 910B4 devices.
- Scheduler profile: up to three short text requests per device (six total); up to one tool or image request per device; ten in-flight requests including queued work.
- Long-context capacity: 512K tokens, including the output budget.
- Measurements below are from the deployed Ollama-compatible API. They are short-request throughput checks and should not be read as long-context or aggregate decode tok/s.

In a separate six-lane 32K-input run, the slowest lane sustained 46.72 tok/s and the median lane sustained 46.87 tok/s. This is below the 50 tok/s per-lane target. The tested scheduler keeps three independent decode lanes on each persistent device replica and uses a bounded admission queue; details and limitations are in [scheduler design](docs/scheduler-design.md).

| API route | Two requests sequentially | Two requests together | Pair speedup |
|---|---:|---:|---:|
| Local Ollama-compatible API | 3.47 s | 1.77 s | 1.96x |
| Remote Ollama-compatible API | 3.86 s | 1.89 s | 2.04x |

Each request generated 128 tokens. These are observed end-to-end timings from one run, not a cross-system benchmark. See [benchmark notes](docs/benchmark-results.md) for interpretation and reproduction guidance.

## Why the client matters for search

The model returns tool-call instructions. The client executes those tools. Ollama server concurrency lets separate inference requests overlap; it does not itself run web searches or force a client to run multiple tool calls concurrently.

The example client requests three independent npm lookups, validates the returned calls against a fixed allowlist, fetches the results concurrently, and submits them back with their matching tool-call IDs. It does not run shell commands or forward model-generated URLs.

~~~sh
export OLLAMA_BASE_URL=http://127.0.0.1:11434
python3 examples/ollama_parallel_search.py
~~~

For an authenticated remote Ollama-compatible endpoint, set its base URL and place the API key in the environment:

~~~sh
export OLLAMA_BASE_URL=https://your-ollama-endpoint
export OLLAMA_API_KEY=...
python3 examples/ollama_parallel_search.py
~~~

The remote key is sent only to the configured Ollama endpoint. Search requests go directly to the npm registry.

## Reproduction

Run the concurrency check against an Ollama-compatible endpoint with:

~~~sh
export OLLAMA_BASE_URL=http://127.0.0.1:11434
python3 examples/benchmark_concurrency.py
~~~

The script issues two equivalent 128-token requests sequentially and then concurrently, reporting wall time and per-request timing. Results depend on the model, runtime, context length, warm-up state, and available accelerator capacity.

## How to contribute faster variants

Please include:

1. Hardware, firmware/CANN, framework, model package, and quantization details.
2. Exact prompt and output lengths, warm-up procedure, request count, and concurrency.
3. Per-request latency, aggregate throughput, TTFT, memory use, and correctness checks.
4. Repeated runs with a baseline/candidate order that controls for warm caches and device differences.
5. A description of isolation boundaries: independent KV/cache state, model state, and tool-result association.

The current short-text target is six concurrent requests while preserving useful per-request decode speed. The highest-value follow-up is a repeatable sweep across request counts and context lengths, especially mixed short and long requests, while measuring per-lane latency and total throughput.

## Release notes

See [release notes](docs/releases/release-notes.md).

This project is licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE).

## 最新更新

2026-12-20：发布并发测量与并行工具调用示例，记录双卡部署的并发与解码基线。详见[完整版本说明](docs/releases/release-notes.md)。

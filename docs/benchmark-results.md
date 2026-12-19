# Benchmark notes

## Concurrent API requests

The deployed service was checked with two independent Ollama /api/chat calls, each capped at 128 output tokens.

| Route | Sequential wall time | Concurrent wall time | Ratio |
|---|---:|---:|---:|
| Local | 3.468 s | 1.772 s | 1.96x |
| Remote | 3.858 s | 1.893 s | 2.04x |

The concurrent runs had both requests active together. This measures pair completion time; it is not a six-lane throughput result. A proper comparison should repeat randomized A/B runs, include TTFT and output-token counts, report context length, and sweep concurrency.

## Parallel tool execution

The reference client issued three independent lookups to the public npm registry. The latest verified remote run completed its search stage in 1.371 s with 0.551 s of overlap among all three requests. The model's final answer matched the three registry versions.

This validates the client-side tool loop: model tool calls → concurrent execution → results returned with matching call IDs → final model response. Tool-call count is model-dependent; prompt for independent calls explicitly and handle fewer calls or retries in the client.

## Scheduler envelope observed in the deployment

- Short text: up to three active requests per device, six total.
- Tool or image workloads: up to one active request per device.
- In-flight admission capacity: ten, including waiting work.
- Long contexts: up to 512K tokens including reserved output.

These are tested settings for the stated model/runtime deployment. They are not universal defaults for Ollama or other Ascend systems.

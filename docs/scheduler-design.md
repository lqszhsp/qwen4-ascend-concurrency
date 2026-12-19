# Scheduler design and optimization target

## Current design

The deployment uses two persistent model replicas, one owned by each Ascend device. Each replica serves up to three short text decode lanes. A bounded front queue admits work without allowing an unbounded backlog. Per-request state stays attached to its replica/lane, including its KV cache and generated-token timing.

The scheduling profile favors stable groups of three lanes per device for short requests. Long prompts use smaller prefill chunks and are isolated from short-request decode waves so a long prefill is less likely to stall every short response. The API measures first-token and decode time per request and reports admission overload instead of silently accepting unlimited work.

Tool or image inputs use a narrower profile of one active request per device. They consume more scheduling and memory capacity in this tested model/runtime combination. This is an observed deployment choice, not a general Ascend limit.

## Current baseline

The six-lane 32K-input test measured a slowest lane at 46.72 tok/s and a median at 46.87 tok/s. The target is at least 50 tok/s on every lane. The remaining gap is 1.40 ms per decode step on the slowest lane under that workload.

The request-count sweep, not a fixed environment variable, should choose the fastest safe profile. Useful comparisons include:

- one, two, three, four, and six active text requests;
- equal-length prompts and mixed prompt lengths;
- short prompts and 32K/64K/512K contexts;
- per-lane decode rate, total output tokens per second, TTFT, queue wait, and peak memory;
- exact output or token-ID checks before accepting a speedup.

Do not infer the maximum request count from Ollama's OLLAMA_NUM_PARALLEL setting alone. This deployment's compatibility layer is not the native Ollama server; request admission and per-device capacity are determined by its scheduler and model runtime.

## Candidate directions

The most useful next experiments are:

1. Sweep admission width by context length and active device memory, then compare a latency-aware adaptive width to the fixed three-lane profile.
2. Measure prefill/decode interference with mixed short and long inputs and verify whether finer-grained prefill chunks reduce tail latency.
3. Profile the slowest decode lane to separate kernel time, device synchronization, host scheduling, and request-result transfer.
4. Compare batch/graph fusion only when all participating lanes have compatible shapes; verify each lane's output independently.
5. Repeat A/B/A runs across both devices with warm-up, randomized order, and enough samples to report median and tail latency.

Any faster variant should report both aggregate throughput and the slowest lane. A higher total rate can still miss the per-request target.

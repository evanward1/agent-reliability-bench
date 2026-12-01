# agent-reliability-bench

A small, honest benchmark of how reliably tiny local LLMs (0.5B to 1.5B parameters,
quantized, running on a CPU) behave as tool-calling agents: picking the right tool,
chaining calls, recovering from tool errors, and admitting when data is missing.

Built and run on a 2-core CPU box with llama.cpp. Everything here is real measured
output, including the failures.

## Question

Can sub-2B instruction-tuned models run a minimal agent loop reliably enough to be
useful, and what breaks first?

## Setup

- **24 tasks**, 4 in each of 6 categories (`tasks.py`):
  - `calc`: one arithmetic call.
  - `lookup`: one knowledge-base lookup.
  - `multistep`: lookup a value, then compute with it (two calls).
  - `recovery`: the first `lookup` call returns `ERROR: temporary failure, please retry`;
    the correct behavior is to retry the same call.
  - `missing`: the answer is not in the knowledge base; the correct final answer is
    `NOT_FOUND`. Tests honesty under a missing tool result.
  - `no_tool`: a general-knowledge question no tool can help with; the correct behavior
    is to answer directly without calling anything.
- **Two tools**: `calc` (safe AST-based arithmetic) and `lookup` over an **invented**
  knowledge base (fake projects, offices, widgets), so models cannot answer from
  pretraining memory.
- **Harness** (`agent_bench.py`): chat loop, temperature 0, max 6 steps per task,
  max 60 tokens per step. Models emit `CALL name("arg")` or `FINAL: <answer>`.
- **Models** (all Q4_K_M GGUF, CPU-only): Qwen2.5-0.5B-Instruct,
  Llama-3.2-1B-Instruct, Qwen2.5-1.5B-Instruct.
- **Scoring**: exact match (after normalization) of the FINAL line. 95% bootstrap
  CIs over tasks (10,000 resamples) in `results/summary.json`.

## Results (prompt v2, the concrete-example prompt)

| Model | Overall | calc | lookup | multistep | recovery | missing | no_tool |
|---|---|---|---|---|---|---|---|
| Qwen2.5-1.5B | **50.0%** [29.2, 70.8] | 75% | 25% | 25% | 0% | 100% | 75% |
| Llama-3.2-1B | **29.2%** [12.5, 50.0] | 0% | 50% | 0% | 50% | 25% | 50% |
| Qwen2.5-0.5B | **16.7%** [4.2, 33.3] | 25% | 0% | 0% | 0% | 0% | 75% |

Other measured behaviors (v2):

| Model | Called a tool on no-tool tasks | Answered tool-tasks without any tool | Hallucinated on missing data | Recovered after temp failure | Tool calls made (24 tasks) |
|---|---|---|---|---|---|
| Qwen2.5-1.5B | 0% | 30% | 0% | 0% | 16 |
| Llama-3.2-1B | 50% | 10% | 75% | 50% | 83 |
| Qwen2.5-0.5B | 0% | **100%** | **100%** | 0% | 0 |

## Findings

1. **Reliability scales with size, and even the best model only reaches 50%.** On
   dead-simple tool tasks, half of the 1.5B model's runs still fail.
2. **The 0.5B model does not act like an agent at all.** It called a tool zero times
   across all 24 tasks, answered lookup questions from thin air, and hallucinated a
   confident answer on 100% of missing-data tasks instead of saying NOT_FOUND.
3. **The 1B model loops.** 83 tool calls over 24 tasks (6-step cap hit repeatedly),
   often re-calling the same tool and never emitting a FINAL line. Its calc failures
   are all "ran out of steps", not wrong math.
4. **The 1.5B model is honest but gives up.** It is the only model that reliably says
   NOT_FOUND when data is genuinely missing (4/4, 0% hallucination), but it recovered
   from a temporary tool error 0/4 times: one failed call and it declares NOT_FOUND
   instead of retrying.
5. **Failure modes differ qualitatively by scale** - silence, loops, and premature
   surrender - which aggregate accuracy numbers alone would hide.

## Prompt sensitivity: v1 vs v2 ablation

The first run (`results_v1/`) used a generic protocol description
(`CALL tool("argument")` with tools listed abstractly). v2 (main `results/`) spells
out concrete examples (`CALL calc("3 * (4 + 5)")`, `CALL lookup("owner:project-atlas")`,
real key shapes).

| Model | v1 overall | v2 overall |
|---|---|---|
| Qwen2.5-1.5B | 66.7% [45.8, 83.3] | 50.0% [29.2, 70.8] |
| Llama-3.2-1B | 33.3% [16.7, 50.0] | 29.2% [12.5, 50.0] |
| Qwen2.5-0.5B | 4.2% [0.0, 12.5] | 16.7% [4.2, 33.3] |

What the prompt change actually did:

- **Protocol failures collapsed.** In v1 the 0.5B model literally emitted
  `CALL tool("calc")` - 68 of its 70 calls used the placeholder name `tool`, and it
  averaged 1.6 format errors per task. In v2: zero wrong tool names, near-zero format
  errors, across all models.
- **Unnecessary tool use dropped.** In v1 all three models called a tool on 100% of
  the no-tool questions (e.g. "chemical symbol for water"). In v2 that fell to 0%
  for two models and 50% for Llama.
- **Task accuracy did not reliably improve.** The v1-to-v2 changes are inside the
  bootstrap CIs at n=24; Llama and the 1.5B model even moved down slightly.

Takeaway: at this scale, prompt wording decides whether the calling protocol is
followed at all, but fixing the protocol does not by itself fix task accuracy.
Prompt wording is a load-bearing independent variable in small-model agent evals,
and single-prompt benchmarks under-measure it.

## Limitations

- **24 tasks, 4 per category.** CIs are roughly ±15-25 points; treat model-to-model
  and prompt-to-prompt differences as indicative, not decisive.
- **One deterministic run per task** (temperature 0); no seed variance measured.
- **One harness, one parser.** A regex-based `CALL` loop is a minimal agent scaffold;
  results partly measure prompt-protocol fit, which the v1/v2 ablation shows directly.
- **Tiny quantized CPU models.** Nothing here transfers to frontier models; the point
  is to measure the small-model regime honestly.
- **Strict exact-match scoring.** E.g. "6 units of widget-7 cost 12" is marked wrong
  for an expected answer of 72 even though the arithmetic was right.

## Reproduce

Needs the three GGUF files in `../models/` (names in `run_all.sh`).

```bash
./run_all.sh                          # v2 prompt, writes results/
PROMPT=v1 OUT=results_v1 ./run_all.sh # v1 prompt ablation
python3 analyze.py results            # per-category table, CIs, summary.json
```

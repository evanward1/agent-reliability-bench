#!/bin/bash
for m in Qwen2.5-0.5B-Instruct-Q4_K_M Llama-3.2-1B-Instruct-Q4_K_M Qwen2.5-1.5B-Instruct-Q4_K_M; do
  PROMPT=${PROMPT:-v2} python3 agent_bench.py ../models/$m.gguf ${OUT:-results}/$m.json
done

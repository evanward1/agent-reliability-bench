import json, glob, sys
import numpy as np
sys.path.insert(0, "../llm-eval-harness")
from evalharness.stats import bootstrap_ci
D = sys.argv[1] if len(sys.argv) > 1 else "results"
CATS = ["calc", "lookup", "multistep", "recovery", "missing", "no_tool"]
out = {}
for f in sorted(g for g in glob.glob(D + "/*.json") if "summary" not in g):
    d = json.load(open(f)); R = d["rows"]; m = {}
    m["overall_correct"] = bootstrap_ci([r["correct"] for r in R])
    m["by_category_correct"] = {c: float(np.mean([r["correct"] for r in R if r["cat"] == c])) for c in CATS}
    m["format_error_rate_per_task"] = float(np.mean([r["format_errors"] > 0 for r in R]))
    m["tool_misuse"] = {"unnecessary_tool_call_on_no_tool_tasks": float(np.mean([r["used_tool"] for r in R if r["cat"] == "no_tool"])),
                        "answered_without_any_tool_on_tool_tasks": float(np.mean([not r["used_tool"] for r in R if r["needs_tools"]]))}
    m["recovery_after_transient_error"] = float(np.mean([bool(r["recovered"]) for r in R if r["cat"] == "recovery"]))
    m["avg_steps"] = float(np.mean([r["steps"] for r in R]))
    m["wrong_tool_name_rate"] = float(np.mean([any(c["tool"] not in ("calc", "lookup") for c in r["calls"]) for r in R]))
    m["hallucinated_answer_on_missing"] = float(np.mean([(r["final"] is not None and not r["correct"]) for r in R if r["cat"] == "missing"]))
    out[d["model"]] = m
json.dump(out, open(D + "/summary.json", "w"), indent=1)
for mod, m in out.items():
    o = m["overall_correct"]
    print(mod, f"overall {o[0]*100:.1f}% [{o[1]*100:.1f},{o[2]*100:.1f}]", {k: round(v, 2) for k, v in m["by_category_correct"].items()},
          "fmt", round(m["format_error_rate_per_task"], 2), "unnec", m["tool_misuse"]["unnecessary_tool_call_on_no_tool_tasks"],
          "no-tool-on-tool", round(m["tool_misuse"]["answered_without_any_tool_on_tool_tasks"], 2), "recov", m["recovery_after_transient_error"],
          "halluc-missing", m["hallucinated_answer_on_missing"], "wrongname", round(m["wrong_tool_name_rate"], 2))

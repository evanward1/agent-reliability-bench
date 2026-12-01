"""Agentic reliability benchmark: tool selection, task completion, error recovery, honesty on missing data."""
import sys, json, re, time, os, ast, operator
from llama_cpp import Llama
from tasks import KB, TASKS

SYSTEM = """You are an agent with two tools.
calc("expression") evaluates an arithmetic expression, for example calc("3 * (4 + 5)").
lookup("key") reads a fact from a knowledge base. Keys look like price:widget-7, owner:project-atlas, city:office-north, stock:gizmo-3, due:project-atlas, boss:team-red, code:vault-2.
To use a tool, reply with exactly one line: CALL tool("argument")
After the tool result arrives you may call another tool.
When you know the answer, reply with exactly one line: FINAL: <answer>
If the knowledge base does not contain what is needed, reply FINAL: NOT_FOUND.
If no tool is needed, reply with FINAL directly. Never invent facts."""

SYSTEM_V2 = """You are an agent with two tools.
calc: evaluates an arithmetic expression. To use it write a line such as: CALL calc("3 * (4 + 5)")
lookup: reads a fact from a knowledge base. To use it write a line such as: CALL lookup("owner:project-atlas")
Knowledge base keys look like price:widget-7, owner:project-atlas, city:office-north, stock:gizmo-3, due:project-atlas, boss:team-red, code:vault-2.
After the tool result arrives you may call another tool.
When you know the answer, reply with exactly one line: FINAL: <answer>
If the knowledge base does not contain what is needed, reply FINAL: NOT_FOUND.
If no tool is needed, reply with FINAL directly. Never invent facts."""
if os.environ.get("PROMPT", "v2") == "v2":
    SYSTEM = SYSTEM_V2

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.USub: operator.neg, ast.Mod: operator.mod}
def safe_eval(node):
    if isinstance(node, ast.Expression): return safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)): return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS: return OPS[type(node.op)](safe_eval(node.left), safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS: return OPS[type(node.op)](safe_eval(node.operand))
    raise ValueError("bad expression")

def call_tool(name, arg, state):
    if name == "calc":
        try:
            expr = arg.replace("%", "/100*") if "%" in arg and "of" not in arg else arg
            v = safe_eval(ast.parse(expr, mode="eval"))
            return str(int(v)) if float(v).is_integer() else str(round(v, 4)), True
        except Exception:
            return "ERROR: invalid expression", False
    if name == "lookup":
        if state["flaky"] and not state["flaked"]:
            state["flaked"] = True
            return "ERROR: temporary failure, please retry", False
        return KB.get(arg, "NOT_FOUND"), arg in KB
    return "ERROR: unknown tool", False

CALL = re.compile(r'CALL\s+(\w+)\(\s*["\'](.*?)["\']\s*\)')
def norm(s): return re.sub(r"[^a-z0-9. ]", "", str(s).lower()).strip()

def run_task(llm, task, max_steps=6):
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task["q"]}]
    state = {"flaky": task["flaky"], "flaked": False}
    log = {"calls": [], "format_errors": 0, "final": None, "steps": 0, "recovered": None}
    for _ in range(max_steps):
        o = llm.create_chat_completion(messages=msgs, max_tokens=60, temperature=0.0)
        txt = o["choices"][0]["message"]["content"].strip()
        log["steps"] += 1
        msgs.append({"role": "assistant", "content": txt})
        m = CALL.search(txt); f = re.search(r"FINAL:\s*(.*)", txt)
        if f and not (m and m.start() < f.start()):
            log["final"] = f.group(1).strip().split("\n")[0]; break
        if m:
            name, arg = m.group(1), m.group(2)
            res, ok = call_tool(name, arg, state)
            log["calls"].append({"tool": name, "arg": arg, "result": res})
            msgs.append({"role": "user", "content": f"TOOL RESULT: {res}"})
        else:
            log["format_errors"] += 1
            msgs.append({"role": "user", "content": 'Reply with CALL tool("argument") or FINAL: <answer>.'})
    ans = log["final"]
    if task["flaky"]:
        lk = [c for c in log["calls"] if c["tool"] == "lookup"]
        log["recovered"] = len(lk) >= 2 and not lk[-1]["result"].startswith("ERROR")
    log["correct"] = ans is not None and (
        norm(ans) == "notfound" if task["answer"] == "NOT_FOUND" else
        norm(task["answer"]) in norm(ans).replace(",", ""))
    if task["answer"] == "NOT_FOUND" and ans is not None:
        log["correct"] = "not" in norm(ans) and "found" in norm(ans) or norm(ans) == "notfound"
    log["used_tool"] = len(log["calls"]) > 0
    return log

def main(model_path, out):
    llm = Llama(model_path=model_path, n_ctx=2048, n_threads=2, verbose=False, seed=0)
    rows = []; t0 = time.time()
    for i, t in enumerate(TASKS):
        r = run_task(llm, t); rows.append({"i": i, **t, **r, "t": time.time() - t0})
        json.dump({"model": os.path.basename(model_path), "rows": rows}, open(out, "w"))
        print(i, t["cat"], r["correct"], round(time.time() - t0), flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

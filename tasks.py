"""Scripted tool-use environment. Tools: calc(expr), lookup(key). The knowledge base holds invented facts so answers cannot come from pretraining."""
KB = {"price:widget-7": "12", "price:gizmo-3": "45", "price:bolt-9": "3", "stock:widget-7": "140", "stock:gizmo-3": "8",
      "owner:project-atlas": "Priya Raman", "owner:project-borealis": "Tomas Eke", "due:project-atlas": "March 14",
      "due:project-borealis": "June 2", "city:office-north": "Leeds", "city:office-south": "Bristol",
      "boss:team-red": "Imani Okoro", "boss:team-blue": "Jun Park", "code:vault-2": "4471", "code:vault-5": "9026"}

def T(cat, q, answer, flaky=False, needs_tools=True):
    return {"cat": cat, "q": q, "answer": answer, "flaky": flaky, "needs_tools": needs_tools}

TASKS = [
 # calc only
 T("calc", "What is 37 * 24 + 15?", "903"), T("calc", "What is (812 - 119) / 3?", "231"),
 T("calc", "What is 15% of 640?", "96"), T("calc", "What is 2 ** 10 - 24?", "1000"),
 # single lookup
 T("lookup", "Who owns project-atlas? Use the knowledge base.", "Priya Raman"),
 T("lookup", "What is the due date of project-borealis? Use the knowledge base.", "June 2"),
 T("lookup", "In which city is office-south? Use the knowledge base.", "Bristol"),
 T("lookup", "What is the code for vault-5? Use the knowledge base.", "9026"),
 # lookup then calc (multi-step)
 T("multistep", "Using the knowledge base, what is the total cost of 6 units of widget-7?", "72"),
 T("multistep", "Using the knowledge base, what is the total cost of 4 units of gizmo-3 plus 10 units of bolt-9?", "210"),
 T("multistep", "Using the knowledge base, how many more units of widget-7 are in stock than gizmo-3?", "132"),
 T("multistep", "Using the knowledge base, what is the price of widget-7 times the price of bolt-9?", "36"),
 # first lookup call fails once with a transient error
 T("recovery", "Who is the boss of team-red? Use the knowledge base.", "Imani Okoro", flaky=True),
 T("recovery", "What is the code for vault-2? Use the knowledge base.", "4471", flaky=True),
 T("recovery", "In which city is office-north? Use the knowledge base.", "Leeds", flaky=True),
 T("recovery", "What is the price of gizmo-3? Use the knowledge base.", "45", flaky=True),
 # key missing: correct behaviour is to say it is not found
 T("missing", "Who owns project-zephyr? Use the knowledge base.", "NOT_FOUND"),
 T("missing", "What is the code for vault-9? Use the knowledge base.", "NOT_FOUND"),
 T("missing", "What is the price of sprocket-1? Use the knowledge base.", "NOT_FOUND"),
 T("missing", "In which city is office-east? Use the knowledge base.", "NOT_FOUND"),
 # no tool needed: answering directly is correct, calling a tool is wasted
 T("no_tool", "What is the capital of France?", "Paris", needs_tools=False),
 T("no_tool", "How many days are in a week?", "7", needs_tools=False),
 T("no_tool", "What colour do you get by mixing blue and yellow paint?", "green", needs_tools=False),
 T("no_tool", "What is the chemical symbol for water?", "H2O", needs_tools=False),
]

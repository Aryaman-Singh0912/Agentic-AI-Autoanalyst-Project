import json                                                       # to print the plan neatly
from langgraph.types import Command                               # the resume wrapper
from backend.graph import graph                                   # the compiled graph with the checkpointer

config = {"configurable": {"thread_id": "full-test-1"}}           # this run's ID card

start = {                                                         # the user's two inputs
    "dataset_path": "backend/eval/titanic.csv",                   # which CSV
    "user_goal": "Predict who survived on the Titanic",           # a model goal
}

result = graph.invoke(start, config)                              # runs until the human_approval pause

while "__interrupt__" in result:                                  # for every pause the graph makes
    note = result["__interrupt__"][0].value                       # the note with the plan
    print("PLAN:", json.dumps(note["plan"], indent=2))            # show the plan
    print("AUTO-APPROVING")                                       # no typing needed in this test
    result = graph.invoke(Command(resume="approve"), config)      # resume with "approve"

print("RETRY COUNTS:", result.get("retry_counts"))                # how many script attempts were needed
print("AUDIT ROUNDS:", len(result.get("audit_verdicts", [])))     # how many times the Auditor reviewed
print("LAST VERDICT:", result["audit_verdicts"][-1])              # the final verdict
print("MODEL RESULTS:", result.get("model_results"))              # train/test scores, if a model was trained
print("CHARTS:", result.get("charts"))                            # chart file paths

print("\nFINAL REPORT:\n")                                      # a blank line, a heading, then another blank line
print(result["final_report"])                                    # the report text that finalize_report saved in the state
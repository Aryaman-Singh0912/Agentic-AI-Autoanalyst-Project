import json                                                      # to print the plan neatly
from backend.graph import graph                                  # the compiled graph (with the checkpointer)
from langgraph.types import Command                              # the "resume" wrapper you used in try_pause.py

config = {"configurable": {"thread_id": "approval-test-1"}}      # the run's ID; the checkpointer files the saved state under this

start = {                                                        # the starting notebook for this run
    "dataset_path": "backend/eval/titanic.csv",                  # which CSV to analyse
    "user_goal": "Predict who survived on the Titanic",          # a goal that makes the Planner choose a model
}

result = graph.invoke(start, config)                             # run the graph; it should STOP at human_approval
while "__interrupt__" in result:                                 # keep going while the graph is paused
    note = result["__interrupt__"][0].value                      # the note interrupt() passed out
    print("\nPLAN SHOWN TO HUMAN:")
    print(json.dumps(note["plan"], indent=2))                    # show the plan neatly
    answer = ""                                                  # start with an empty answer
    while not answer.strip():                                    # if the human only pressed Enter, ask again
        answer = input("Type 'approve', or type feedback for the Planner: ")
    result = graph.invoke(Command(resume=answer), config)        # resume with the human's answer, same config

print("\nFINISHED. next node:", graph.get_state(config).next)    # () means the graph is completely done
print("FINAL PLAN USES MODEL:", result["plan"]["uses_model"])
verdicts = result.get("audit_verdicts", [])                      # empty list if the Auditor never ran
print("AUDIT ROUNDS:", len(verdicts))
if verdicts:
    print("LAST VERDICT:", verdicts[-1])
print("MODEL RESULTS:", result.get("model_results"))
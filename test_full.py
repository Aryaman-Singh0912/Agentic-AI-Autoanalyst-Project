from backend.graph import graph                                   # the compiled graph, now with the Planner in it

result = graph.invoke({                                           # run the whole graph from START to END
    "dataset_path": "backend/eval/titanic.csv",                   # the 891-row Titanic file
    "user_goal": "Predict who survived using the other columns and tell me how accurate it is",   # a goal that needs a model
})

plan = result["plan"]                                             # the plan the Planner wrote (a dictionary)
print("PLAN STEPS:")                                              # heading
for number, step in enumerate(plan["steps"], start=1):            # go through the steps, numbering from 1
    print(" ", number, step)                                      # e.g. "  1 Fill missing ages with the median"
print("TARGET:", plan["target_column"])                           # the column to predict
print("EXCLUDED:", plan["excluded_columns"])                      # the columns the model must not use
print()                                                           # blank line for readability

print("ATTEMPTS IN code_history:", len(result["code_history"]))   # how many scripts were written in total
print("ROUNDS OF AUDIT:", len(result["audit_verdicts"]))          # how many times the Auditor gave a verdict
for number, verdict in enumerate(result["audit_verdicts"], start=1):   # each verdict, numbered from 1
    print("  verdict", number, "approved:", verdict["approved"])  # True or False
    for complaint in verdict["complaints"]:                       # each complaint on its own line
        print("    complaint:", complaint)
print()                                                           # blank line

print("MODEL RESULTS:", result["model_results"])                  # the scores the script printed
print("CLEANING LOG:")                                            # heading
for line in result["cleaning_log"]:                               # one cleaning line at a time
    print(" ", line)

final_code = result["code_history"][-1]["code"]                   # the last script that was run
print()                                                           # blank line
print("'alive' appears in the final script:", "alive" in final_code)   # True would mean the script mentions the excluded column
from backend.graph import graph                                    # the compiled flowchart from graph.py

result = graph.invoke({                                            # run the whole graph once, with this starting state
    "dataset_path": "backend/eval/sample.csv",                     # where the CSV is
    "user_goal": "Clean the data, then show the average salary per city",   # the goal, typed as the user would
})

print("ATTEMPTS USED:", result["retry_counts"])                    # how many tries the Data Scientist needed
print("CLEANING LOG:", result["cleaning_log"])                     # the CLEANING: lines
print("CHARTS:", result["charts"])                                 # paths of saved .png files
print("MODEL RESULTS:", result["model_results"])                   # scores, or {} if no model was trained
print()                                                            # blank line for readability

for entry in result["code_history"]:                               # go through every attempt
    print("--- ATTEMPT", entry["attempt"], "| success:", entry["success"])   # which try, and did it work
    if entry["success"]:                                           # a working attempt: show what it printed
        print(entry["output"])
    else:                                                          # a failed attempt: show the end of the error
        print(entry["error"][-500:])
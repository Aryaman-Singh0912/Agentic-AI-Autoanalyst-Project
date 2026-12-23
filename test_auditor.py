from backend.graph import graph                                   # the compiled graph we built in graph.py

result = graph.invoke({                                           # run the whole graph from START to END
    "dataset_path": "backend/eval/sample.csv",                    # the 5-row practice CSV again
    "user_goal": "Clean the data, then show the average salary per city",   # a normal goal with no planted mistake
}) # pyright: ignore[reportArgumentType]

print("ATTEMPTS IN code_history:", len(result["code_history"]))   # how many scripts were written in total
print("ROUNDS OF AUDIT:", len(result["audit_verdicts"]))          # how many times the Auditor gave a verdict
print()                                                           # blank line for readability

for number, verdict in enumerate(result["audit_verdicts"], start=1):   # go through each verdict, numbering from 1
    print("VERDICT", number)                                      # which round this was
    print("  approved:", verdict["approved"])                     # True or False
    print("  fix_by:", verdict["fix_by"])                         # who should fix it
    for complaint in verdict["complaints"]:                       # each complaint, one per line
        print("  complaint:", complaint)
    print()                                                       # blank line between verdicts

print("FINAL CLEANING LOG:")                                      # what the last run reported it did
for line in result["cleaning_log"]:                               # one cleaning line at a time
    print(" ", line)
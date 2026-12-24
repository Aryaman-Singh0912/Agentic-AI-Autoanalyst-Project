import os
import json
from langchain_google_genai import ChatGoogleGenerativeAI
from backend.config import MODEL_NAME, MAX_RETRIES_PER_STEP
from backend.state import AnalystState
from backend.tools.sandbox import run_code

PROMPT_PATH = "backend/prompts/data_scientist.txt"   # path to the rules file, relative to the project root (where you run the code from)

def load_system_prompt():                                     # a recipe that needs no input
    with open(PROMPT_PATH, "r", encoding="utf-8") as f:       # open the rules file for reading; "with" closes it for us
        return f.read()                                       # give back the whole file as one string of text


def clean_code(text):                                  # takes Gemini's reply (a string), gives back clean code
    text = text.strip()                                # remove blank space and new lines from both ends
    if text.startswith("```"):                         # did Gemini wrap the code in fences?
        lines = text.split("\n")                       # cut the text into a list of lines
        lines = lines[1:]                              # drop the first line (the opening ```python)
        if lines and lines[-1].strip() == "```":       # is the last line the closing fence?
            lines = lines[:-1]                         # drop that last line
        text = "\n".join(lines)                        # glue the remaining lines back into one string
    return text.strip()                                # hand back the cleaned code


def build_task_message(goal, profile, plan=None):      # needs the goal, the data summary, and (optionally) the Planner's plan
    profile_text = json.dumps(profile, indent=2)       # turn the dictionary into neatly spaced text, because Gemini reads text
    plan_text = json.dumps(plan, indent=2) if plan else "No plan was given. Decide the steps yourself."   # the plan as text, or a note if there isn't one
    return (                                           # glue everything into one string and hand it back
        f"GOAL: {goal}\n\n"                            # the label, then the goal; \n\n = a blank line after it
        f"DATASET SUMMARY:\n{profile_text}\n\n"        # the label, a new line, the summary text, then a blank line
        f"PLAN TO FOLLOW:\n{plan_text}\n\n"            # the label, then the plan (steps, target, excluded columns...)
        "Write the Python script now."                 # the final instruction, so Gemini knows to reply with code
    )


def build_fix_message(code, error):                    # needs the code that failed and the error text from the sandbox
    short_error = error[-1500:]                        # keep only the LAST 1500 characters of the error
    return (                                           # glue everything into one string and hand it back
        "Your script failed when it was run.\n\n"      # tell Gemini what happened
        f"YOUR CODE:\n{code}\n\n"                      # label, then the code it wrote
        f"ERROR:\n{short_error}\n\n"                   # label, then the shortened error
        "Fix the problem and reply with the complete corrected script."  # the instruction
    )

def build_rework_message(code, complaints):                       # takes the old script and the Auditor's list of complaints
    complaint_text = "\n".join(f"- {c}" for c in complaints)      # turn the list into lines, each starting with "- "
    return (                                                      # glue everything into one string and hand it back
        "A reviewer rejected your previous script. Here it is:\n\n"   # tell Gemini what happened
        f"{code}\n\n"                                             # the script that was rejected
        f"REVIEWER COMPLAINTS:\n{complaint_text}\n\n"             # label, then the complaints
        "Rewrite the complete script so that every complaint is fixed. "   # what we want
        "Follow all the original rules. Reply with only the Python code."  # keep the same rules and format
    )

def extract_cleaning_lines(output):                    # takes the sandbox's printed text, gives back a list of cleaning lines
    cleaning = []                                      # start with an empty list to collect matches
    for line in output.split("\n"):                    # cut the text into lines and look at them one at a time
        line = line.strip()                            # remove spaces from both ends of this line
        if line.startswith("CLEANING:"):               # does this line begin with the label?
            cleaning.append(line)                      # yes: add it to our list
    return cleaning                                    # hand back the list (empty if nothing matched)


def find_chart_paths(run_dir):                         # takes the sandbox's run folder, gives back a list of chart file paths
    charts = []                                        # start with an empty list to collect the paths
    for name in os.listdir(run_dir):                   # get every file name inside the folder, one at a time
        if name.lower().endswith(".png"):              # is it an image? (.lower() so ".PNG" counts too)
            charts.append(os.path.join(run_dir, name)) # add the FULL path: folder + file name
    return charts                                      # hand back the list (empty if no charts were saved)

def extract_model_results(output):                     # takes the sandbox's printed text, gives back a dictionary of scores
    results = {}                                       # start with an empty dictionary (stays empty if no model was trained)
    for line in output.split("\n"):                    # cut the text into lines and check them one at a time
        line = line.strip()                            # remove spaces from both ends of this line
        if line.startswith("MODEL_RESULTS:"):          # is this the scorecard line?
            text = line[len("MODEL_RESULTS:"):].strip()  # cut off the label, keeping only the dictionary part as text
            try:                                       # try to convert that text into a real dictionary
                results = json.loads(text)             # json.loads: text -> dictionary
            except json.JSONDecodeError:               # the text was not valid JSON (Gemini formatted it badly)
                pass                                   # ignore this line and keep whatever we had before
    return results                                     # hand back the dictionary (empty {} if nothing valid was found)

def data_scientist(state: AnalystState):                         # THE NODE: LangGraph passes in the whole state
    llm = ChatGoogleGenerativeAI(model=MODEL_NAME)               # create the Gemini connection, using the model from config.py
    system_prompt = load_system_prompt()                         # read your rules file into a string

    task = build_task_message(state["user_goal"], state["dataset_profile"], state.get("plan"))  # build this run's job: goal + data summary + the plan (None if there isn't one)

    messages = [("system", system_prompt), ("human", task)]      # the conversation so far: rules first, then the job

    verdicts = state.get("audit_verdicts", [])                       # all past verdicts (empty list on the first run)
    if verdicts and not verdicts[-1]["approved"]:   # latest verdict rejected it
        previous_code = state["code_history"][-1]["code"]            # the script from the last attempt
        messages.append(("ai", previous_code))                       # show Gemini its own old script as "its earlier answer"
        messages.append(("human", build_rework_message(previous_code, verdicts[-1]["complaints"])))   # then the complaints and a rewrite request
    
    code_history = list(state.get("code_history", []))           # copy of the existing history, or an empty list if none

    report = None                                                # will hold the sandbox's latest report
    attempt = 0

    for attempt in range(1, MAX_RETRIES_PER_STEP + 1):           # attempt = 1, 2, 3 ... up to your limit
        response = llm.invoke(messages)                          # send the whole conversation to Gemini, wait for the reply
        code = clean_code(response.text)                         # take the reply text and strip any ``` fences
        report = run_code(code, state["dataset_path"])           # run that code in the sandbox, get the report back

        code_history.append({                                    # record this attempt, whether it worked or not
            "attempt": attempt,                                  # which try this was
            "code": code,                                        # the script Gemini wrote
            "success": report["success"],                        # True or False
            "output": report["output"],                          # what the script printed
            "error": report["error"],                            # the error text (empty if it worked)
        })

        if report["success"]:                                    # did the script finish cleanly?
            break                                                # yes: leave the loop, no more retries needed

        messages.append(("ai", response.text))                   # no: add Gemini's failed reply to the conversation
        messages.append(("human", build_fix_message(code, report["error"])))  # and add the "fix it" request with the error


    if report is not None and report["success"]:                 # the last attempt exists AND it ran cleanly
        cleaning_log = extract_cleaning_lines(report["output"])  # the CLEANING: lines from the printed text
        charts = find_chart_paths(report["run_dir"])             # every .png in that run's folder
        model_results = extract_model_results(report["output"])  # the MODEL_RESULTS: line as a dictionary
    else:                                                        # every attempt failed: nothing trustworthy to report
        cleaning_log = []                                        # empty list
        charts = []                                              # empty list
        model_results = {}                                  # empty dictionary

    retry_counts = dict(state.get("retry_counts", {}))           # copy the existing tally (or start with an empty one)
    retry_counts["data_scientist"] = attempt                     # record how many attempts this step used

    return {                                                     # the update LangGraph merges into the state
        "code_history": code_history,                            # old entries + this run's attempts (we added to our copy)
        "cleaning_log": cleaning_log,                            # REPLACES the old list
        "charts": charts,                                        # REPLACES the old list
        "model_results": model_results,                          # REPLACES the old dictionary
        "retry_counts": retry_counts,                            # the tally, with this step's count updated
    }

    
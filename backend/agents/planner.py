from pydantic import BaseModel, Field                        # BaseModel: a data container with a fixed shape; Field: a label for each box
import json                                                  # turns dictionaries into text for the message
from langchain_google_genai import ChatGoogleGenerativeAI    # the connection to Gemini
from backend.config import MODEL_NAME                        # which Gemini model to use
from backend.state import AnalystState                       # the notebook blueprint (a label on the node's input)


class Plan(BaseModel):                                       # the blueprint of the Planner's answer
    steps: list[str] = Field(                                # box 1: a list of short sentences
        description="3 to 7 plain steps, each one sentence that a Python script could carry out"
    )
    uses_model: bool = Field(                                # box 2: a yes/no answer
        description="True only if the goal asks for prediction or classification"
    )
    target_column: str | None = Field(                       # box 3: a column name, or nothing at all
        description="The column to predict; null if uses_model is false"
    )
    excluded_columns: list[str] = Field(                     # box 4: a list of column names
        description="Columns that must NOT be model inputs, such as copies or re-encodings of the target; empty list if uses_model is false"
    )
    assumptions: list[str] = Field(                          # box 5: a list of short sentences
        description="Assumptions made about the goal or the data; empty list if there are none"
    )

PLANNER_PROMPT_PATH = "backend/prompts/planner.txt"          # address of the Planner's rules file


def build_human_feedback_message(old_plan, feedback):             # builds the text we send to Gemini when the human rejects a plan
    return (
        f"YOUR PREVIOUS PLAN:\n{json.dumps(old_plan, indent=2)}\n\n"   # the plan the human just saw, as readable text
        f"THE HUMAN REVIEWED THIS PLAN AND ASKED FOR CHANGES:\n{feedback}\n\n"   # exactly what the human typed
        "Write a new plan that follows the human's feedback. "    # the instruction: obey the human
        "Keep any part of the old plan the human did not complain about."   # do not throw away good steps
    )


def load_planner_prompt():                                   # a recipe that needs no input
    with open(PLANNER_PROMPT_PATH, "r", encoding="utf-8") as f:   # open the rules file for reading; "with" closes it for us
        return f.read()                                      # give back the whole file as one string of text


def build_plan_message(state):                                 # takes the whole state, gives back one string for Gemini
    profile_text = json.dumps(state["dataset_profile"], indent=2)   # turn the data summary (a dictionary) into neatly spaced text
    return (                                                   # glue everything into one string and hand it back
        f"GOAL: {state['user_goal']}\n\n"                      # label, then the user's goal, then a blank line
        f"DATASET SUMMARY:\n{profile_text}\n\n"                # label, a new line, the summary text, then a blank line
        "Write the plan now."                                  # the final instruction, so Gemini knows to produce the plan
    )


def build_replan_message(old_plan, complaints):                    # takes the plan that was rejected and the Auditor's list of complaints
    plan_text = json.dumps(old_plan, indent=2)                     # turn the old plan (a dictionary) into neatly spaced text
    complaint_text = "\n".join(f"- {c}" for c in complaints)       # turn the list into lines, each starting with "- "
    return (                                                       # glue everything into one string and hand it back
        "A reviewer found problems that come from your plan. Here is your previous plan:\n\n"   # tell Gemini what happened
        f"{plan_text}\n\n"                                         # the plan that caused the trouble
        f"REVIEWER COMPLAINTS:\n{complaint_text}\n\n"              # label, then the complaints
        "Write a new plan that fixes every complaint. Follow all the original rules."   # what we want
    )



def planner(state: AnalystState):                              # the node: LangGraph hands it the shared state
    llm = ChatGoogleGenerativeAI(model=MODEL_NAME, max_retries=2, timeout=120).with_structured_output(Plan)   # Gemini must answer in the Plan form
    system_prompt = load_planner_prompt()                      # the Planner's rules from planner.txt
    plan_text = build_plan_message(state)                      # this run's job: the goal and the data summary
    messages = [("system", system_prompt), ("human", plan_text)]   # rules first, then the job

    verdicts = state.get("audit_verdicts", [])                 # all past Auditor verdicts (empty list on the first run)
    feedback = state.get("human_feedback", "")              # what the human typed (empty text if they approved)
    if feedback:                                            # the human asked for changes
        messages.append(("human", build_human_feedback_message(state["plan"], feedback)))   # show Gemini the old plan + the feedback
    elif verdicts and not verdicts[-1]["approved"] and verdicts[-1]["fix_by"] == "planner":   # latest verdict rejected the work AND blamed the plan
        old_plan = state["plan"]                               # the plan that got blamed
        messages.append(("ai", json.dumps(old_plan, indent=2)))   # replay the old plan as "its own earlier answer"
        messages.append(("human", build_replan_message(old_plan, verdicts[-1]["complaints"])))   # then the complaints and a request for a new plan

    plan = llm.invoke(messages)                                # ask Gemini; we get back a Plan object
    return {"plan": plan.model_dump()}                         # turn the Plan into a plain dict and put it in the state's "plan" field

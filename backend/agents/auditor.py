from typing import Literal                                   # lets us say "only these exact words are allowed"
from pydantic import BaseModel, Field                        # BaseModel: a data container with a fixed shape; Field: a label for each box
import json                                                  # turns dictionaries into text for the message
from langchain_google_genai import ChatGoogleGenerativeAI    # the connection to Gemini
from backend.config import MODEL_NAME                        # which Gemini model to use
from backend.state import AnalystState                       # the whiteboard blueprint (a label on the node's input)



class AuditVerdict(BaseModel):                               # the blueprint of the Auditor's answer
    approved: bool = Field(                                  # box 1: a yes/no answer
        description="True only if there are no complaints"   # tells Gemini what this box means
    )
    complaints: list[str] = Field(                           # box 2: a list of short sentences
        description="Each complaint as one short sentence naming the exact problem; empty list if approved"
    )
    fix_by: Literal["data_scientist", "planner", "none"] = Field(   # box 3: one of exactly three words
        description="Who should fix the problems; 'none' if approved"
    )


AUDITOR_PROMPT_PATH = "backend/prompts/auditor.txt"          # address of the Auditor's rules file


def load_auditor_prompt():                                   # a recipe that needs no input
    with open(AUDITOR_PROMPT_PATH, "r", encoding="utf-8") as f:   # open the rules file for reading; "with" closes it for us
        return f.read()                                      # give back the whole file as one string of text


def build_audit_message(state):                                        # takes the whole state, gives back one string of evidence
    num_rows = state["dataset_profile"]["num_rows"]                    # how many rows the original CSV had
    columns_text = "\n".join(f"- {c['name']} ({c['dtype']}), examples: {c['samples']}" for c in state["dataset_profile"]["columns"])   # one line per column: name, type, first 3 values
    last = state["code_history"][-1]                                   # the most recent attempt (the last item in the list)
    plan = state.get("plan")                                           # the plan, or None if there isn't one yet
    plan_text = str(plan) if plan else "No plan was made."             # plan as text, or a note saying there is none
    cleaning_text = "\n".join(state.get("cleaning_log", [])) or "No cleaning was logged."   # cleaning lines as text, or a note
    model_results = state.get("model_results", {})                     # the scores dictionary (empty if no model)
    model_text = json.dumps(model_results) if model_results else "No model was trained."   # scores as text, or a note
    return (                                                           # glue everything into one string and hand it back
        f"DATASET COLUMNS:\n{columns_text}\n\n"                        # label, then the list of columns
        f"DATASET ROW COUNT: {num_rows}\n\n"                           # label, then the original row count
        f"PLAN:\n{plan_text}\n\n"                                      # label, then the plan
        f"CLEANING LOG:\n{cleaning_text}\n\n"                          # label, then the cleaning lines
        f"MODEL RESULTS:\n{model_text}\n\n"                            # label, then the scores
        f"CODE:\n{last['code']}\n\n"                                   # label, then the script that was run
        f"RAN SUCCESSFULLY: {last['success']}\n\n"                     # did that script finish cleanly?
        f"PRINTED OUTPUT:\n{last['output']}\n\n"                       # everything the script printed
        f"ERROR:\n{last['error'][-1500:]}\n\n"                         # the end of any error text (empty if it worked)
        "Review this work and give your verdict."                      # the final instruction
    )


def auditor(state: AnalystState):                                # the node: LangGraph hands it the shared state
    llm = ChatGoogleGenerativeAI(model=MODEL_NAME,max_retries=2, timeout=120).with_structured_output(AuditVerdict)  # Gemini must answer in AuditVerdict shape
    system_prompt = load_auditor_prompt()                        # the reviewer rules from auditor.txt
    audit_text = build_audit_message(state)                      # the work to review, packed into one message
    messages = [("system", system_prompt), ("human", audit_text)]  # rules first, then the work
    verdict = llm.invoke(messages)                               # ask Gemini; we get back an AuditVerdict object
    audit_verdicts = list(state.get("audit_verdicts", []))       # copy the old verdict list (empty on round 1)
    audit_verdicts.append(verdict.model_dump())                  # turn the verdict into a plain dict and add it
    return {"audit_verdicts": audit_verdicts}                    # give the updated list back to the shared state
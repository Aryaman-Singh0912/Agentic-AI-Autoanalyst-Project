from typing import TypedDict, Any
import operator                                          # gives us operator.add, Python's "+" as a function
from typing import TypedDict, Any, Annotated             # Annotated lets us attach an update rule to a box



class AnalystState(TypedDict):
    user_goal: str #this field holds the goal the user types like "predict which customers will churn"
    dataset_path: str #location of uploaded file path 
    human_feedback: str      # NEW: what the human typed when they did not approve the plan
    dataset_profile: dict #summary dictionary the profile_dataframe returns 
    plan: Any
    cleaning_log: list #list with one entry per change that the data scientist makes like "dropped 112 duplicate rows"
    code_history: list #list of every piece of code the data scientist wrote, along with what happened
    charts: list #list of text paths, not the images themselves, that the data scientist saves
    model_results: dict #numbers from the ML model the data scientist trains 
    audit_verdicts: list #list holding the auditors structured verdict from every round, approved or rejected, the complains and who should fix them 
    retry_counts: dict #tally of how many times things have been retried 
    report_draft: str #first version of the plain string report as text
    final_report: str #approved version that the user sees and downloads
    conversation_memory: Annotated[list, operator.add]   # list of past Q&A pairs; new items get APPENDED, not replaced
    followup_question: str                               # the question the user asks AFTER the report; "" means no follow-up
import json                                                      # turns dictionaries into text for the message
from langchain_google_genai import ChatGoogleGenerativeAI        # the connection to Gemini
from backend.config import MODEL_NAME                            # which Gemini model to use
from backend.state import AnalystState                           # the notebook blueprint (label on the node's input)

FOLLOWUP_PROMPT_PATH = "backend/prompts/followup.txt"            # address of the Follow-up Assistant's rules file

def load_followup_prompt():                                      # a recipe that needs no input
    with open(FOLLOWUP_PROMPT_PATH, "r", encoding="utf-8") as f: # open the rules file for reading; "with" closes it for us
        return f.read()                                          # give back the whole file as one string of text


def build_followup_message(state):                               # takes the whole state, gives back one string for Gemini
    plan = state.get("plan")                                     # the approved plan, or None if there is none
    plan_text = json.dumps(plan, indent=2) if plan else "No plan was made."   # dictionary -> neat text
    cleaning_text = "\n".join(state.get("cleaning_log", [])) or "No cleaning was logged."   # one line per cleaning step
    model_results = state.get("model_results", {})               # scores from the model, or an empty dictionary
    model_text = json.dumps(model_results) if model_results else "No model was trained."   # dictionary -> text
    report_text = state.get("final_report", "No report was written.")   # the finished report (most facts live here)
    history = state.get("conversation_memory", [])               # earlier questions and answers (empty list at first)
    history_text = "\n\n".join(                                  # glue the earlier pairs together, a blank line between pairs
        f"Q: {pair['question']}\nA: {pair['answer']}" for pair in history   # each pair becomes two lines: Q: ... and A: ...
    ) or "No earlier questions."                                 # empty history gives the fallback sentence
    return (                                                     # glue everything into one string and hand it back
        f"ORIGINAL GOAL: {state['user_goal']}\n\n"
        f"PLAN:\n{plan_text}\n\n"
        f"CLEANING LOG:\n{cleaning_text}\n\n"
        f"MODEL RESULTS:\n{model_text}\n\n"
        f"FINAL REPORT:\n{report_text}\n\n"
        f"EARLIER QUESTIONS AND ANSWERS:\n{history_text}\n\n"
        f"NEW QUESTION: {state['followup_question']}"
    )


def followup(state: AnalystState):                               # the node: LangGraph hands it the shared state
    llm = ChatGoogleGenerativeAI(model=MODEL_NAME,max_retries=2, timeout=120)               # plain Gemini connection; the answer is free text
    system_prompt = load_followup_prompt()                       # the Follow-up Assistant's rules from followup.txt
    facts = build_followup_message(state)                        # the facts, the history and the new question, in one string
    messages = [("system", system_prompt), ("human", facts)]     # rules first, then the facts
    response = llm.invoke(messages)                              # ask Gemini to answer
    answer = response.text                                       # the answer as a clean string
    question = state["followup_question"]                        # the question we just answered
    return {                                                     # only the boxes we want to change
        "conversation_memory": [{"question": question, "answer": answer}],   # a list holding ONE new pair; the reducer appends it
        "followup_question": "",                                 # empty the box, so the next call is not mistaken for a follow-up
    }
import time

from langchain_google_genai import ChatGoogleGenerativeAI

from backend.config import MODEL_NAME

print("MODEL:", MODEL_NAME)
llm = ChatGoogleGenerativeAI(model=MODEL_NAME, max_retries=0, timeout=90)   # no silent retries, so errors show up
start = time.time()
try:
    reply = llm.invoke("Say hello in five words.")
    print("REPLY:", reply.text)
except Exception as e:
    print("ERROR:", type(e).__name__, str(e)[:400])
print("SECONDS:", round(time.time() - start, 1))
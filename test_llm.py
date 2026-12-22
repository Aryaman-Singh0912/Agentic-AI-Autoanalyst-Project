from langchain_google_genai import ChatGoogleGenerativeAI
from backend.config import MODEL_NAME
llm = ChatGoogleGenerativeAI(model = MODEL_NAME)
response = llm.invoke("Say hello in one short sentence")
print(response.text)
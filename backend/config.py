import os 
from dotenv import load_dotenv
load_dotenv()

MODEL_NAME = "gemini-3.1-flash-lite"
MAX_CSV_SIZE_MB = 20
MAX_RETRIES_PER_STEP = 3 # When the Data Scientist's code crashes, it reads the error and rewrites it. This stops it after 3 tries on one step, instead of looping forever.
MAX_REJECTION_ROUNDS = 3 # How many times auditor can send work back
SANDBOX_TIMEOUT_SECONDS = 20 # Longest AI written code can run before we kill it 
"""Configuration and constants."""
import os
from dotenv import load_dotenv

load_dotenv()

PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY")
PERPLEXITY_MODEL = "sonar"
PERPLEXITY_API_URL = "https://api.perplexity.ai/chat/completions"

# OpenAI (for validation step)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = "gpt-4o-mini"  # gpt-5-nano is a reasoning model — burns all tokens on thinking
OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

# Minimum population to include a municipality
MIN_POPULATION = 20_000

# Max concurrent API requests
MAX_CONCURRENCY = 3

# Output paths
RESULTS_FILE = "ergebnisse.csv"
RESULTS_JSON = "ergebnisse.json"

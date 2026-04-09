from openai import OpenAI
from config import OPENAI_API_KEY

client = OpenAI()

print(client.models.list())

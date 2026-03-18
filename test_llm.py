import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
base_url = "https://api.kie.ai/gemini-3-pro/v1"
model = "gemini-3-pro"

print(f"Testing LLM with model={model}, base_url={base_url}")

client = OpenAI(api_key=api_key, base_url=base_url)

try:
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "hello"}],
        timeout=10
    )
    print("Success!")
    print(resp.choices[0].message.content)
except Exception as e:
    print(f"Failed: {e}")

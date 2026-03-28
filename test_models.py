#!/usr/bin/env python3
"""Test which Groq models are available"""

import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage

load_dotenv()

MODELS_TO_TEST = [
    "llama-3.2-70b-text",
    "llama-3.2-8b-text",
    "mixtral-8x7b-32768",
    "llama-3.1-70b-versatile",
    "llama-3.1-8b-instant",
    "gemma2-9b-it",
]

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("❌ GROQ_API_KEY not set in .env")
    exit(1)

print("🔍 Testing Groq models...\n")

available_models = []
unavailable_models = []

for model_name in MODELS_TO_TEST:
    try:
        print(f"Testing {model_name}...", end=" ")
        llm = ChatGroq(model=model_name, temperature=0)
        response = llm.invoke([HumanMessage(content="Hello")])
        print("✅ Available")
        available_models.append(model_name)
    except Exception as e:
        error_msg = str(e)
        if "decommissioned" in error_msg:
            print("❌ Decommissioned")
        else:
            print(f"❌ Error: {error_msg[:50]}")
        unavailable_models.append(model_name)

print(f"\n✅ Available models ({len(available_models)}):")
for model in available_models:
    print(f"   • {model}")

print(f"\n❌ Unavailable models ({len(unavailable_models)}):")
for model in unavailable_models:
    print(f"   • {model}")

if available_models:
    print(f"\n💡 Recommendation:")
    print(f"   Update GROQ_MODEL_CANDIDATES in .env:")
    print(f"   GROQ_MODEL_CANDIDATES={','.join(available_models)}")
else:
    print(f"\n⚠️  No models available!")
    print(f"   Check your API key and visit: https://console.groq.com/docs/deprecations")

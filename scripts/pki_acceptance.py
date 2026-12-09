"""Run synthetic acceptance without putting secrets in command history."""
import getpass
import os
import re
from prime_knowledge.provider_acceptance import main

if __name__ == "__main__":
    if not os.environ.get("GEMINI_API_KEY"):
        os.environ["GEMINI_API_KEY"] = getpass.getpass("Gemini API key (hidden): ")
    key = os.environ["GEMINI_API_KEY"].strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,256}", key):
        raise SystemExit("Invalid API key format. Copy the actual key from Google AI Studio.")
    os.environ["GEMINI_API_KEY"] = key
    if not os.environ.get("PKI_GEMINI_MODEL"):
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        models = [m.name for m in client.models.list()
                  if m.name and "gemini" in m.name.lower()
                  and "generateContent" in (m.supported_actions or [])]
        if not models:
            raise SystemExit("No Gemini generation models listed")
        for i, name in enumerate(models, 1):
            print(f"{i}: {name}")
        choice = int(input("Select model number: "))
        if not 1 <= choice <= len(models):
            raise SystemExit("Invalid selection")
        os.environ["PKI_GEMINI_MODEL"] = models[choice-1]
    main()

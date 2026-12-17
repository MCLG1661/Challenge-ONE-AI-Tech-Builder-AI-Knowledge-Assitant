"""Run synthetic acceptance without putting secrets in command history."""
import getpass
import os
from prime_knowledge.provider_acceptance import main

if __name__ == "__main__":
    if not os.environ.get("GEMINI_API_KEY"):
        import tkinter as tk
        from tkinter import simpledialog
        root = tk.Tk()
        root.withdraw()
        try:
            os.environ["GEMINI_API_KEY"] = simpledialog.askstring(
                "Prime Knowledge Intelligence", "Cole a chave Gemini:", show="*", parent=root) or ""
        finally:
            root.destroy()
    key = os.environ["GEMINI_API_KEY"].strip()
    if not key:
        raise SystemExit("API key not provided")
    os.environ["GEMINI_API_KEY"] = key
    if not os.environ.get("PKI_GEMINI_MODEL"):
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        try:
            models = [m.name for m in client.models.list()
                      if m.name and "gemini" in m.name.lower()
                      and "generateContent" in (m.supported_actions or [])]
        except Exception as exc:
            raise SystemExit(f"Gemini model listing failed: {type(exc).__name__}; HTTP status: {getattr(exc, 'code', 'unavailable')}") from None
        if not models:
            raise SystemExit("No Gemini generation models listed")
        for i, name in enumerate(models, 1):
            print(f"{i}: {name}")
        choice = int(input("Select model number: "))
        if not 1 <= choice <= len(models):
            raise SystemExit("Invalid selection")
        os.environ["PKI_GEMINI_MODEL"] = models[choice-1]
    main()

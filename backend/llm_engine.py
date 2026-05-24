"""
llm_engine.py — Local LLM wrapper for Ollama.

Communicates with the Ollama REST API (localhost:11434).
Ollama runs models like Mistral, LLaMA, Gemma completely offline.

Why Ollama:
  - Single command install + model pull
  - REST API identical to OpenAI format (easy integration)
  - Supports CPU and GPU inference
  - Runs mistral:7b-instruct in ~4GB RAM
"""

import requests
from config import OLLAMA_BASE_URL, OLLAMA_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS

OLLAMA_CHAT_URL = f"{OLLAMA_BASE_URL}/api/chat"


def generate(system_prompt: str, user_prompt: str) -> str:
    """
    Send a prompt to Ollama and return the response text.

    Uses the /api/chat endpoint with a system + user message structure.
    Raises a RuntimeError with a user-friendly message on failure.
    """
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "options": {
            "temperature": LLM_TEMPERATURE,
            "num_predict": LLM_MAX_TOKENS,
        },
        "stream": False,   # single-shot response
    }

    try:
        response = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=120)
        response.raise_for_status()
        data = response.json()
        return data["message"]["content"].strip()

    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Cannot connect to Ollama. "
            "Make sure Ollama is running: `ollama serve`"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("Ollama request timed out. The model may be loading.")
    except Exception as e:
        raise RuntimeError(f"LLM error: {e}")


def check_ollama_available() -> bool:
    """Ping Ollama to verify it's running."""
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return r.status_code == 200
    except Exception:
        return False
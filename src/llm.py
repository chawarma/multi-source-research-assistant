"""Thin LLM abstraction: complete(system, user) -> str.

Keeping this behind one interface means the router, the SQL agent and the
synthesizer don't care whether the backend is OpenAI, a local Ollama, or
a fake used in tests.
"""

import requests

from src import config


class OpenAILLM:
    def __init__(self, model=None):
        from openai import OpenAI
        self.client = OpenAI(api_key=config.OPENAI_API_KEY)
        self.model = model or config.OPENAI_CHAT_MODEL

    def complete(self, system, user):
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0,
        )
        return resp.choices[0].message.content.strip()


class OllamaLLM:
    def __init__(self, model=None, base_url=None):
        self.model = model or config.OLLAMA_CHAT_MODEL
        self.base_url = (base_url or config.OLLAMA_BASE_URL).rstrip("/")

    def complete(self, system, user):
        resp = requests.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"].strip()


class FakeLLM:
    """Deterministic stand-in for tests: returns queued responses in order."""

    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []  # (system, user) pairs, handy for asserting prompts

    def complete(self, system, user):
        self.calls.append((system, user))
        if self.responses:
            return self.responses.pop(0)
        return "fake response"


def get_llm():
    if config.LLM_PROVIDER == "ollama":
        return OllamaLLM()
    return OpenAILLM()

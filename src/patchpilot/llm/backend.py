"""Backend LLM optionnel (API compatible OpenAI).

PatchPilot fonctionne à 100 % sans LLM (récupération + règles). Si un
endpoint est configuré (base_url + api_key), le générateur de patchs peut
déléguer la synthèse du diff au LLM en mode few-shot.
"""
from __future__ import annotations

from typing import Optional

from ..config import Settings


class LLMBackend:
    def __init__(self, base_url: str, api_key: str, model: str, timeout_s: int = 60):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s

    # ------------------------------------------------------------------ #
    @classmethod
    def from_settings(cls, settings: Settings) -> Optional["LLMBackend"]:
        if settings.llm_base_url and settings.llm_api_key:
            return cls(
                settings.llm_base_url, settings.llm_api_key, settings.llm_model
            )
        return None

    @property
    def available(self) -> bool:
        return True

    # ------------------------------------------------------------------ #
    def complete(self, system: str, user: str, temperature: float = 0.2) -> str:
        """Appel chat/completions ; lève RuntimeError en cas d'échec."""
        import httpx

        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "temperature": temperature,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=self.timeout_s,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

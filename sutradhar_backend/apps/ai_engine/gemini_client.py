import json
import logging

import requests
from django.conf import settings

logger = logging.getLogger("sutradhar")


class GeminiError(Exception):
    pass


class GeminiClient:
    """Thin REST client for the Gemini generateContent endpoint."""

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout: float | None = None):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL
        self.timeout = timeout or settings.GEMINI_TIMEOUT_SECONDS

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate_json(self, prompt: str) -> str:
        if not self.is_configured:
            raise GeminiError("GEMINI_API_KEY is not configured.")

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
                "maxOutputTokens": 2048,
            },
        }
        try:
            response = requests.post(
                url,
                params={"key": self.api_key},
                json=body,
                timeout=self.timeout,
                headers={"Content-Type": "application/json"},
            )
            response.raise_for_status()
            data = response.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise GeminiError("Gemini returned no candidates.")
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(part.get("text", "") for part in parts)
            if not text.strip():
                raise GeminiError("Gemini returned an empty response.")
            return text
        except requests.RequestException as exc:
            raise GeminiError(f"Gemini request failed: {exc}") from exc
        except (ValueError, KeyError, IndexError) as exc:
            raise GeminiError(f"Unexpected Gemini response shape: {exc}") from exc


def extract_json(text: str) -> dict:
    """Parse model output that may include markdown fences or surrounding prose."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    cleaned = cleaned.strip()
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise GeminiError("Gemini response did not contain a JSON object.")
        try:
            payload = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise GeminiError(f"Gemini response was not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise GeminiError("Gemini response JSON was not an object.")
    return payload
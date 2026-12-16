"""Client Groq commun à la préparation et aux questions documentaires."""
import json

import httpx

from app.config import settings


def enabled():
    return bool(settings.GROQ_API_KEY.strip()) and not settings.DEMO_MODE


def chat_json(instructions, data, *, max_tokens=None):
    payload = {
        "model": settings.GROQ_CHAT_MODEL,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_object"},
    }
    if max_tokens is not None:
        payload["max_completion_tokens"] = max_tokens
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.GROQ_API_KEY.strip()}"},
            json=payload,
        )
        response.raise_for_status()
        try:
            result = json.loads(response.json()["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("Réponse Groq invalide") from exc
    if not isinstance(result, dict):
        raise ValueError("Objet JSON attendu")
    return result

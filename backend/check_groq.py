"""Test volontaire du service réel. Deux appels sur un texte fictif, sans accès à la base."""
import sys

import httpx

from app.config import settings
from app.services import groq
from app.services.agents.enrichment import enrich
from app.services.agents.extractor import extract
from app.services.ai_assistant import ai_assistant_service


def verify():
    if settings.DEMO_MODE:
        raise RuntimeError("Désactiver DEMO_MODE pour utiliser Groq.")
    if not groq.enabled():
        raise RuntimeError("GROQ_API_KEY manque dans le fichier .env à la racine.")
    sentence = "Le financement recherché est de 725 000 DH."
    passage = dict(passage_id="p1", document_id="test", document_name="exemple.pdf",
                   page_number=1, content=sentence)
    response = ai_assistant_service._call_groq(
        "Quel est le montant du financement recherché ?", [passage], "Exemple fictif")
    if (response["mode"] != "groq_live" or not response["is_found_in_dossier"]
            or "725 000 DH" not in response["answer"]
            or response["citations"][0]["quote"] != sentence):
        raise RuntimeError("Groq a répondu, mais la vérification de la citation a échoué.")
    print("Assistant Groq validé avec citation, 725 000 DH, page 1.")

    sources = [("test", "exemple.pdf", {"1": "Nous réparons des vélos électriques. " + sentence})]
    _, mode = enrich(extract(sources), sources, require_groq=True)
    if mode != "Groq et règles locales":
        raise RuntimeError("Préparation non validée par Groq.")
    print("Préparation documentaire validée avec Groq.")


if __name__ == "__main__":
    try:
        verify()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        reason = {401: "clé refusée", 403: "accès refusé", 404: "modèle introuvable",
                  429: "quota ou limite de débit"}.get(status, "vérifier le modèle et le service")
        sys.exit(f"Groq HTTP {status} — {reason}.")
    except httpx.RequestError:
        sys.exit("Groq inaccessible. Vérifier la connexion réseau.")
    except RuntimeError as exc:
        sys.exit(str(exc))
    except (ValueError, KeyError, TypeError, IndexError):
        sys.exit("Réponse Groq invalide ou configuration incorrecte.")

"""Contrôle extractif conservateur. Un identifiant valide seul ne constitue pas une preuve."""
import re

from app.services.vector_search import tokens


def relevant(question, passage):
    query = set(tokens(question))
    content = passage["content"]
    words = set(tokens(content))
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", question))
    if not years.issubset(words):
        return False
    if query & {"montant", "budget", "prix", "cout", "taux", "nombre"} or "combien" in question.casefold():
        if not re.search(r"\d", content):
            return False
    if "brevet" in query and "brevet" not in words:
        return False
    if "chiffre" in query and "affaire" in query and not {"affaire", "revenu", "vente"} & words:
        return False
    if query & {"montant", "financement", "capital"} and not (
        words & {"montant", "financement", "financer", "capital", "levee", "recherche", "fond"}
        or re.search(r"\b(?:DH|MAD|EUR|USD)\b|[€$]", content, re.I)
    ):
        return False
    return True


def normalize(value):
    value = " ".join(value.split()).removesuffix(".")
    # Seule transformation rédactionnelle permise pour une valeur libellée.
    return re.sub(r"^(?:Le montant est de |Montant\s*:\s*)", "Montant : ", value)


def statements(value):
    return [normalize(part) for part in re.split(r"(?<=[.!?])\s+|\n+", value.strip()) if part.strip()]


def supported(question, answer, selected):
    """Chaque phrase doit être entière, sans retirer une négation ou changer une unité."""
    if not selected or not all(relevant(question, p) for p in selected):
        return False
    if normalize(answer) == normalize("\n".join(p["content"] for p in selected)):
        return True
    if any("|" in p["content"] for p in selected):
        return False  # ne pas dissocier les cellules et leur en-tête
    claims = statements(answer)
    sources = [set(statements(p["content"])) for p in selected]
    return (bool(claims) and all(claims)
            and all(any(c in source for source in sources) for c in claims)
            and all(source.intersection(claims) for source in sources))

"""Synthèse extractive. Les valeurs absentes ou ambiguës restent à compléter."""
from app.services.agents.extractor import LABELS

SECTIONS = {
    "Problème": ("problem",),
    "Solution": ("solution", "activity"),
    "Marché": ("market", "region", "sector"),
    "Concurrence": ("competition",),
    "Équipe": ("team",),
    "Finances": ("business_model", "revenue_dh", "forecast", "target_amount_dh"),
    "Utilisation des fonds": ("funds",),
}


def display(key, value):
    if key.endswith("_dh"):
        return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",") + " DH"
    return str(value)


def synthesize(facts):
    supported = {k: f for k, f in facts.items() if f.get("status") == "sourced" and f.get("quote")
                 and f.get("document_id") and f.get("source_page")}

    def compose(keys):
        used = [key for key in keys if key in supported]
        text = " · ".join(f"{LABELS[k]} — {display(k, supported[k]['value'])}" for k in used)
        return {"text": text or "À compléter", "keys": used}

    # Le classement enregistré évite de rappeler Groq lors de la relecture.
    ranked = sorted((fact["summary_rank"], k) for k, fact in supported.items()
                    if "summary_rank" in fact)
    defaults = ["name", "activity" if "activity" in supported else "solution", "region",
                "stage", "revenue_dh", "target_amount_dh"]
    summary = compose([key for _, key in ranked] or defaults)
    sections = {name: compose(keys) for name, keys in SECTIONS.items()}
    return {
        "summary": summary["text"], "summary_keys": summary["keys"], "sections": sections,
        "detailed_description": "\n\n".join(f"{name}\n{row['text']}" for name, row in sections.items()),
        "team_description": supported.get("team", {}).get("value", ""),
    }


def update_suggestions(version, old_facts, result):
    # Une correction manuelle survit aux ajouts de pièces et aux retraitements.
    previous = synthesize(old_facts)
    for field in ("summary", "detailed_description", "team_description"):
        value = getattr(version, field)
        initial = field == "summary" and value and value.startswith("Projet ") and value.endswith(
            (" en cours de préparation.", " en cours de constitution."))
        if not value or initial or value == previous[field]:
            setattr(version, field, result[field])

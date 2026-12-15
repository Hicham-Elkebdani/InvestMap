"""Contrôle de la couverture documentaire et des preuves de la version active."""
import re
from decimal import Decimal

from app.services.agents.extractor import LABELS, MONEY, amount, fold
from app.services.agents.reader import page_text
from app.services.agents.synthesis import display

QUESTIONS = {
    "name": "Quel nom exact figure sur les documents du projet ?",
    "activity": "Quel produit ou service commercialisez-vous ?",
    "sector": "Quel est votre secteur principal ?",
    "region": "Dans quelle région du Maroc le projet est-il implanté ?",
    "team": "Qui sont les fondateurs et quels sont leurs rôles ?",
    "stage": "Quel stade avez-vous atteint et quelle preuve pouvez-vous joindre ?",
    "business_model": "Qui paie votre service et selon quel tarif ?",
    "target_amount_dh": "Quel financement recherchez-vous en DH ?",
    "revenue_dh": "Quel chiffre d’affaires avez-vous réalisé, en DH et sur quel exercice ?",
    "forecast": "Quels revenus prévoyez-vous et pour quelle période ?",
    "problem": "Quel problème du client résolvez-vous ?",
    "solution": "Comment votre solution répond-elle à ce problème ?",
    "market": "Quelle clientèle ciblez-vous et sur quel marché ?",
    "competition": "Quelles solutions concurrentes existent déjà ?",
    "funds": "Comment le financement sera-t-il réparti entre les postes de dépense ?",
}


def completeness(facts):
    count = sum(1 for k in LABELS if facts.get(k, {}).get("status") == "sourced")
    return dict(sourced=count, total=len(LABELS), percent=round(100 * count / len(LABELS)))


def supported(key, fact, pages):
    text = pages.get((fact["document_id"], fact["source_page"]), "")
    quote = fact["quote"]
    if not quote or " ".join(quote.split()) not in " ".join(text.split()):
        return False
    if key.endswith("_dh"):
        return any(amount(m) == fact["value"] for m in MONEY.finditer(fold(quote).replace("\xa0", " ").replace("\u202f", " ")))
    return fold(str(fact["value"])) in fold(quote)


def calculation_errors(text):
    # Montants en DH d’un tableau avec total explicite et répartitions annoncées.
    rows = []
    for line in text.splitlines():
        folded = fold(line)
        if "|" in line:
            match = MONEY.search(folded)
            if match and re.match(r"^total\b", folded):
                total = sum(rows, Decimal(0))
                if len(rows) >= 2 and total != Decimal(str(amount(match))):
                    yield f"Le total indiqué dans « {line} » diffère de la somme des postes ({total:g} DH). Quel montant retenir ?"
                rows = []
            elif match:
                rows.append(Decimal(str(amount(match))))
            else:
                rows = []
        else:
            rows = []
        shares = [Decimal(v.replace(",", ".")) for v in re.findall(r"(\d+(?:[.,]\d+)?)\s*%", line)]
        if len(shares) > 1 and re.search(r"repartition|allocation|usage des fonds|utilisation des fonds", folded):
            total = sum(shares)
            if total != 100:
                yield f"La répartition atteint {total:g} %. Comment corriger les parts pour obtenir 100 % ?"


def audit(facts, sources):
    pages = {(doc, int(n)): page_text(page) for doc, _, data in sources for n, page in data.items()}
    issues = []
    for key, label in LABELS.items():
        fact = facts.get(key)
        reason, question = None, QUESTIONS[key]
        if not fact:
            reason = "missing"
        else:
            evidence = [fact, *fact["alternatives"]]
            if not all(supported(key, item, pages) for item in evidence):
                reason = "unsupported"
                question = f"Quelle page confirme le champ « {label} » ? L’extrait ne suffit pas."
            elif len(evidence) > 1 and key in ("target_amount_dh", "revenue_dh", "region", "stage", "name"):
                reason = "conflict"
                references = [f"{display(key, item['value'])} ({item['document_name']}, p. {item['source_page']})"
                              for item in evidence[:4]]
                question = f"{label} — " + " ou ".join(references) + " ? Quelle valeur faut-il retenir ?"
            elif fact["status"] == "uncertain":
                reason = "uncertain"
            if reason:
                fact["status"] = "uncertain"
        if reason:
            issues.append(dict(field=key, label=label, issue=reason, question=question))
    for doc, name, data in sources:
        for number in data:
            for error in calculation_errors(pages[doc, int(number)]):
                issues.append(dict(field="funds", label="Calcul", issue="calculation",
                                   question=f"{name}, p. {number} — {error}"))
                if "funds" in facts:
                    facts["funds"]["status"] = "uncertain"
    issues.sort(key=lambda item: item["issue"] == "missing")
    return issues

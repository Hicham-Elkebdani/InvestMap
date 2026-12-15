"""Extraction française par libellé et contexte, sans valeur de démonstration."""
import re
import unicodedata

from app.services.agents.reader import page_text

LABELS = {
    "name": "Nom du projet", "activity": "Activité", "sector": "Secteur", "region": "Région",
    "team": "Équipe", "stage": "Stade", "business_model": "Modèle économique",
    "target_amount_dh": "Financement recherché", "revenue_dh": "Chiffre d’affaires",
    "forecast": "Prévisions", "problem": "Problème", "solution": "Solution",
    "market": "Marché", "competition": "Concurrence", "funds": "Utilisation des fonds",
}
LABEL_PATTERNS = {
    "name": r"nom(?: du projet)?|projet|entreprise|raison sociale",
    "activity": r"activite(?: principale)?|description de l.activite",
    "sector": r"secteur(?: d.activite)?|industrie",
    "region": r"region(?: d.implantation)?|implantation",
    "team": r"equipe(?: fondatrice)?|fondateurs?|cofondateurs?|equipe dirigeante",
    "stage": r"stade(?: d.avancement)?|maturite|avancement",
    "business_model": r"modele (?:economique|d.affaires)|business model|monetisation",
    "forecast": r"previsions?(?: financieres?)?|projections?|ca previsionnel|objectifs? financiers?",
    "problem": r"probleme|problematique|besoin client",
    "solution": r"solution(?: technique| proposee)?|produit",
    "market": r"marche(?: cible)?|clients? cibles?",
    "competition": r"concurrence|concurrents?",
    "funds": r"(?:emploi|utilisation|repartition|allocation|usage|affectation) (?:des fonds|du financement)",
}
REGIONS = ("Fès-Meknès", "Casablanca-Settat", "Rabat-Salé-Kénitra", "Souss-Massa",
           "Marrakech-Safi", "Tanger-Tétouan-Al Hoceïma", "Drâa-Tafilalet",
           "Béni Mellal-Khénifra", "Oriental", "Guelmim-Oued Noun", "Laâyoune-Sakia El Hamra",
           "Dakhla-Oued Ed-Dahab")
SECTORS = ("AgriTech", "Fintech", "GreenTech", "Santé", "Énergie Renouvelable", "Logistique", "Tourisme")
MONEY = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ .]\d{3})+|\d+)(?:[,.](\d{1,2}))?\s*(millions? (?:de )?|[km])?\s*(?:dh|mad|dirhams?)\b")
METRIC = re.compile(
    r"\b(?P<forecast>previsions?|previsionnel(?:le)?|projections?|objectif|prevu|projete)"
    r"|\b(?P<revenue_dh>chiffre d.affaires?|ca\b|revenus?|ventes)"
    r"|\b(?P<target_amount_dh>financement recherche|montant recherche|levee de fonds|"
    r"recherch(?:e|ons)\b|souhaite lever|sollicite|besoin (?:de|en) financement|"
    r"financement(?: demande| sollicite)?|fonds recherches|a lever)"
    r"|\b(?P<other>cout|depenses?|charges?|benefice|capital social|budget|resultat|investissement initial)\b"
)
UNCERTAIN = re.compile(r"\b(?:environ|a confirmer|incertain|entre|potentiel|approximatif|estime)\b")


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower().replace("’", "'"))
                   if not unicodedata.combining(c))


def amount(match):
    units, decimals, prefix = match.groups()
    value = float(units.replace(" ", "").replace(".", "") + "." + (decimals or "0"))
    return value * (1000 if prefix == "k" else 1_000_000 if prefix else 1)


def extract(sources):
    candidates = {key: [] for key in LABELS}
    for doc_id, filename, pages in sources:
        for number, page in pages.items():
            previous = ""
            for raw in page_text(page).splitlines():
                line = raw.strip()
                if not line:
                    continue
                normalized = fold(line).replace("\xa0", " ").replace("\u202f", " ")

                def add(key, value, quote=line, uncertain=False):
                    candidates[key].append(dict(value=value, document_id=doc_id, document_name=filename,
                                                source_page=int(number), quote=quote, uncertain=uncertain))

                for key, pattern in LABEL_PATTERNS.items():
                    label = re.match(rf"^(?:{pattern})\s*[:|–-]+\s*(?:\|\s*)?", normalized)
                    if label and line[label.end():].strip():
                        value = line[label.end():].strip()
                        add(key, value, uncertain=bool(UNCERTAIN.search(normalized) or "?" in value))
                    elif previous and re.fullmatch(rf"(?:{pattern})[ :|]*", fold(previous)):
                        add(key, line, previous + "\n" + line)
                for key, values in (("region", REGIONS), ("sector", SECTORS)):
                    if not candidates[key]:
                        for value in values:
                            if re.search(rf"\b{re.escape(fold(value))}\b", normalized):
                                add(key, value)
                                break

                for sentence in re.split(r"[;!?]|\.(?=\s)", normalized):
                    metrics = list(METRIC.finditer(sentence))
                    for money in MONEY.finditer(sentence):
                        before = [m for m in metrics if m.end() <= money.start()]
                        metric = before[-1] if before else next(iter(metrics), None)
                        quote = line
                        if not metric and previous and len(previous) < 65 and not MONEY.search(fold(previous)):
                            metric = METRIC.search(fold(previous))
                            if metric:
                                quote = previous + "\n" + line
                        if metric is None or metric.lastgroup == "other":
                            continue
                        key = metric.lastgroup
                        if key == "forecast" or (key == "revenue_dh" and re.search(
                                r"\b(prevision|projection|objectif|prevu|projete)", sentence)):
                            if not candidates["forecast"]:
                                add("forecast", line, quote)
                        else:
                            add(key, amount(money), quote, bool(UNCERTAIN.search(sentence)))
                previous = line

    facts = {}
    for key, matches in candidates.items():
        if not matches:
            continue
        first = matches[0]
        alternatives = [m for m in matches[1:] if m["value"] != first["value"]]
        uncertain = first["uncertain"] or (bool(alternatives) and key in ("target_amount_dh", "revenue_dh", "region", "stage", "name"))
        facts[key] = dict(first, label=LABELS[key], alternatives=alternatives,
                          status="uncertain" if uncertain else "sourced")
    return facts

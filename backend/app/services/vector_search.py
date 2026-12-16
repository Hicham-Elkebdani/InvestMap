"""Recherche locale des passages, limitée à la version autorisée."""
import logging
import math
import re
import unicodedata
from collections import Counter
from typing import Any, Dict, List

from sqlalchemy.orm import Session, defer

from app.services.semantic import scope, semantic_scores
from app.models.passage import Passage


STOP_WORDS = set(
    "quel quelle quels quelles est sont le la les de des du dans pour avec sur un une "
    "et ou qui que quoi comment combien projet dossier document page information "
    "par peut on nous vous me dire moi propose informations il elle ils elles ce cette ces son sa ses au aux a t en y".split()
)
SYNONYMS = {
    "capital": {"financement", "financer", "montant", "levee", "recherche"},
    "financement": {"financer", "montant", "levee", "capital"},
    "montant": {"financement", "financer", "levee", "capital"},
    "fondateur": {"equipe", "cofondateur"},
    "equipe": {"fondateur", "cofondateur"},
    "technologie": {"solution", "technique"},
    "solution": {"technologie", "technique"},
}


def tokens(value: str) -> List[str]:
    normalized = unicodedata.normalize("NFKD", value.lower())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    return [
        word.rstrip("sx")
        for word in re.findall(r"[a-z0-9]+", normalized)
        if len(word) > 2 and word not in STOP_WORDS
    ]


def rerank(query, candidates):
    """Conserver les scores de fusion et privilégier une réponse précise dans le texte."""
    terms = set(tokens(query))
    numeric = bool(terms & {"montant", "budget", "cout", "capital", "financement",
                            "chiffre", "revenu", "prix", "taux", "nombre", "annee"})
    numeric |= "combien" in query.casefold()
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", query))

    def rank(item):
        content = item["content"]
        words = tokens(content)
        hits = set(words) & terms
        adjacent = any(a in hits and b in hits and a != b for a, b in zip(words, words[1:]))
        score = item["score"] * 30 + item.get("semantic", 0)
        score += len(hits) / max(len(terms), 1) + 0.25 * adjacent
        if numeric:
            score += 1.25 * bool(re.search(r"\d", content))
        if years:
            score += len(years.intersection(words)) / len(years)
        return score

    return sorted(candidates, key=rank, reverse=True)


class VectorSearchService:
    def search_passages(
        self, db: Session, project_id: str, version_id: str, query: str, limit: int = 5,
        *, reranking: bool = True
    ) -> List[Dict[str, Any]]:
        if limit <= 0 or not query.strip():
            return []
        rows = (scope(db, project_id, version_id)
                .options(defer(Passage.embedding_json)).order_by(Passage.id).all())
        if not rows:
            return []

        query_terms = set(tokens(query))
        document_terms = set().union(*(set(tokens(name)) for _, name in rows))
        # Ne pas écarter une rubrique simplement parce que le fichier porte son nom.
        if query_terms - document_terms:
            query_terms -= document_terms - SYNONYMS.keys()
        expanded = set(query_terms)
        for term in query_terms:
            expanded.update(SYNONYMS.get(term, ()))
        corpus = [set(tokens(f"{passage.section_title or ''} {passage.content}")) for passage, _ in rows]
        frequencies = Counter(term for terms in corpus for term in terms)

        lexical = {}
        for (passage, name), terms in zip(rows, corpus):
            matches = expanded & terms
            score = sum(
                math.log(1 + len(rows) / frequencies[term])
                * (1 if term in query_terms else 0.5)
                for term in matches
            )
            if score <= 0:
                continue
            lexical[passage.id] = score

        depth = max(limit * 4, 16)
        semantic = semantic_scores(db, project_id, version_id, query, depth)
        scores = Counter()
        for channel in (lexical, semantic):
            ranked = sorted(channel, key=lambda pid: (-channel[pid], pid))[:depth]
            for rank, pid in enumerate(ranked, 1):
                scores[pid] += 1 / (60 + rank)

        # L'intersection finale protège aussi contre un candidat hors périmètre.
        scored = []
        for passage, name in rows:
            if passage.id not in scores:
                continue
            scored.append({
                "section": passage.section_title,
                "header_page": passage.header_page,
                "semantic": semantic.get(passage.id, 0),
                "lexical": lexical.get(passage.id, 0),
                "passage_id": passage.id,
                "document_id": passage.document_id,
                "document_name": name,
                "page_number": passage.page_number,
                "content": passage.content,
                "score": scores[passage.id],
            })
        scored.sort(key=lambda item: item["score"], reverse=True)
        if reranking and len(scored) > 1:
            try:
                scored = rerank(query, scored)
            except Exception:
                logging.warning("Reclassement indisponible, conservation du classement hybride")
        return scored[:limit]


vector_search_service = VectorSearchService()

import pytest

from app.services.ai_assistant import ai_assistant_service
from app.services.grounding import relevant, supported


@pytest.mark.parametrize("answer", [
    "Le montant est de 9 millions.",
    "Montant : 500 000 USD",
    "Montant : 500 000 DH. Le brevet est validé.",
    "Montant : 500 000 DH par mois.",
    "Montant : -500 000 DH",
])
def test_forged_claim_with_valid_id(monkeypatch, answer):
    monkeypatch.setattr("app.services.groq.chat_json", lambda *_: {
        "answer": answer, "passage_ids": ["id"], "found": True})
    result = ai_assistant_service._call_groq("Quel montant ?", [
        dict(passage_id="id", page_number=1, content="Montant : 500 000 DH")
    ], "Projet")
    assert not result["is_found_in_dossier"] and not result["citations"]
    assert "insuffisamment" in result["answer"]


def test_whole_statements_and_numeric_evidence():
    first = {"content": "La société ne possède pas de brevet."}
    second = {"content": "La production commence en 2026."}
    assert not supported("Brevets ?", "La société possède un brevet.", [first])
    assert supported("Situation ?", first["content"] + " " + second["content"], [first, second])
    assert not relevant("Quel montant ?", first)
    assert not relevant("Quelle production en 2025 ?", second)
    assert not supported("Budget ?", "10 DH", [{"content": "Budget | Total\nStock | 10 DH"}])

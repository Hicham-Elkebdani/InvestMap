"""Parcours de publication sur les fichiers et la base temporaires de conftest."""
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.passage import Passage
from app.services.seed_data import seed_database

PROJECT = "proj-smartdrop-fes-001"
PATH = "/api/projects/" + PROJECT
REVIEW = "/api/admin/projects/" + PROJECT + "/review"
OLD_DOC = "doc-smartdrop-bp-001"


@pytest.fixture
def users():
    seed_database(force_reset=True)
    client = TestClient(app)

    def login(role):
        result = client.post("/api/auth/login", json={"email": role + "@investmap.ma"})
        return {"Authorization": "Bearer " + result.raise_for_status().json()["access_token"]}

    return SimpleNamespace(client=client, owner=login("porteur"), investor=login("investisseur"),
                           admin=login("admin"))


def pdf(text):
    data = BytesIO()
    canvas = Canvas(data)
    canvas.drawString(45, 730, text)
    canvas.save()
    return data.getvalue()


def upload(users, text, replace=None):
    fields = {"project_id": PROJECT}
    if replace:
        fields["replace_id"] = replace
    response = users.client.post("/api/documents/upload", headers=users.owner, data=fields,
                                 files={"file": ("plan.pdf", pdf(text), "application/pdf")})
    return response.raise_for_status().json()["document_id"]


def ask(users, question, headers):
    return users.client.post("/api/assistant/ask", headers=headers,
                             json={"project_id": PROJECT, "question": question})


def test_cover_and_archive(users):
    c = users.client
    payload = {"title": "Transport", "region": "Oriental", "sector": "Logistique"}
    project = c.post("/api/projects", headers=users.owner, json=payload).raise_for_status().json()
    path = "/api/projects/" + project["id"]
    c.put(path + "/version", headers=users.owner, json={"title": "Transport Atlas"}).raise_for_status()
    previews = []
    for color in ("red", "blue"):
        image = BytesIO()
        Image.new("RGB", (10, 10), color).save(image, "PNG")
        files = {"file": ("photo.png", image.getvalue(), "image/png")}
        assert c.post(path + "/cover", headers=users.investor, files=files).status_code == 403
        c.post(path + "/cover", headers=users.owner, files=files).raise_for_status()
        link = c.get(path, headers=users.owner).json()["image_url"]
        previews.append(c.get(link).raise_for_status().content)
    assert previews[0] != previews[1]
    assert c.get(path + "/cover").status_code == 404
    c.post(path + "/submit", headers=users.owner).raise_for_status()
    c.post("/api/admin/projects/" + project["id"] + "/review", headers=users.admin,
           json={"decision": "approve"}).raise_for_status()
    assert c.get(path).json()["title"] == "Transport Atlas"
    assert c.get(path + "/cover").content == previews[1]
    assert c.post(path + "/archive", headers=users.investor).status_code == 403
    c.post(path + "/archive", headers=users.owner).raise_for_status()
    assert c.get(path + "/cover").status_code == 404
    assert c.get(path).status_code == 403
    assert all(p["id"] != project["id"] for p in c.get("/api/projects").json())
    assert c.post(path + "/submit", headers=users.owner).status_code == 409


def test_multiple_pdfs_and_retired_sources(users):
    c = users.client
    first = upload(users, "Une plateforme de distribution frigorifique.")
    second = upload(users, "Le partenaire assure le cabotage.")
    for word, doc in [("frigorifique", first), ("cabotage", second)]:
        answer = ask(users, word, users.owner).raise_for_status().json()
        assert answer["citations"][0]["document_id"] == doc
    third = upload(users, "Stockage sous atmosphère contrôlée.", replace=first)
    c.post(f"/api/documents/{third}/reprocess", headers=users.owner).raise_for_status()
    with SessionLocal() as db:
        assert db.query(Passage).filter_by(document_id=third).count() == 1
    c.delete(f"/api/documents/{second}", headers=users.owner).raise_for_status()
    for word in ("frigorifique", "cabotage"):
        assert not ask(users, word, users.owner).json()["is_found_in_dossier"]
    view = c.get(PATH, headers=users.owner).json()
    history = {doc["id"]: doc["processing_status"] for doc in view["document_history"]}
    assert history[first] == "replaced" and history[second] == "removed"
    assert c.post(f"/api/documents/{second}/reprocess", headers=users.owner).status_code == 409
    assert c.get(PATH, headers=users.investor).json()["document_history"] == []


def test_published_filters_pdf_and_rag_switch_together(users):
    c = users.client
    new = upload(users, "Le financement recherché est de 900 000 DH pour le fret.", replace=OLD_DOC)
    draft = dict(region="Oriental", sector="Logistique", target_amount_dh=900000)
    c.put(PATH + "/version", headers=users.owner, json=draft).raise_for_status()

    def check(amount, region, sector, doc):
        filters = dict(min_amount=amount, max_amount=amount, region=region, sector=sector)
        assert PROJECT in [p["id"] for p in c.get("/api/projects", params=filters).json()]
        view = c.get(PATH, headers=users.investor).raise_for_status().json()
        assert (view["region"], view["sector"], view["target_amount_dh"]) == (region, sector, amount)
        assert [d["id"] for d in view["documents"]] == [doc]
        answer = ask(users, "Quel financement ?", users.investor).raise_for_status().json()
        assert answer["citations"][0]["document_id"] == doc
        assert str(amount) in answer["answer"].replace(" ", "")
        other = OLD_DOC if doc == new else new
        assert c.get(f"/api/documents/{other}/signed-link", headers=users.investor).status_code == 403

    check(800000, "Fès-Meknès", "AgriTech", OLD_DOC)
    c.post(PATH + "/submit", headers=users.owner).raise_for_status()
    check(800000, "Fès-Meknès", "AgriTech", OLD_DOC)
    c.post(REVIEW, headers=users.admin, json={"decision": "approve"}).raise_for_status()
    check(900000, "Oriental", "Logistique", new)
    c.post(PATH + "/archive", headers=users.owner).raise_for_status()
    assert ask(users, "Quel financement ?", users.investor).status_code == 403
    assert c.get(f"/api/documents/{new}/signed-link", headers=users.investor).status_code == 403


def test_return_correction_resubmission_and_audit(users):
    c = users.client
    version = PATH + "/version"
    submit = PATH + "/submit"
    approve = {"decision": "approve"}
    assert c.post(REVIEW, headers=users.admin, json=approve).status_code == 409
    c.put(version, headers=users.owner, json={"summary": "Nouvelle fiche"}).raise_for_status()
    submitted = c.post(submit, headers=users.owner).raise_for_status().json()
    first = submitted["review_history"][0]["id"]
    assert c.post(submit, headers=users.owner).status_code == 409
    assert c.put(version, headers=users.owner, json={"summary": "Modification"}).status_code == 409
    assert c.post(REVIEW, headers=users.admin, json={"decision": "request_changes"}).status_code == 400
    reason = "Préciser la capacité de stockage."
    c.post(REVIEW, headers=users.admin, json={"decision": "request_changes",
                                            "admin_notes": reason}).raise_for_status()
    assert c.get(PATH, headers=users.owner).json()["current_version"]["admin_notes"] == reason
    assert not c.get(PATH, headers=users.investor).json()["review_history"]
    assert c.post(submit, headers=users.owner).status_code == 409
    c.put(version, headers=users.owner, json={"summary": "Capacité de 30 palettes."}).raise_for_status()
    submitted = c.post(submit, headers=users.owner).raise_for_status().json()
    assert c.post(REVIEW, headers=users.admin, json={**approve, "submission_id": first}).status_code == 409
    c.post(REVIEW, headers=users.admin, json={**approve,
           "submission_id": submitted["review_history"][0]["id"]}).raise_for_status()
    history = c.get(PATH, headers=users.owner).json()["review_history"]
    assert [e["action"] for e in history[:5]] == [
        "project_approve", "project_submitted", "project_corrected",
        "project_request_changes", "project_submitted"]
    assert history[0]["actor_id"] != history[1]["actor_id"]
    assert all(e["created_at"] and e["actor_id"] for e in history)
    assert c.get(PATH).json()["current_version"]["summary"] == "Capacité de 30 palettes."


def test_private_reel_review_replacement_and_withdrawal(users):
    c = users.client
    data = (settings.STORAGE_PATH / "reels" / "smartdrop_reel.mp4").read_bytes()
    response = c.post("/api/reels/upload", headers=users.owner, data={"project_id": PROJECT, "title": "Pitch"},
                      files={"file": ("pitch.mp4", data, "video/mp4")}).raise_for_status()
    reel = response.json()["id"]
    path = "/api/reels/" + reel
    review = "/api/admin/reels/" + reel + "/review"

    def feed():
        return [r["id"] for r in c.get("/api/reels/feed").json() if r["project_id"] == PROJECT]

    c.post(path + "/submit", headers=users.owner).raise_for_status()
    assert c.get(path + "/preview").status_code == 401
    assert c.get(path + "/preview", headers=users.investor).status_code == 403
    assert c.get(path + "/preview", headers=users.admin).content == data
    assert c.get(path + "/stream").status_code == 403
    assert c.post(review, headers=users.admin, json={"decision": "reject"}).status_code == 400
    reason = "Corriger le sous-titre."
    c.post(review, headers=users.admin, json={"decision": "reject", "admin_notes": reason}).raise_for_status()
    owned = c.get(PATH, headers=users.owner).json()["managed_reels"]
    assert next(r for r in owned if r["id"] == reel)["admin_notes"] == reason
    assert feed() == ["reel-smartdrop-001"]
    c.post(path + "/submit", headers=users.owner).raise_for_status()
    c.post(review, headers=users.admin, json={"decision": "approve"}).raise_for_status()
    assert feed() == [reel]
    assert c.get(path + "/stream").content == data
    c.post(review, headers=users.admin, json={"decision": "withdraw"}).raise_for_status()
    assert not feed()
    assert c.get(path + "/stream").status_code == 403

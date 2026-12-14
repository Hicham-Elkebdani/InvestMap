from io import BytesIO
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.main import app
from app.services.seed_data import seed_database


def test_investor_review_is_private_and_bound_to_revision():
    seed_database(force_reset=True)
    client = TestClient(app)
    def login(name):
        session = client.post("/api/auth/login", json={"email": name + "@investmap.ma"}).json()
        return {"Authorization": "Bearer " + session["access_token"]}, session["user"]["id"]

    investor, uid = login("investisseur_pending")
    admin, _ = login("admin")
    other, _ = login("investisseur")
    owner, _ = login("porteur")
    path = "/api/profile/verification"
    review = "/api/admin/investors/" + uid + "/validate"
    def upload(headers, width=100):
        stream = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=width, height=100)
        writer.write(stream)
        return client.post(path, files={"file": ("test.pdf", stream.getvalue())}, headers=headers)

    assert upload(owner).status_code == 403
    assert client.post(path, files={"file": ("test.pdf", b"invalid")}, headers=investor).status_code == 400
    first = upload(investor).json()
    assert first["status"] == "pending"
    assert upload(investor).status_code == 409
    link = path + "/" + uid + "/" + first["revision"]
    for headers, expected in [({}, 401), (owner, 403), (other, 403), (investor, 200), (admin, 200)]:
        assert client.get(link, headers=headers).status_code == expected
    assert client.get("/api/admin/investors", headers=admin).status_code == 200
    data = dict(revision=first["revision"], status="rejected", notes=" ")
    assert client.post(review, json=data, headers=admin).status_code == 400
    data["notes"] = "Merci de joindre la seconde page."
    assert client.post(review, json=data, headers=investor).status_code == 403
    assert client.post(review, json=data, headers=admin).status_code == 200
    assert client.get(path, headers=investor).json()["reason"] == data["notes"]
    second = upload(investor, 200).json()
    assert second["status"] == "pending" and not second["reason"]
    assert client.get(link, headers=admin).status_code == 404
    assert client.post(review, json=data, headers=admin).status_code == 409
    data.update(status="validated", revision=second["revision"], notes="Dossier complet")
    assert client.post(review, json=data, headers=admin).status_code == 200
    assert client.get(path, headers=investor).json()["status"] == "validated"
    assert upload(investor).status_code == 409

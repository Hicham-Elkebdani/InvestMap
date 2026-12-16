from test_phase_2 import users, PROJECT
from app.database import SessionLocal
from app.models.project import Project

ROOT = "/api/workspace/selections"
FAV = ROOT + "/favorite/" + PROJECT


def test_favorites_are_personal_and_idempotent(users):
    c = users.client
    assert c.put(FAV).status_code in (401, 403)
    for headers in (users.investor, users.owner, users.investor):
        c.put(FAV, headers=headers).raise_for_status()
    token = c.post("/api/auth/login", json={"email": "investisseur@investmap.ma"}).json()["access_token"]
    again = {"Authorization": "Bearer " + token}
    assert [p["id"] for p in c.get(ROOT, headers=again).json()] == [PROJECT]
    c.delete(FAV, headers=again).raise_for_status()
    assert c.get(ROOT, headers=again).json() == []
    assert c.get(ROOT, headers=users.owner).json()[0]["id"] == PROJECT
    with SessionLocal() as db:
        db.get(Project, PROJECT).status = "withdrawn"
        db.commit()
    assert c.get(ROOT, headers=users.owner).json() == []
    assert c.put(FAV, headers=again).status_code == 404

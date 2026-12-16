from test_phase_2 import users, PROJECT
from app.database import SessionLocal
from app.models.project import Project
from app.models.version import ProjectVersion


def test_compare_public_data_and_preserve_unknown_amount(users):
    c = users.client
    path = "/api/workspace/selections"
    with SessionLocal() as db:
        first = db.get(Project, PROJECT)
        second = db.query(Project).filter(Project.id != PROJECT, Project.status == "published",
                                          Project.versions.any(ProjectVersion.status == "published")).first()
        first.target_amount_dh = None
        second.target_amount_dh = 0
        ids = first.id, second.id
        db.commit()
    c.put("/api/projects/" + PROJECT + "/version", headers=users.owner,
          json={"sector": "Privé", "target_amount_dh": 1000}).raise_for_status()
    for pid in ids:
        c.put(path + "/comparison/" + pid, headers=users.investor).raise_for_status()
    rows = c.get(path, headers=users.investor).json()
    assert {r["id"]: r["target_amount_dh"] for r in rows} == {ids[0]: None, ids[1]: 0}
    assert all(r["sector"] != "Privé" and set(r) == {
        "id", "region", "sector", "stage", "title", "target_amount_dh", "kind"
    } for r in rows)
    assert c.get(path, headers=users.admin).json() == []


def test_blank_funding_and_explicit_zero(users):
    c = users.client
    row = c.post("/api/projects", headers=users.owner, json={
        "title": "Test", "region": "Oriental", "sector": "Santé"
    }).raise_for_status().json()
    assert row["target_amount_dh"] is None
    for value in (0, None):
        updated = c.put("/api/projects/" + row["id"] + "/version", headers=users.owner,
                        json={"target_amount_dh": value}).raise_for_status().json()
        assert updated["target_amount_dh"] == value

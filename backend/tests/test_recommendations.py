from test_phase_2 import users, PROJECT
from app.database import SessionLocal
from app.models.project import Project


def test_rank_by_explicit_preferences_and_fallback(users):
    c = users.client
    path = "/api/workspace/recommendations"
    assert c.get(path, headers=users.owner).status_code == 403
    with SessionLocal() as db:
        p = db.get(Project, PROJECT)
        filters = dict(sector=p.sector, region=p.region, stage=p.stage, ceiling=p.target_amount_dh)
        db.add(Project(id="private", title="Secret", owner_id=p.owner_id, sector=p.sector, region=p.region))
        db.commit()
    initial = c.get(path, headers=users.investor).raise_for_status().json()
    assert not initial["personalized"] and initial["projects"]
    ranked = c.put(path, headers=users.investor, json=filters).raise_for_status().json()
    assert ranked["personalized"]
    assert ranked["projects"][0]["id"] == PROJECT
    assert len(ranked["projects"][0]["reasons"]) == 4
    assert all(x["id"] != "private" for x in initial["projects"] + ranked["projects"])
    assert c.get(path, headers=users.investor).json() == ranked
    assert c.put(path, headers=users.investor, json={"ceiling": -1}).status_code == 422

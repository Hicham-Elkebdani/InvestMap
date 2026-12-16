from test_phase_2 import users, PROJECT
from app.database import SessionLocal
from app.models.contact_request import Message
from app.services.notifications import publish


def test_replay_and_read_state_are_personal(users):
    c = users.client
    base = "/api/contact-requests/"
    inbox = "/api/workspace/notifications"
    req = c.get(base + "my", headers=users.investor).json()[0]
    c.post(base + req["id"] + "/respond", headers=users.owner, json={"status": "accepted"}).raise_for_status()
    result = c.post(base + req["id"] + "/messages", headers=users.investor,
                    json={"body": "Secret"}).raise_for_status().json()
    with SessionLocal() as db:
        message = db.get(Message, result["id"])
        publish(db.connection(), message)
        db.commit()
    rows = c.get(inbox, headers=users.owner).json()
    assert len(rows) == 1 and "Secret" not in rows[0]["label"]
    note = inbox + "/" + rows[0]["id"]
    assert not rows[0]["is_read"]
    assert c.put(note, headers=users.investor, json={"is_read": True}).status_code == 404
    c.put(note, headers=users.owner, json={"is_read": True}).raise_for_status()
    token = c.post("/api/auth/login", json={"email": "porteur@investmap.ma"}).json()["access_token"]
    assert c.get(inbox, headers={"Authorization": "Bearer " + token}).json()[0]["is_read"]
    assert not c.get(inbox, headers=users.investor).json()[0]["is_read"]
    c.put(note, headers=users.owner, json={"is_read": False}).raise_for_status()
    assert not c.get(inbox, headers=users.owner).json()[0]["is_read"]


def test_review_events_reach_admin_and_owner(users):
    c = users.client
    inbox = "/api/workspace/notifications"
    payload = dict(title="Nouveau dossier", region="Oriental", sector="Santé")
    pid = c.post("/api/projects", headers=users.owner, json=payload).json()["id"]
    c.post("/api/projects/" + pid + "/submit", headers=users.owner).raise_for_status()
    assert len(c.get(inbox, headers=users.admin).json()) == 1
    c.post("/api/admin/projects/" + pid + "/review", headers=users.admin,
           json={"decision": "request_changes", "admin_notes": "Préciser le montant"}).raise_for_status()
    assert "Corrections" in c.get(inbox, headers=users.owner).json()[0]["label"]
    assert c.get(inbox, headers=users.investor).json() == []

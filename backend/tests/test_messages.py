import pytest
from test_phase_2 import users


@pytest.mark.parametrize("decision", ["accepted", "rejected"])
def test_two_participants_only_after_acceptance(users, decision):
    c = users.client
    base = "/api/contact-requests"
    row = c.get(base + "/my", headers=users.investor).json()[0]
    path = base + "/" + row["id"]
    messages = path + "/messages"
    data = {"body": " Bonjour "}
    assert c.get(messages, headers=users.investor).status_code == 409
    assert c.post(messages, headers=users.owner, json=data).status_code == 409
    assert c.post(path + "/respond", headers=users.admin, json={"status": decision}).status_code == 403
    c.post(path + "/respond", headers=users.owner, json={"status": decision}).raise_for_status()
    assert c.post(path + "/respond", headers=users.owner, json={"status": "accepted"}).status_code == 409
    if decision == "rejected":
        assert c.get(messages, headers=users.owner).status_code == 409
        assert c.post(messages, headers=users.investor, json=data).status_code == 409
        return
    assert c.post(messages, headers=users.owner, json={"body": " "}).status_code == 422
    for headers in [users.owner, users.investor]:
        assert c.post(messages, headers=headers, json=data).status_code == 201
    assert [m["mine"] for m in c.get(messages, headers=users.investor).json()] == [False, True]
    assert c.get(messages, headers=users.owner).json()[0]["body"] == "Bonjour"
    token = c.post("/api/auth/login", json={"email": "investisseur_pending@investmap.ma"}).json()["access_token"]
    for headers in [users.admin, {"Authorization": "Bearer " + token}]:
        assert c.get(messages, headers=headers).status_code == 403
        assert c.post(messages, headers=headers, json=data).status_code == 403

# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""View-only sharing of Home chats and projects (audit F1)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from common import user_store
from services import chat_store
from services.chat_store import ChatAccessError, LocalChatStore

OWNER = "owner@example.com"
FRIEND = "friend@example.com"
STRANGER = "stranger@example.com"
GONE = "gone@example.com"


@pytest.fixture
def store(tmp_path, monkeypatch):
    s = LocalChatStore(str(tmp_path))
    chat_store.set_store(s)
    monkeypatch.setattr(chat_store, "_mocked", lambda: True)
    users = user_store.FileUserStore(tmp_path / "users.json")
    for email, name in (
        (OWNER, "Olive Owner"),
        (FRIEND, "Fran Friend"),
        (STRANGER, "Sam Stranger"),
        (GONE, "Gail Gone"),
    ):
        users.create(
            email=email,
            name=name,
            role=user_store.ROLE_USER,
            password="pw-for-tests-only-123",
        )
    users.update(GONE, active=False)
    user_store.set_user_store(users)
    yield s
    chat_store.set_store(None)
    user_store.set_user_store(None)


def client_for(email):
    from routers import chats_router

    app = FastAPI()

    @app.middleware("http")
    async def who(request, call_next):
        request.scope["MESOP_USER_EMAIL"] = email
        return await call_next(request)

    app.include_router(chats_router.router)
    return TestClient(app)


def msg(text):
    return {"role": "user", "text": text}


# -- store ------------------------------------------------------------------


def test_store_share_view_unshare(store):
    chat = store.save_chat({"title": "Brief", "messages": [msg("hi")]}, OWNER)
    assert store.view_chat(chat["id"], FRIEND) is None
    store.share(chat_store.CHATS, chat["id"], OWNER, "Friend@Example.com ")
    assert store.view_chat(chat["id"], FRIEND)["title"] == "Brief"
    assert store.view_chat(chat["id"], STRANGER) is None
    # get_chat stays owner-only: the friend can read but not write.
    assert store.get_chat(chat["id"], FRIEND) is None
    with pytest.raises(ChatAccessError):
        store.save_chat({"id": chat["id"], "title": "Mine now"}, FRIEND)
    store.unshare(chat_store.CHATS, chat["id"], OWNER, FRIEND)
    assert store.view_chat(chat["id"], FRIEND) is None


def test_saves_keep_shared_with_and_ignore_the_client(store):
    chat = store.save_chat({"title": "A"}, OWNER)
    store.share(chat_store.CHATS, chat["id"], OWNER, FRIEND)
    saved = store.save_chat(
        {"id": chat["id"], "title": "B", "shared_with": [STRANGER]}, OWNER
    )
    assert saved["shared_with"] == [FRIEND]
    fresh = store.save_chat({"title": "C", "shared_with": [STRANGER]}, OWNER)
    assert fresh["shared_with"] == []


def test_only_the_owner_can_share(store):
    chat = store.save_chat({"title": "A"}, OWNER)
    with pytest.raises(ChatAccessError):
        store.share(chat_store.CHATS, chat["id"], FRIEND, STRANGER)
    with pytest.raises(ValueError):
        store.share(chat_store.CHATS, chat["id"], OWNER, OWNER)


def test_shared_project_exposes_its_chats(store):
    project = store.save_project({"name": "Client X"}, OWNER)
    inside = store.save_chat({"title": "In", "project_id": project["id"]}, OWNER)
    outside = store.save_chat({"title": "Out"}, OWNER)
    store.share(chat_store.PROJECTS, project["id"], OWNER, FRIEND)
    assert store.view_project(project["id"], FRIEND)["name"] == "Client X"
    assert store.view_chat(inside["id"], FRIEND)["title"] == "In"
    assert store.view_chat(outside["id"], FRIEND) is None
    assert [c["id"] for c in store.project_chats(project)] == [inside["id"]]
    store.unshare(chat_store.PROJECTS, project["id"], OWNER, FRIEND)
    assert store.view_chat(inside["id"], FRIEND) is None


def test_shared_with_me(store):
    chat = store.save_chat({"title": "A"}, OWNER)
    project = store.save_project({"name": "P"}, OWNER)
    store.save_chat({"title": "Not shared"}, OWNER)
    store.share(chat_store.CHATS, chat["id"], OWNER, FRIEND)
    store.share(chat_store.PROJECTS, project["id"], OWNER, FRIEND)
    found = store.shared_with_me(FRIEND)
    assert [c["id"] for c in found["chats"]] == [chat["id"]]
    assert [p["id"] for p in found["projects"]] == [project["id"]]
    assert store.shared_with_me(STRANGER) == {"chats": [], "projects": []}
    # Your own chats never show up as shared with you.
    assert store.shared_with_me(OWNER) == {"chats": [], "projects": []}


# -- API --------------------------------------------------------------------


def _shared_chat(owner_client):
    chat = owner_client.post("/api/chats", json={"title": "Shoot plan"}).json()["chat"]
    r = owner_client.post(f"/api/chats/{chat['id']}/share", json={"email": FRIEND})
    assert r.status_code == 200, r.text
    assert r.json()["people"] == [{"email": FRIEND, "name": "Fran Friend"}]
    return chat


def test_api_owner_friend_stranger(store):
    owner, friend, stranger = (
        client_for(OWNER),
        client_for(FRIEND),
        client_for(STRANGER),
    )
    chat = _shared_chat(owner)
    mine = owner.get(f"/api/chats/{chat['id']}").json()
    assert mine["access"] == "owner"
    assert mine["chat"]["shared_with"] == [FRIEND]
    seen = friend.get(f"/api/chats/{chat['id']}")
    assert seen.status_code == 200
    body = seen.json()
    assert body["access"] == "view" and body["owner"] == OWNER
    assert "shared_with" not in body["chat"]  # viewers don't see who else
    assert stranger.get(f"/api/chats/{chat['id']}").status_code == 404
    shared = friend.get("/api/shared").json()
    assert [c["id"] for c in shared["chats"]] == [chat["id"]]
    # A shared chat stays out of the friend's own list.
    assert friend.get("/api/chats").json()["chats"] == []


def test_api_shared_user_cannot_write(store):
    owner, friend = client_for(OWNER), client_for(FRIEND)
    chat = _shared_chat(owner)
    cid = chat["id"]
    assert friend.patch(f"/api/chats/{cid}", json={"title": "x"}).status_code == 404
    assert friend.delete(f"/api/chats/{cid}").status_code == 404
    r = friend.post("/api/chats", json={"id": cid, "title": "taken"})
    assert r.status_code == 403
    r = friend.post(f"/api/chats/{cid}/share", json={"email": STRANGER})
    assert r.status_code == 404
    r = friend.request("DELETE", f"/api/chats/{cid}/share", json={"email": FRIEND})
    assert r.status_code == 404
    assert friend.get(f"/api/chats/{cid}/share").status_code == 404
    assert owner.get(f"/api/chats/{cid}").json()["chat"]["title"] == "Shoot plan"


def test_api_unshare_removes_access(store):
    owner, friend = client_for(OWNER), client_for(FRIEND)
    chat = _shared_chat(owner)
    r = owner.request(
        "DELETE", f"/api/chats/{chat['id']}/share", json={"email": FRIEND}
    )
    assert r.status_code == 200 and r.json()["people"] == []
    assert friend.get(f"/api/chats/{chat['id']}").status_code == 404
    assert friend.get("/api/shared").json()["chats"] == []


def test_api_refuses_unknown_or_inactive_emails(store):
    owner = client_for(OWNER)
    chat = owner.post("/api/chats", json={}).json()["chat"]
    for email in ("nobody@example.com", GONE, "", "not-an-email"):
        r = owner.post(f"/api/chats/{chat['id']}/share", json={"email": email})
        assert r.status_code == 400, email
    assert owner.get(f"/api/chats/{chat['id']}/share").json()["people"] == []
    assert owner.post("/api/things/x/share", json={"email": FRIEND}).status_code == 404


def test_api_shared_project_page(store):
    owner, friend, stranger = (
        client_for(OWNER),
        client_for(FRIEND),
        client_for(STRANGER),
    )
    project = owner.post("/api/projects", json={"name": "Client X"}).json()["project"]
    pid = project["id"]
    chat = owner.post("/api/chats", json={"title": "In", "project_id": pid}).json()[
        "chat"
    ]
    assert (
        owner.post(f"/api/projects/{pid}/share", json={"email": FRIEND}).status_code
        == 200
    )
    page = friend.get(f"/api/projects/{pid}").json()
    assert page["access"] == "view" and page["owner"] == OWNER
    assert [c["id"] for c in page["chats"]] == [chat["id"]]
    assert friend.get(f"/api/chats/{chat['id']}").json()["access"] == "view"
    assert stranger.get(f"/api/projects/{pid}").status_code == 404
    assert friend.patch(f"/api/projects/{pid}", json={"name": "x"}).status_code == 404
    assert friend.delete(f"/api/projects/{pid}").status_code == 404
    assert owner.get(f"/api/projects/{pid}").json()["access"] == "owner"
    # Filing a chat into someone else's shared project is still refused.
    r = friend.post("/api/chats", json={"title": "Mine", "project_id": pid})
    assert r.status_code == 400


def test_api_people_suggestions(store):
    owner = client_for(OWNER)
    assert owner.get("/api/people?q=f").json()["people"] == []  # too short
    rows = owner.get("/api/people?q=fr").json()["people"]
    assert rows == [{"email": FRIEND, "name": "Fran Friend"}]
    assert owner.get("/api/people?q=sam").json()["people"][0]["email"] == STRANGER
    assert owner.get("/api/people?q=ga").json()["people"] == []  # inactive
    assert owner.get("/api/people?q=ol").json()["people"] == []  # yourself

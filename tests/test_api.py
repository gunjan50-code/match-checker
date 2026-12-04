import sqlite3

import pytest
from fastapi.testclient import TestClient

import api
from fakes import FakeLLM, requirements, verdicts
from llm import LLMError

BODY = {"title": "Acme", "resume": "Python and SQL projects\nBuilt a Flask API", "job_post": "We need Python and Docker."}


def scripted():
    return FakeLLM([
        requirements(("Python", "must_have"), ("Docker", "must_have")),
        verdicts((1, "met", 1, "Python and SQL projects"), (2, "missing", 0, "")),
    ])


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MATCH_CHECKER_DB", str(tmp_path / "test.db"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("USE_SEARCH", raising=False)
    with TestClient(api.app) as test_client:
        yield test_client
    api.app.dependency_overrides.clear()


def login(client, name):
    body = {"username": name, "password": "a-test-password"}
    assert client.post("/register", json=body).status_code == 201
    return {"Authorization": "Bearer " + client.post("/login", json=body).json()["token"]}


def test_each_user_sees_only_their_own_checks(client):
    api.app.dependency_overrides[api.get_llm] = scripted
    asha, ben = login(client, "asha"), login(client, "ben")
    created = client.post("/checks", json=BODY, headers=asha)
    assert created.status_code == 201
    assert created.json()["score"] == 50 and created.json()["result"]["items"][0]["verdict"] == "met"
    url = f"/checks/{created.json()['id']}"

    assert client.get(url, headers=asha).json() == created.json()
    assert client.get("/checks", headers=ben).json() == []
    assert client.get(url, headers=ben).status_code == 404
    assert client.delete(url, headers=ben).status_code == 404
    assert len(client.get("/checks", headers=asha).json()) == 1
    assert client.delete(url, headers=asha).status_code == 204
    assert client.get("/checks", headers=asha).json() == []


def test_login_rules(client, tmp_path):
    headers = login(client, "Asha")
    assert client.post("/register", json={"username": "asha", "password": "another-one"}).status_code == 409
    assert client.post("/login", json={"username": "asha", "password": "wrong-password"}).status_code == 401
    assert client.post("/login", json={"username": "nobody", "password": "wrong-password"}).status_code == 401
    assert client.get("/checks").status_code in (401, 403)
    assert client.get("/checks", headers={"Authorization": "Bearer nope"}).status_code == 401

    connection = sqlite3.connect(tmp_path / "test.db")
    stored = str(connection.execute("SELECT * FROM users").fetchall() + connection.execute("SELECT * FROM sessions").fetchall())
    connection.close()
    assert "a-test-password" not in stored and headers["Authorization"].split()[1] not in stored

    assert client.post("/logout", headers=headers).status_code == 204
    assert client.get("/checks", headers=headers).status_code == 401


def test_model_problems_are_reported_and_not_saved(client):
    headers = login(client, "asha")
    assert client.post("/checks", json=BODY, headers=headers).status_code == 503

    class Broken:
        def generate(self, *args):
            raise LLMError("Gemini call failed")

    api.app.dependency_overrides[api.get_llm] = Broken
    assert client.post("/checks", json=BODY, headers=headers).status_code == 502
    assert client.get("/checks", headers=headers).json() == []


def test_upload(client):
    headers = login(client, "asha")
    good = client.post("/resume-text", files={"file": ("cv.txt", b"Python")}, headers=headers)
    assert good.json() == {"text": "Python"}
    assert client.post("/resume-text", files={"file": ("cv.exe", b"x")}, headers=headers).status_code == 422
    big = b"x" * (api.MAX_UPLOAD + 1)
    assert client.post("/resume-text", files={"file": ("cv.txt", big)}, headers=headers).status_code == 413

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import SAMPLES, FakeLLM


def client(settings, profile, llm_score=80):
    fake = FakeLLM(profile, llm_score)
    return TestClient(create_app(settings, fake)), fake


def test_jobs_are_seeded(settings, strong_profile):
    c, _ = client(settings, strong_profile)
    with c:
        titles = [j["title"] for j in c.get("/jobs").json()]
    assert "Alternant(e) AI Engineer" in titles


def test_process_stores_the_application_and_returns_emails(settings, strong_profile):
    c, fake = client(settings, strong_profile)
    with c:
        files = {"file": ("camille_martin.pdf", (SAMPLES / "camille_martin.pdf").read_bytes())}
        body = c.post("/applications/process", files=files, data={"job_id": "1"}).json()
        assert fake.calls == ["extract", "assess"]
        assert body["result"]["decision"] == "interview"
        assert body["email"]["to"] == "camille.martin@example.com"
        assert body["recruiter_email"]["subject"].startswith("[INTERVIEW]")

        listed = c.get("/applications", params={"job_id": 1}).json()
        assert listed[0]["id"] == body["application_id"] and listed[0]["final_decision"] is None

        patched = c.patch(f"/applications/{body['application_id']}/decision", json={"decision": "hired"})
        assert patched.json()["final_decision"] == "hired"


def test_applications_are_ranked_by_score(settings, strong_profile):
    c, fake = client(settings, strong_profile)
    with c:
        files = lambda: {"file": ("lea_dupont.txt", (SAMPLES / "lea_dupont.txt").read_bytes())}  # noqa: E731
        for score in (20, 90, 55):
            fake.llm_score = score
            c.post("/applications/process", files=files(), data={"job_id": "1"})
        scores = [a["score"] for a in c.get("/applications").json()]
    assert scores == sorted(scores, reverse=True)


def test_errors(settings, strong_profile):
    c, _ = client(settings, strong_profile)
    with c:
        assert (
            c.post("/applications/process", files={"file": ("x.png", b"\x89PNG")}, data={"job_id": "1"}).status_code
            == 415
        )
        files = {"file": ("lea_dupont.txt", (SAMPLES / "lea_dupont.txt").read_bytes())}
        assert c.post("/applications/process", files=files, data={"job_id": "999"}).status_code == 404
        assert c.patch("/applications/999/decision", json={"decision": "hired"}).status_code == 404

import pytest

from app.emails import candidate_email, recruiter_email
from app.extraction import UnsupportedFile, extract_text
from app.schemas import CandidateProfile, LLMAssessment, ScoreResult
from tests.conftest import SAMPLES


@pytest.mark.parametrize("name", ["camille_martin.pdf", "yanis_benali.docx", "lea_dupont.txt"])
def test_extract_text_from_each_format(name):
    text = extract_text(name, (SAMPLES / name).read_bytes())
    assert "@example.com" in text and len(text) > 200


def test_extract_text_rejects_unknown_formats_and_empty_files():
    with pytest.raises(UnsupportedFile):
        extract_text("photo.jpg", b"\xff\xd8")
    with pytest.raises(UnsupportedFile):
        extract_text("vide.txt", b"   ")


def result(decision: str) -> ScoreResult:
    a = LLMAssessment(score=50, strengths=["<script>"], gaps=[], summary="ok")
    return ScoreResult(
        score=50,
        decision=decision,
        skills_score=0.5,
        experience_score=1,
        llm_score=50,
        matched_skills=[],
        missing_skills=[],
        assessment=a,
    )


def test_only_interviews_are_answered_automatically(job, settings):
    profile = CandidateProfile(full_name="Camille Martin", email="c@example.com")
    invite = candidate_email(profile, job, result("interview"), settings)
    assert "entretien" in invite.subject and invite.to == "c@example.com"
    for decision in ("review", "reject"):  # never an automatic rejection (GDPR art. 22)
        ack = candidate_email(profile, job, result(decision), settings)
        assert "bien reçue" in ack.subject and "refus" not in ack.html.lower()


def test_recruiter_email_escapes_llm_text(job, settings):
    email = recruiter_email(7, CandidateProfile(full_name="A B"), job, result("review"), settings)
    assert "<script>" not in email.html and "&lt;script&gt;" in email.html
    assert email.to == settings.recruiter_email and "/applications/7/decision" in email.html

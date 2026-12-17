from app.schemas import CandidateProfile, LLMAssessment
from app.scoring import decide, match_skills, normalize, score_candidate


def assessment(score: int) -> LLMAssessment:
    return LLMAssessment(score=score, strengths=[], gaps=[], summary="")


def test_normalize_handles_case_accents_and_synonyms():
    assert normalize(" PostgreSQL ") == normalize("postgres") == "postgresql"
    assert normalize("GCP") == normalize("Google Cloud Platform") == "google cloud"
    assert normalize("K8s") == "kubernetes"
    assert normalize("Données") == "donnees"


def test_match_skills_uses_word_boundaries():
    matched, missing = match_skills(["Docker Compose", "REST API", "Python"], ["Docker", "R", "Python"])
    assert matched == ["Docker", "Python"]
    assert missing == ["R"]  # "R" must not match inside "REST"


def test_strong_profile_gets_an_interview(strong_profile, job, settings):
    result = score_candidate(strong_profile, job, assessment(85), settings)
    assert result.missing_skills == []
    assert result.decision == "interview" and result.score >= 90


def test_weak_profile_is_not_invited(job, settings):
    profile = CandidateProfile(full_name="X", skills=["Excel", "Word"], years_of_experience=4)
    result = score_candidate(profile, job, assessment(10), settings)
    assert result.decision == "reject"
    assert len(result.missing_skills) == len(job.required_skills)


def test_score_is_the_weighted_sum(job, settings):
    profile = CandidateProfile(full_name="X", skills=["Python", "SQL", "Git"], years_of_experience=0.25)
    result = score_candidate(profile, job, assessment(40), settings)
    expected = 0.5 * (3 / 7) * 100 + 0.2 * 0.5 * 100 + 0.3 * 40
    assert result.score == round(expected)


def test_decision_thresholds(settings):
    assert decide(70, settings) == "interview"
    assert decide(69, settings) == "review"
    assert decide(50, settings) == "review"
    assert decide(49, settings) == "reject"

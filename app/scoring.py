"""Hybrid score: deterministic rules + LLM assessment.

    score = 0.5 x skills coverage + 0.2 x experience fit + 0.3 x LLM score     (weights in settings)

Why not just ask the LLM for a score? An LLM score alone is hard to explain and can move from one
run to another. The rule-based parts are reproducible and auditable ("6 of the 8 required skills");
the LLM adds what rules miss (a related skill, the level of the projects), with written reasons.
"""

import re
import unicodedata
from datetime import date

from app.config import Settings
from app.schemas import CandidateProfile, Decision, Job, LLMAssessment, ScoreResult

# Different spellings of the same skill
SYNONYMS = {
    "postgres": "postgresql",
    "k8s": "kubernetes",
    "gke": "kubernetes",
    "js": "javascript",
    "ts": "typescript",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "gcp": "google cloud",
    "google cloud platform": "google cloud",
    "amazon web services": "aws",
    "llms": "llm",
    "large language models": "llm",
    "ci/cd": "ci-cd",
    "cicd": "ci-cd",
    "github actions": "ci-cd",
    "fast api": "fastapi",
    "rest api": "api rest",
    "apis rest": "api rest",
}


def normalize(skill: str) -> str:
    s = unicodedata.normalize("NFKD", skill).encode("ascii", "ignore").decode().lower().strip()
    s = re.sub(r"\s+", " ", re.sub(r"[()\[\]]", " ", s)).strip(" .")
    return SYNONYMS.get(s, s)


def match_skills(candidate: list[str], required: list[str]) -> tuple[list[str], list[str]]:
    have = {normalize(s) for s in candidate}
    # a required skill also matches when it appears inside a longer candidate skill
    # ("docker" in "docker compose"), on word boundaries only ("r" must not match "rest")
    matched, missing = [], []
    for req in required:
        n = normalize(req)
        ok = n in have or any(re.search(rf"(^|[\s/-]){re.escape(n)}($|[\s/-])", h) for h in have)
        (matched if ok else missing).append(req)
    return matched, missing


# A more specific skill proves the general one ("MySQL" on a CV proves "SQL").
IMPLIED_BY = {
    "sql": ["mysql", "postgresql", "postgres", "sqlite", "sql server", "oracle", "mariadb"],
    "llm": ["gpt", "openai", "llama", "mistral", "claude", "gemini"],
    "machine learning": ["scikit-learn", "sklearn", "xgboost"],
    "deep learning": ["pytorch", "tensorflow", "keras"],
}


def skills_in_text(text: str, vocabulary: list[str]) -> list[str]:
    """Skills of the job that are written in the CV text, under any known spelling.

    A small local model often leaves the skills list empty or partial; reading the raw text is
    reproducible and lets the recruiter check each match ("Docker" is on the CV)."""
    plain = " " + normalize(text) + " "
    found = []
    for skill in vocabulary:
        n = normalize(skill)
        variants = {n} | {alias for alias, target in SYNONYMS.items() if target == n} | set(IMPLIED_BY.get(n, []))
        if any(re.search(rf"(^|[^a-z0-9+#]){re.escape(v)}($|[^a-z0-9+#])", plain) for v in variants):
            found.append(skill)
    return found


def merge_skills(llm_skills: list[str], text_skills: list[str]) -> list[str]:
    seen = {normalize(s) for s in llm_skills}
    return llm_skills + [s for s in text_skills if normalize(s) not in seen]


def years_from_dates(profile: CandidateProfile, today: date | None = None) -> float:
    """Years of experience counted from the dates of each experience ("2022" to "2025",
    "septembre 2024" to "présent"). The LLM's own count varies from one run to another
    (0 or 3 years for the same CV with Llama 3.2 3B), the dates on the CV do not."""
    today = today or date.today()
    total = 0.0
    for exp in profile.experiences:
        start = re.search(r"(19|20)\d{2}", exp.start or "")
        if not start:
            continue
        end = re.search(r"(19|20)\d{2}", exp.end or "")
        end_year = int(end.group()) if end else today.year  # no end date: still in this job
        total += max(0, end_year - int(start.group()))
    return min(total, 50.0)


def experience_fit(years: float, min_years: float) -> float:
    if min_years <= 0:
        return 1.0
    return min(years / min_years, 1.0)


def decide(score: int, settings: Settings) -> Decision:
    if score >= settings.interview_threshold:
        return "interview"
    if score >= settings.review_threshold:
        return "review"
    return "reject"


def score_candidate(profile: CandidateProfile, job: Job, assessment: LLMAssessment, settings: Settings) -> ScoreResult:
    matched, missing = match_skills(profile.skills, job.required_skills)
    skills = len(matched) / len(job.required_skills) if job.required_skills else 1.0
    nice, _ = match_skills(profile.skills, job.nice_to_have)
    if job.nice_to_have:  # nice-to-have skills can make up for up to 10 points of required coverage
        skills = min(1.0, skills + 0.1 * len(nice) / len(job.nice_to_have))
    experience = experience_fit(max(profile.years_of_experience, years_from_dates(profile)), job.min_years)
    total = (
        settings.weight_skills * skills * 100
        + settings.weight_experience * experience * 100
        + settings.weight_llm * assessment.score
    )
    score = round(total)
    return ScoreResult(
        score=score,
        decision=decide(score, settings),
        skills_score=round(skills, 3),
        experience_score=round(experience, 3),
        llm_score=assessment.score,
        matched_skills=matched,
        missing_skills=missing,
        assessment=assessment,
    )

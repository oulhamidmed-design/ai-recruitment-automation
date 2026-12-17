import os
from pathlib import Path

import pytest

from app.config import Settings
from app.schemas import CandidateProfile, Experience, Job, Language, LLMAssessment

SAMPLES = Path(__file__).resolve().parents[1] / "samples" / "cvs"


@pytest.fixture
def settings(tmp_path) -> Settings:
    # SQLite by default; the CI also runs the API tests on a real PostgreSQL (TEST_DATABASE_URL)
    url = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    if url.startswith("postgresql"):
        from sqlalchemy import create_engine

        from app.db import Base

        Base.metadata.drop_all(create_engine(url))  # each test starts from an empty database
    return Settings(database_url=url)


@pytest.fixture
def job() -> Job:
    return Job(
        id=1,
        title="Alternant(e) AI Engineer",
        description="RAG et agents IA",
        required_skills=["Python", "LLM", "RAG", "FastAPI", "Docker", "Git", "SQL"],
        nice_to_have=["LangGraph", "Kubernetes", "Google Cloud", "CI/CD", "PyTorch"],
        min_years=0.5,
    )


@pytest.fixture
def strong_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Camille Martin",
        email="camille.martin@example.com",
        skills=[
            "Python",
            "SQL",
            "PostgreSQL",
            "LLM",
            "RAG",
            "LangChain",
            "LangGraph",
            "FastAPI",
            "Docker",
            "Git",
            "GitHub Actions",
            "PyTorch",
            "GCP",
        ],
        experiences=[Experience(title="Alternante Data Scientist", company="Banque Rhône")],
        languages=[Language(language="Anglais", level="C1")],
        years_of_experience=1.5,
    )


class FakeLLM:
    """Stands in for LLMService: returns fixed outputs and records what it was asked."""

    def __init__(self, profile: CandidateProfile, llm_score: int = 80):
        self.profile = profile
        self.llm_score = llm_score
        self.calls: list[str] = []

    async def extract_profile(self, cv_text: str) -> CandidateProfile:
        self.calls.append("extract")
        return self.profile

    async def assess(self, profile: CandidateProfile, job: Job) -> LLMAssessment:
        self.calls.append("assess")
        return LLMAssessment(score=self.llm_score, strengths=["RAG en production"], gaps=[], summary="Bon profil.")

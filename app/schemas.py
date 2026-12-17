"""Typed data exchanged between the API, the LLM and n8n. The LLM must fill these schemas:
PydanticAI validates its output and asks it to fix any invalid field."""

from typing import Literal

from pydantic import BaseModel, Field


class Experience(BaseModel):
    title: str = Field(description="intitulé du poste")
    company: str | None = None
    start: str | None = Field(None, description="date de début, ex. 2023-09")
    end: str | None = Field(None, description="date de fin, ou 'présent'")
    summary: str | None = Field(None, description="une phrase sur les missions")


class Education(BaseModel):
    degree: str
    school: str | None = None
    year: str | None = None


class Language(BaseModel):
    language: str
    level: str | None = Field(None, description="ex. B2, courant, natif")


class CandidateProfile(BaseModel):
    full_name: str
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    skills: list[str] = Field(default_factory=list, description="compétences techniques, une par élément")
    experiences: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)
    years_of_experience: float = Field(0, ge=0, le=50, description="années d'expérience professionnelle")


class LLMAssessment(BaseModel):
    """What the LLM thinks of the match, with reasons a recruiter can check."""

    score: int = Field(
        ge=0,
        le=100,
        description=(
            "adéquation globale au poste, sur 100 (pas sur 10) : 0 = aucun rapport, 50 = partiel, 80 et plus = très bon"
        ),
    )
    strengths: list[str] = Field(description="2 à 4 points forts pour ce poste")
    gaps: list[str] = Field(description="0 à 4 manques par rapport au poste")
    summary: str = Field(description="synthèse en 2 phrases pour le recruteur")


class Job(BaseModel):
    id: int | None = None
    title: str
    description: str
    required_skills: list[str]
    nice_to_have: list[str] = Field(default_factory=list)
    min_years: float = 0


Decision = Literal["interview", "review", "reject"]


class ScoreResult(BaseModel):
    score: int
    decision: Decision
    skills_score: float
    experience_score: float
    llm_score: int
    matched_skills: list[str]
    missing_skills: list[str]
    assessment: LLMAssessment


class Email(BaseModel):
    to: str | None
    subject: str
    html: str


class ProcessResult(BaseModel):
    application_id: int
    candidate: CandidateProfile
    result: ScoreResult
    email: Email  # for the candidate
    recruiter_email: Email

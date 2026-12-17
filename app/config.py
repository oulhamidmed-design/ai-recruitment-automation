from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://recruit:recruit@localhost:5432/recruit"

    # LLM: "ollama" (local, default: CVs are personal data), "openai" or "anthropic"
    llm_provider: str = "ollama"
    llm_model: str = "llama3.2:3b"
    ollama_base_url: str = "http://localhost:11434/v1"

    # Decision thresholds on the final score (0-100)
    interview_threshold: int = 70
    review_threshold: int = 50

    # Weights of the hybrid score
    weight_skills: float = 0.5
    weight_experience: float = 0.2
    weight_llm: float = 0.3

    company_name: str = "Nordline Logistique"
    recruiter_email: str = "recrutement@nordline.example"


@lru_cache
def get_settings() -> Settings:
    return Settings()

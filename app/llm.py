"""LLM agents (PydanticAI): structured CV extraction and match assessment.

The provider is configurable: Ollama (local, default, recommended for personal data),
OpenAI or Anthropic. The output types are Pydantic models: PydanticAI validates the
LLM's answer and retries with the validation error when a field is wrong.
"""

from pydantic_ai import Agent, NativeOutput
from pydantic_ai.models import Model

from app.config import Settings
from app.schemas import CandidateProfile, Job, LLMAssessment

EXTRACT_INSTRUCTIONS = (
    "Tu extrais les informations d'un CV. N'invente rien : laisse un champ vide s'il n'est pas dans le CV. "
    "Liste les compétences techniques une par une (ex. 'Python', 'Docker'), sans phrases. "
    "Calcule les années d'expérience professionnelle à partir des dates (stages et alternances comptent "
    "au prorata). Garde la langue du CV."
)

ASSESS_INSTRUCTIONS = (
    "Tu es recruteur technique. Tu évalues l'adéquation d'un profil à une offre, uniquement sur les "
    "compétences, l'expérience et la formation. Ignore le nom, l'âge, le genre, l'origine, la photo "
    "et l'adresse : ces critères sont discriminatoires et interdits. Sois factuel et cite des éléments "
    "du profil. Réponds en français. "
    "Le score est un entier sur 100 (et non sur 10) : moins de 30 si le profil n'a presque aucune "
    "compétence requise, 30 à 60 s'il en a une partie, plus de 70 s'il a l'essentiel."
)


def build_model(settings: Settings) -> Model | str:
    if settings.llm_provider == "ollama":
        from pydantic_ai.models.ollama import OllamaModel
        from pydantic_ai.providers.ollama import OllamaProvider

        return OllamaModel(settings.llm_model, provider=OllamaProvider(base_url=settings.ollama_base_url))
    if settings.llm_provider in ("openai", "anthropic"):
        return f"{settings.llm_provider}:{settings.llm_model}"  # API key read from OPENAI_API_KEY / ANTHROPIC_API_KEY
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")


class LLMService:
    def __init__(self, model: Model | str, native_output: bool = False):
        # native_output: the JSON schema is sent to the model server, which constrains decoding
        # (Ollama does). With Llama 3.2 3B the default tool-call output gave invalid nested JSON
        # 2 times out of 3; constrained decoding always returns valid JSON, and faster.
        def wrap(schema):
            return NativeOutput(schema) if native_output else schema

        self.extractor = Agent(model, output_type=wrap(CandidateProfile), instructions=EXTRACT_INSTRUCTIONS, retries=2)
        self.assessor = Agent(model, output_type=wrap(LLMAssessment), instructions=ASSESS_INSTRUCTIONS, retries=2)

    async def extract_profile(self, cv_text: str) -> CandidateProfile:
        result = await self.extractor.run(f"CV :\n\n{cv_text[:12000]}")
        return result.output

    async def assess(self, profile: CandidateProfile, job: Job) -> LLMAssessment:
        anonymous = profile.model_dump(exclude={"full_name", "email", "phone", "location"})
        prompt = (
            f"Offre : {job.title}\n{job.description}\n"
            f"Compétences requises : {', '.join(job.required_skills)}\n"
            f"Appréciées : {', '.join(job.nice_to_have)}\n"
            f"Expérience minimale : {job.min_years} ans\n\n"
            f"Profil (anonymisé) : {anonymous}"
        )
        result = await self.assessor.run(prompt)
        return result.output

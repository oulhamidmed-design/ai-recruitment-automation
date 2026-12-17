import asyncio

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from app.llm import LLMService
from app.schemas import CandidateProfile


def test_extraction_agent_returns_a_validated_profile():
    service = LLMService(TestModel())
    profile = asyncio.run(service.extract_profile("Camille Martin, Python, SQL"))
    assert isinstance(profile, CandidateProfile)


def test_assessment_prompt_is_anonymised(job, strong_profile):
    seen: list[str] = []

    async def capture(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        """Fake LLM: records the prompt, answers by calling the output tool with valid arguments."""
        seen.append(str(messages))
        tool = info.output_tools[0]
        args = {"score": 80, "strengths": ["RAG"], "gaps": [], "summary": "ok"}
        return ModelResponse(parts=[ToolCallPart(tool.name, args)])

    service = LLMService(FunctionModel(capture))
    assessment = asyncio.run(service.assess(strong_profile, job))
    assert assessment.score == 80
    prompt = " ".join(seen)
    assert "Camille" not in prompt and "camille.martin@example.com" not in prompt
    assert "FastAPI" in prompt

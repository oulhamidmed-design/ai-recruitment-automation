"""Recruitment API, called by the n8n workflow (or directly).

POST /cv/parse                         file -> structured profile (LLM)
POST /applications/score               profile + job -> hybrid score, decision, e-mails
POST /applications/process             file + job_id -> everything above, stored in PostgreSQL
PATCH /applications/{id}/decision      the recruiter's final decision
GET  /applications?job_id=&decision=   ranked list for the recruiter
GET  /jobs, POST /jobs
"""

from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import ApplicationRow, JobRow, make_session_factory
from app.emails import candidate_email, recruiter_email
from app.extraction import UnsupportedFile, extract_text
from app.llm import LLMService, build_model
from app.schemas import CandidateProfile, Email, Job, ProcessResult, ScoreResult
from app.scoring import merge_skills, score_candidate, skills_in_text


class ScoreRequest(BaseModel):
    profile: CandidateProfile
    job_id: int


class ScoreResponse(BaseModel):
    result: ScoreResult
    candidate_email: Email
    recruiter_email: Email | None


class DecisionRequest(BaseModel):
    decision: Literal["interview", "reject", "hired"]


def to_job(row: JobRow) -> Job:
    return Job(
        id=row.id,
        title=row.title,
        description=row.description,
        required_skills=row.required_skills,
        nice_to_have=row.nice_to_have or [],
        min_years=row.min_years,
    )


def create_app(settings: Settings | None = None, llm: LLMService | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.sessions = make_session_factory(settings.database_url)
        app.state.llm = llm or LLMService(build_model(settings), native_output=settings.llm_provider == "ollama")
        yield

    app = FastAPI(title="AI Recruitment Automation", version="1.0.0", lifespan=lifespan)

    def db(request: Request):
        with request.app.state.sessions() as session:
            yield session

    DB = Annotated[Session, Depends(db)]

    def get_job(session: Session, job_id: int) -> Job:
        row = session.get(JobRow, job_id)
        if row is None:
            raise HTTPException(404, f"Offre {job_id} introuvable")
        return to_job(row)

    async def read_cv(file: UploadFile) -> str:
        try:
            return extract_text(file.filename or "", await file.read())
        except UnsupportedFile as exc:
            raise HTTPException(415, str(exc)) from exc

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "llm": f"{settings.llm_provider}:{settings.llm_model}"}

    @app.get("/jobs", response_model=list[Job])
    def list_jobs(session: DB) -> list[Job]:
        return [to_job(r) for r in session.scalars(select(JobRow).order_by(JobRow.id))]

    @app.post("/jobs", response_model=Job, status_code=201)
    def create_job(job: Job, session: DB) -> Job:
        row = JobRow(**job.model_dump(exclude={"id"}))
        session.add(row)
        session.commit()
        return to_job(row)

    @app.post("/cv/parse", response_model=CandidateProfile)
    async def parse_cv(file: Annotated[UploadFile, File()], request: Request) -> CandidateProfile:
        return await request.app.state.llm.extract_profile(await read_cv(file))

    @app.post("/applications/score", response_model=ScoreResponse)
    async def score(body: ScoreRequest, request: Request, session: DB) -> ScoreResponse:
        job = get_job(session, body.job_id)
        assessment = await request.app.state.llm.assess(body.profile, job)
        result = score_candidate(body.profile, job, assessment, settings)
        return ScoreResponse(
            result=result,
            candidate_email=candidate_email(body.profile, job, result, settings),
            recruiter_email=None,
        )

    @app.post("/applications/process", response_model=ProcessResult)
    async def process(
        file: Annotated[UploadFile, File()],
        job_id: Annotated[int, Form()],
        request: Request,
        session: DB,
    ) -> ProcessResult:
        job = get_job(session, job_id)
        llm: LLMService = request.app.state.llm
        cv_text = await read_cv(file)
        profile = await llm.extract_profile(cv_text)
        found = skills_in_text(cv_text, job.required_skills + job.nice_to_have)
        profile = profile.model_copy(update={"skills": merge_skills(profile.skills, found)})
        result = score_candidate(profile, job, await llm.assess(profile, job), settings)
        row = ApplicationRow(
            job_id=job_id,
            filename=file.filename,
            full_name=profile.full_name,
            email=profile.email,
            profile=profile.model_dump(),
            score=result.score,
            proposed_decision=result.decision,
            details=result.model_dump(),
        )
        session.add(row)
        session.commit()
        return ProcessResult(
            application_id=row.id,
            candidate=profile,
            result=result,
            email=candidate_email(profile, job, result, settings),
            recruiter_email=recruiter_email(row.id, profile, job, result, settings),
        )

    @app.get("/applications")
    def list_applications(session: DB, job_id: int | None = None, decision: str | None = None) -> list[dict]:
        query = select(ApplicationRow).order_by(ApplicationRow.score.desc())
        if job_id is not None:
            query = query.where(ApplicationRow.job_id == job_id)
        if decision is not None:
            query = query.where(ApplicationRow.proposed_decision == decision)
        return [
            {
                "id": r.id,
                "job_id": r.job_id,
                "full_name": r.full_name,
                "email": r.email,
                "score": r.score,
                "proposed_decision": r.proposed_decision,
                "final_decision": r.final_decision,
                "created_at": r.created_at.isoformat(),
            }
            for r in session.scalars(query)
        ]

    @app.patch("/applications/{application_id}/decision")
    def set_decision(application_id: int, body: DecisionRequest, session: DB) -> dict:
        row = session.get(ApplicationRow, application_id)
        if row is None:
            raise HTTPException(404, "Candidature introuvable")
        row.final_decision = body.decision
        session.commit()
        return {"id": row.id, "final_decision": row.final_decision}

    return app


app = create_app()

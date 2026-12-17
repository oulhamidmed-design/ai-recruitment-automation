"""PostgreSQL storage with SQLAlchemy 2 (SQLite in tests: same code)."""

from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


class JobRow(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    required_skills: Mapped[list] = mapped_column(JSON)
    nice_to_have: Mapped[list] = mapped_column(JSON, default=list)
    min_years: Mapped[float] = mapped_column(Float, default=0)
    applications: Mapped[list["ApplicationRow"]] = relationship(back_populates="job")


class ApplicationRow(Base):
    __tablename__ = "applications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    filename: Mapped[str | None] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(200), index=True)
    profile: Mapped[dict] = mapped_column(JSON)  # JSONB-like document: the full extracted profile
    score: Mapped[int] = mapped_column(Integer, index=True)
    proposed_decision: Mapped[str] = mapped_column(String(20))  # what the system suggests
    final_decision: Mapped[str | None] = mapped_column(String(20))  # what the recruiter decided
    details: Mapped[dict] = mapped_column(JSON)  # score breakdown + LLM assessment
    job: Mapped[JobRow] = relationship(back_populates="applications")


SEED_JOBS = [
    {
        "title": "Alternant(e) AI Engineer",
        "description": (
            "Au sein de l'équipe Data & IA, vous construisez des assistants RAG et des agents IA, "
            "vous les industrialisez (API, conteneurs, cloud) et vous mesurez leur qualité."
        ),
        "required_skills": ["Python", "LLM", "RAG", "FastAPI", "Docker", "Git", "SQL"],
        "nice_to_have": ["LangGraph", "Kubernetes", "Google Cloud", "CI/CD", "PyTorch"],
        "min_years": 0.5,
    },
    {
        "title": "Data Analyst confirmé(e)",
        "description": "Vous construisez les tableaux de bord de la supply chain et accompagnez les équipes métier.",
        "required_skills": ["SQL", "Power BI", "Python", "Excel", "dbt"],
        "nice_to_have": ["Snowflake", "Airflow"],
        "min_years": 3,
    },
]


def make_session_factory(url: str) -> sessionmaker[Session]:
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        if session.scalar(select(JobRow).limit(1)) is None:
            session.add_all(JobRow(**job) for job in SEED_JOBS)
            session.commit()
    return factory

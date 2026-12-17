"""E-mails sent by the n8n workflow.

GDPR (art. 22) and the EU AI Act (recruitment = high-risk AI system) forbid rejecting a candidate
on an automated decision alone. So the workflow only automates the *positive* answer
(invitation to an interview); every other candidate receives an acknowledgement, and the
recruiter gets the file to review and decide.
"""

from html import escape

from app.config import Settings
from app.schemas import CandidateProfile, Email, Job, ScoreResult


def first_name(profile: CandidateProfile) -> str:
    return escape(profile.full_name.split()[0]) if profile.full_name else ""


def candidate_email(profile: CandidateProfile, job: Job, result: ScoreResult, settings: Settings) -> Email:
    name, title, company = first_name(profile), escape(job.title), escape(settings.company_name)
    if result.decision == "interview":
        return Email(
            to=profile.email,
            subject=f"Votre candidature — {job.title} : proposition d'entretien",
            html=(
                f"<p>Bonjour {name},</p>"
                f"<p>Merci pour votre candidature au poste <b>{title}</b>. Votre profil a retenu notre attention "
                "et nous souhaitons vous rencontrer.</p>"
                "<p>Merci de choisir un créneau d'entretien (30 minutes, en visio) en répondant à ce message.</p>"
                f"<p>À bientôt,<br>L'équipe recrutement — {company}</p>"
            ),
        )
    return Email(
        to=profile.email,
        subject=f"Votre candidature — {job.title} : bien reçue",
        html=(
            f"<p>Bonjour {name},</p>"
            f"<p>Nous avons bien reçu votre candidature au poste <b>{title}</b>. Un membre de l'équipe "
            "recrutement l'étudie et vous répondra sous 10 jours ouvrés.</p>"
            f"<p>Cordialement,<br>L'équipe recrutement — {company}</p>"
        ),
    )


def recruiter_email(
    application_id: int, profile: CandidateProfile, job: Job, result: ScoreResult, settings: Settings
) -> Email:
    a = result.assessment
    li = lambda items: "".join(f"<li>{escape(i)}</li>" for i in items) or "<li>—</li>"  # noqa: E731
    return Email(
        to=settings.recruiter_email,
        subject=f"[{result.decision.upper()}] {profile.full_name} — {job.title} — score {result.score}/100",
        html=(
            f"<h3>Candidature n° {application_id} : {escape(profile.full_name)}</h3>"
            f"<p><b>Score : {result.score}/100</b> (compétences {result.skills_score:.0%}, "
            f"expérience {result.experience_score:.0%}, avis LLM {result.llm_score}/100) "
            f"— proposition : <b>{result.decision}</b></p>"
            f"<p>{escape(a.summary)}</p>"
            f"<p><b>Compétences trouvées :</b> {escape(', '.join(result.matched_skills) or '—')}<br>"
            f"<b>Compétences manquantes :</b> {escape(', '.join(result.missing_skills) or '—')}</p>"
            f"<p><b>Points forts</b></p><ul>{li(a.strengths)}</ul>"
            f"<p><b>Manques</b></p><ul>{li(a.gaps)}</ul>"
            "<p>La décision finale vous revient : PATCH /applications/{id}/decision.</p>".replace(
                "{id}", str(application_id)
            )
        ),
    )

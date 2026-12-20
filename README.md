# Automatisation du recrutement par IA

![CI](https://github.com/oulhamidmed-design/ai-recruitment-automation/actions/workflows/ci.yml/badge.svg)
![n8n](https://img.shields.io/badge/orchestration-n8n%203-EA4B71)
![PydanticAI](https://img.shields.io/badge/LLM-PydanticAI-E92063)
![PostgreSQL](https://img.shields.io/badge/storage-PostgreSQL-336791)

Un workflow **de bout en bout**, de la réception d'un CV à la réponse envoyée au candidat :

1. **n8n** reçoit la candidature (CV en PDF, DOCX ou TXT + identifiant de l'offre) ;
2. une **API FastAPI** extrait le texte et un **LLM** en tire un profil structuré (compétences, expériences, formation, langues) ;
3. le profil est comparé à l'offre : **score hybride** (règles + avis du LLM) et proposition de décision ;
4. tout est stocké dans **PostgreSQL** ;
5. n8n envoie un **e-mail au candidat** et un **dossier de synthèse au recruteur**.

**Objectif** : faire gagner du temps sur le tri des candidatures et rendre la présélection plus objective, **sans laisser l'IA refuser seule un candidat**.

> Les CV de `samples/cvs/` sont fictifs.

## Architecture

```mermaid
flowchart LR
    C([Candidat]) -- CV + offre --> W[n8n<br/>Webhook]
    W --> P[API FastAPI<br/>/applications/process]
    P --> X[Extraction texte<br/>PDF · DOCX · TXT]
    X --> L1[LLM : profil structuré<br/>PydanticAI → CandidateProfile]
    L1 --> S[Score hybride<br/>règles + LLM]
    S --> DB[(PostgreSQL)]
    P --> I{n8n : e-mail<br/>du candidat ?}
    I --> E1[E-mail candidat<br/>invitation ou accusé de réception]
    E1 --> E2[E-mail recruteur<br/>synthèse + score]
    I -- non --> E2
    E2 --> R([Réponse JSON au webhook])
```

| Service | Rôle | Port |
|---|---|---|
| `n8n` | orchestration du workflow (importé et publié automatiquement au démarrage) | 5678 |
| `api` | FastAPI : extraction, LLM, score, stockage | 8000 |
| `ollama` | LLM local (Llama 3.2 3B) : les CV, données personnelles, ne sortent pas | — |
| `postgres` | candidatures, profils (JSON), scores, décisions | — |
| `mailpit` | boîte mail de test : les e-mails sont capturés, rien n'est vraiment envoyé | 8025 |

## Démarrage

```bash
cp .env.example .env
docker compose up -d --build        # premier lancement : téléchargement du modèle (~2 Go)

# Envoyer une candidature au workflow n8n
curl -F cv=@samples/cvs/camille_martin.pdf -F job_id=1 http://localhost:5678/webhook/candidature
# → {"application_id": 1, "score": ..., "decision": "interview"}
```

* e-mails envoyés : http://localhost:8025
* workflow n8n : http://localhost:5678
* API et documentation interactive : http://localhost:8000/docs
* classement des candidats : `curl localhost:8000/applications?job_id=1`

## Le score

```
score = 0,5 × couverture des compétences requises      (règles, reproductible)
      + 0,2 × adéquation de l'expérience               (règles)
      + 0,3 × avis du LLM sur 100                      (forces, manques, synthèse écrites)
```

| Score | Proposition | Ce que fait le workflow |
|---|---|---|
| ≥ 70 | `interview` | e-mail d'invitation à un entretien + dossier au recruteur |
| 50 – 69 | `review` | accusé de réception + dossier au recruteur |
| < 50 | `reject` | accusé de réception + dossier au recruteur |

**Pourquoi un score hybride ?** Un score donné uniquement par le LLM est difficile à expliquer et peut varier d'un appel à l'autre. La partie « règles » est reproductible et vérifiable (« 6 compétences requises sur 7 ») ; le LLM apporte ce que les règles ne voient pas (compétence proche, niveau des projets), avec des justifications écrites.

**Correspondance des compétences** : normalisation (casse, accents), synonymes (`GCP` = `Google Cloud`, `k8s` = `Kubernetes`, `Postgres` = `PostgreSQL`), outil qui prouve la compétence générale (`MySQL` → `SQL`, `PyTorch` → `Deep learning`) et recherche sur des limites de mots (`R` ne correspond pas à `REST`). Les compétences de l'offre sont cherchées **dans le texte du CV** en plus de la liste extraite par le LLM, et les années d'expérience sont **calculées à partir des dates** des expériences : ces deux valeurs ne dépendent donc pas des variations du modèle.

### Résultats mesurés (Llama 3.2 3B via Ollama, CPU 8 cœurs, sans GPU)

Parcours complet n8n → API → Llama → PostgreSQL → e-mails (Mailpit), sur l'offre « Alternant(e) AI Engineer » :

| CV fictif | Profil | Compétences | Expérience | LLM | **Score** | Proposition | Durée |
|---|---|---|---|---|---|---|---|
| `camille_martin.pdf` | alternante data / IA | 7/7 | 1,0 | 70 | **91** | `interview` | 57 s |
| `yanis_benali.docx` | développeur web | 4/7 (Python, Git, SQL via MySQL, LLM via OpenAI) | 1,0 | 60 | **67** | `review` | 46 s |
| `lea_dupont.txt` | assistante commerciale | 0/7 | 1,0 | 24 | **27** | `reject` | 39 s |

**Ce que le test avec le vrai modèle a changé.** La première version, validée seulement avec un faux LLM, échouait sur 2 CV sur 3 : le modèle 3B produisait un JSON imbriqué invalide (épuisement des 2 essais de correction, puis délai n8n dépassé). Corrections : **sortie structurée native** (le schéma JSON est envoyé à Ollama, qui contraint la génération : JSON toujours valide, 40 à 60 s au lieu d'échecs à 300 s) ; le modèle laissait la liste de compétences vide et notait sur 10 au lieu de 100 : recherche des compétences dans le texte, échelle précisée dans le prompt ; le nombre d'années variait d'un essai à l'autre (0 ou 3 pour le même CV) : calcul à partir des dates.

## IA responsable et RGPD

* **Pas de refus automatique** : le RGPD (article 22) interdit une décision produisant des effets importants fondée uniquement sur un traitement automatisé, et l'AI Act classe les systèmes d'IA de recrutement comme **à haut risque**. Seule la réponse positive (invitation) est automatique ; les autres candidats reçoivent un accusé de réception et le recruteur décide (`PATCH /applications/{id}/decision`).
* **Évaluation anonymisée** : le nom, l'e-mail, le téléphone et l'adresse sont retirés du profil avant l'évaluation par le LLM, et le prompt interdit de tenir compte de critères discriminatoires.
* **LLM local par défaut** : les CV sont des données personnelles ; avec Ollama, ils ne quittent pas l'infrastructure. OpenAI ou Anthropic restent possibles (`LLM_PROVIDER=openai` ou `anthropic`), par exemple pour comparer la qualité d'extraction.
* **Traçabilité** : le détail du score, les forces et manques donnés par le LLM, la décision proposée et la décision finale sont conservés.

## Sorties structurées avec PydanticAI

Le LLM ne renvoie pas du texte libre : il doit remplir un modèle Pydantic (`CandidateProfile`, `LLMAssessment`). PydanticAI valide la réponse (types, bornes du score 0-100…) et, si un champ est invalide, renvoie l'erreur au modèle pour qu'il corrige (2 essais). Avec Ollama, le mode `NativeOutput` envoie en plus le schéma JSON au serveur, qui **contraint la génération** token par token : un petit modèle ne peut plus produire de JSON mal formé. Le reste du code manipule donc des objets typés, pas du JSON fragile.

## API

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/applications/process` | CV + `job_id` → profil, score, décision, e-mails ; enregistré en base (route appelée par n8n) |
| `POST` | `/cv/parse` | CV → profil structuré |
| `POST` | `/applications/score` | profil + `job_id` → score détaillé |
| `GET` | `/applications?job_id=&decision=` | candidatures classées par score |
| `PATCH` | `/applications/{id}/decision` | décision finale du recruteur (`interview`, `reject`, `hired`) |
| `GET` / `POST` | `/jobs` | offres d'emploi (deux offres d'exemple créées au démarrage) |

## Tests et CI

* `pytest` : 22 tests — extraction PDF/DOCX/TXT, normalisation et score, règles d'e-mail (jamais de refus automatique, échappement HTML), anonymisation du prompt (vérifiée avec un faux modèle PydanticAI), API de bout en bout avec un faux LLM.
* CI GitHub Actions : lint, tests sur SQLite **et sur un vrai PostgreSQL**, import et publication du workflow dans n8n 3.6.6, build de l'image Docker.

## Limites et pistes

* Les CV scannés (images) ne sont pas lus : il faudrait un OCR.
* La synthèse écrite par le modèle 3B contient parfois une erreur (il a attribué à la candidate commerciale « une bonne maîtrise des langages de programmation ») : la décision reste juste car elle repose surtout sur les règles, mais un modèle plus grand (8B, ou une API) donnerait des synthèses plus fiables. Le recruteur relit toujours.
* Le calcul des années à partir des dates compte en années entières et additionne les périodes qui se chevauchent.
* Le seuil de décision devrait être calibré sur des recrutements passés (précision des invitations).
* Prochaine étape : déclencheur e-mail (IMAP) dans n8n pour les candidatures reçues par mail, et tableau de bord recruteur.

# drawMentor

MVP two-agent drawing tutor.

The first slice implements the shared infrastructure from the architecture note:

- generic async `Agent` protocol;
- `AgentContext`, `AgentRequest`, `AgentResponse`;
- `ModelProvider` protocol and `MockModelProvider`;
- local image storage;
- SQLAlchemy models for students, drawings, assessments, teaching feedback, and skill observations;
- `AssessmentAgent`;
- `TeachingAgent`;
- `DrawingFeedbackWorkflow`;
- FastAPI routes for students, drawing upload, feedback, and internal agent execution;
- Alembic migration scaffold;
- unit and workflow tests.

The system runs without external AI keys. The current provider is deterministic and mocked.

## Run

```powershell
uv sync --extra test
uv run uvicorn drawmentor.main:app --reload --host 0.0.0.0 --port 8011
```

## Real AI Assessment

By default, drawMentor uses `MockModelProvider`. To enable real image assessment
through OpenAI while keeping tests offline:

```powershell
uv --system-certs sync --extra test --extra ai
Copy-Item .env.example .env
```

Then set:

```text
MODEL_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4.1-mini
```

Only `AssessmentAgent` receives the image. `TeachingAgent` still receives only
`AssessmentOutput`, so it cannot invent visual findings from the image.

Or use the local launcher, which avoids stale server confusion:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\scripts\start-drawmentor.ps1 -Restart
```

Health:

```text
http://127.0.0.1:8011/health
```

Frontend:

```text
http://127.0.0.1:8011/
```

## API

- `POST /students`
- `POST /drawings`
- `POST /feedback`
- `GET /students/{student_id}/drawings`
- `GET /students/{student_id}/feedback`
- `GET /students/{student_id}/skills`
- `POST /internal/agents/assessment/execute`
- `POST /internal/agents/teaching/execute`

## Test

```powershell
uv run --extra test pytest
```

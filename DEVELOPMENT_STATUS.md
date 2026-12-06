# DrawMentor — Development Status

**Last Updated:** 2026-12-06 (Asia/Jerusalem)
**Repository:** `C:\workspace\drawMentor` (`https://github.com/mordsm/drawMentor`)

---

## 1. Executive Summary & Audit Delta

DrawMentor has been upgraded from a drawing feedback analyzer into a **personal drawing tutor** with:
- Full model-mode transparency (`openai` vs `mock`) and **zero silent fallback to Mock** when a real OpenAI call fails.
- Hierarchical **Skill Graph** (`line_control`, `observation`, `basic_shapes`, `proportion`, `perspective` including `perspective.one_point`, `perspective.two_point`, `perspective.three_point`, `light_and_shadow`, `composition`, `textures`) with explicit prerequisites and rubric mastery thresholds.
- Upgraded **AssessmentAgent** with pure-Python image quality pre-checks (rejecting blurry, dark/overexposed, and hand-occluded frames without scoring or fabricating findings) and one-off vs recurring difficulty classification.
- Deterministic, auditable **DecisionEngine** persisting every pedagogical rule decision and rationale (`student_decisions` table).
- **Personalized Curriculum Planner** adapting to student level (`beginner`/`intermediate`/`advanced`), goals, gaps, pace (`relaxed`/`standard`/`intensive`), focus overrides, and conscious skips.
- Upgraded **TeachingAgent** (strictly separated from raw images) with graduated instructions, Socratic questions, progressive hints before full solution, understanding checks, max 1–2 corrections per turn, and exact geometric **SVG demonstrations** (1/2/3-point perspective vanishing points & horizon, single-light-source directional vectors & shadows, proportion grid, line ghosting, evidence-only region overlays).
- **Progress Analytics, Same-Difficulty Comparisons, Practice Time Tracking, Extensible Knowledge Base**, and an optional read-only decoupled **LLM Wiki Bridge** (`C:\workspace\llm_wiki`).
- **Mandatory 3-Level Real-Time Coaching System** (Levels 1, 2, and 3 implemented and verified independently).

---

## 2. Capability Matrix (Implemented vs Verified)

| Area | Status | Key Modules | Test Evidence |
|---|---|---|---|
| Model Transparency & Explicit Failure (No Silent Mock Fallback) | **Implemented & Verified** | `workflow.py`, `api.py`, `api_tutor.py`, `web/app.js`, `web/realtime_studio.js` | `test_model_status_transparency_and_no_silent_fallback`, `test_ai_service_failure_graceful_fallback`, live `/health` & `/model-status` probe |
| Hierarchical Skill Graph (11 nodes, 1/2/3-pt perspective, prereqs, mastery) | **Implemented & Verified** | `skill_graph.py` | `test_multi_level_student_plans_and_adaptation`, `test_rule_based_decision_engine_all_rules` |
| Deterministic Image Quality Gate & AssessmentAgent | **Implemented & Verified** | `image_quality.py`, `agents/assessment.py`, `schemas/assessment.py` | `test_poor_blurry_dark_occluded_images_never_scored`, `test_agents.py`, `test_live_openai_distinct_drawings_and_latency` |
| Rule-Based DecisionEngine & Persisted Rationales | **Implemented & Verified** | `decision_engine.py`, `db/models.py`, `alembic/versions/0004_tutor_and_realtime.py` | `test_rule_based_decision_engine_all_rules`, `test_repeated_difficulty_triggers_alternative_explanation` (fixed pre-existing baseline failure!) |
| Personalized Curriculum Planner (pace, focus, conscious skip) | **Implemented & Verified** | `planner.py`, `api_tutor.py`, `web/realtime_studio.js` | `test_multi_level_student_plans_and_adaptation`, `test_full_loop_persistence_across_restart_and_knowledge_base` |
| TeachingAgent (Socratic, hints, understanding check, max 1–2 fixes) | **Implemented & Verified** | `agents/teaching.py`, `schemas/teaching.py` | `test_agents.py`, `test_full_loop_persistence_across_restart_and_knowledge_base` |
| Exact Geometric SVG Demos & Evidence-Only Overlays | **Implemented & Verified** | `svg_demos.py`, `api_tutor.py`, `web/app.js` | `test_svg_demos_geometry_and_evidence_only_overlay` |
| Progress Analytics, Same-Difficulty Comparison, Practice Logs | **Implemented & Verified** | `repositories.py`, `api_tutor.py` | `test_full_loop_persistence_across_restart_and_knowledge_base` |
| Extensible Knowledge Base + Decoupled `llm_wiki` Bridge | **Implemented & Verified** | `knowledge_base.py`, `data/knowledge_base.json`, `services/llm_wiki_bridge.py` | `test_full_loop_persistence_across_restart_and_knowledge_base` |
| Alembic Migration (`0001` → `0004`) | **Implemented & Verified** | `alembic/versions/0004_tutor_and_realtime.py` | Clean `alembic upgrade head` verified against fresh SQLite DB |

---

## 3. Mandatory 3-Level Real-Time Coaching Status

### Level 1 — Step-by-Step Guided Practice & On-Demand Capture
- **Status:** **Implemented & Verified**
- **Backend:** `CoachingSessionManager.submit_step_capture()`, `answer_student_question()`, `conscious_skip_step()`, endpoints `POST /coaching/sessions`, `/step-capture`, `/question`, `/skip-step`.
- **Frontend:** Level 1 tab in `#realtime-coaching-studio` (`index.html` + `realtime_studio.js`) with step list, revision counter, on-demand capture upload, geometric SVG demo, contextual Q&A, and conscious skip.
- **Verified By:** `tests/test_tutor_acceptance.py::test_realtime_level1_step_by_step_guided_practice` (blurry rejection, revision 1 feedback, contextual Q&A + demo, revision 2 pass & step advance, conscious skip with persisted reason).

### Level 2 — Automatic Periodic Snapshot Monitoring
- **Status:** **Implemented & Verified (Backend + Browser Media Capture Code)**
- **Explicit Mode Labeling:** Tagged as `periodic_snapshots_not_continuous_video` and labeled in Hebrew UI as `"ניטור צילומים תקופתי אוטומטי מהמצלמה (אינו וידאו רציף בזמן אמת)"`.
- **Architecture:** Separated `MediaGate` (consent check, duplicate fingerprint suppression, pixel-diff meaningful change detection, blur/darkness/hand-occlusion gating, frequency-scaled cooldown) → `AssessmentAgent` → `PedagogicalController`.
- **Controls:** Explicit student camera consent checkbox, configurable sampling interval (`3s` / `5s` / `8s` / `15s`), camera status indicator, Pause / Resume / Stop.
- **Verified By:** `tests/test_tutor_acceptance.py::test_realtime_level2_periodic_snapshot_monitoring` (no-consent block, consent grant, frame 1 analysis, duplicate suppression, hand-occlusion suppression, pause suppression, resume + changed-frame analysis).

### Level 3 — Interactive Real-Time Camera + Voice Tutor
- **Status:** **Implemented & Verified (Backend WebSocket/REST + Browser WebRTC/STT/TTS Code)**
- **Workspace Voice Layer Evaluation:**
  - `C:\workspace\intelligent_router` is documented as an experimental `no-go` in-process prototype without verified real-world speech.
  - `C:\workspace\voice_file_agent` is a desktop CLI PyAudio tool unsuitable for a browser web app.
  - Therefore Level 3 uses **browser-native WebRTC (`getUserMedia`) + Web Speech API STT (`he-IL`) + Web Speech API TTS (`speechSynthesis` with immediate `cancel()` barge-in)** + bidirectional **WebSocket `/ws/coaching/{session_id}`** + text input fallback when microphone/browser STT is unavailable.
- **Capabilities Verified:** Voice Q&A in drawing context + geometric demo, immediate barge-in interrupt, repeat last utterance, mute teacher, feedback frequency (`low`/`medium`/`high`), stop camera/mic, **explicit non-intervention during `focused_drawing`**, proactive correction on pause/check, fix re-verification, latency & estimated cost telemetry, and explicit fallback offer to Level 1 or Level 2 on connection/provider failure.
- **Verified By:** `tests/test_tutor_acceptance.py::test_realtime_level3_camera_voice_bargein_silence_and_fallback`.

---

## 4. Test Verification Summary & Live Measurements

### Automated Offline Suite (Mock Mode)
- Command: `C:\workspace\drawMentor\.venv\Scripts\python.exe -m pytest -v`
- Result: **47 passed, 1 skipped (opt-in live OpenAI test), 0 failed**.
- Baseline regression resolved: `test_repeated_difficulty_triggers_alternative_explanation` now passes deterministically via `DecisionEngine`.
- Production readiness suite (`tests/test_production_readiness.py`): **5/5 passed** covering Auth/JWT, cross-tenant `403` isolation, protected `/drawings/{id}/image`, WebSocket token auth, `verify=True` TLS default, production config guard, AI rate-limiting (`429`), daily AI budget cap (`429` without mock fallback), Pillow JPEG pixel quality & change detection, shared `SessionFrameStore`, and Level 3 server-side STT endpoint.

---

## 5. Production Readiness Hardening (P0 → P1 → P2 Completed)

| Priority | Capability | Status | Files |
|---|---|---|---|
| **P0** | Auth (`PBKDF2-SHA256` + HS256 JWT), Tenant Isolation & WebSocket Token Check | **Implemented & Verified** | `drawmentor/security.py`, `drawmentor/api_auth.py`, `drawmentor/api.py`, `drawmentor/api_tutor.py`, `alembic/versions/0005_production_security.py` |
| **P0** | Protected Drawing Serving (`/drawings/{id}/image`) + auto-disable public `/images` in `PRODUCTION_MODE` | **Implemented & Verified** | `drawmentor/api_auth.py`, `drawmentor/main.py` |
| **P0** | Secure TLS (`OPENAI_TLS_VERIFY=true` default + optional `OPENAI_CA_BUNDLE`) | **Implemented & Verified** | `drawmentor/config.py`, `drawmentor/model_provider.py` |
| **P0** | Sliding-Window Rate Limiting (`429`) & Daily AI Cost Budget Cap (`api_usage_logs`) | **Implemented & Verified** | `drawmentor/rate_limit.py`, `drawmentor/db/models.py`, `drawmentor/api.py`, `drawmentor/api_tutor.py` |
| **P0** | Production Deployment Stack (Dockerfile, Postgres + Redis + Caddy HTTPS, local launcher) | **Implemented** | `Dockerfile`, `docker-compose.prod.yml`, `Caddyfile`, `.env.production.example`, `scripts/start_drawmentor.ps1` |
| **P1** | `Pillow` Installed + Full JPEG/WebP/PNG Pixel Quality & Change Detection | **Implemented & Verified** | `pyproject.toml`, `drawmentor/image_quality.py` |
| **P1** | Multi-Worker Shared `SessionFrameStore` (`InMemoryFrameStore` + `RedisFrameStore`) | **Implemented & Verified** | `drawmentor/state_store.py`, `drawmentor/coaching/session_manager.py` |
| **P2** | Level 3 Server-Side STT Fallback Endpoint (`/coaching/sessions/{id}/transcribe`) | **Implemented & Verified** | `drawmentor/coaching/voice_stt.py`, `drawmentor/api_tutor.py` |
| **P2** | Structured JSON Request Logging (`X-Request-Id`), `/metrics`, & GitHub Actions CI | **Implemented & Verified** | `drawmentor/main.py`, `drawmentor/api_auth.py`, `.github/workflows/ci.yml` |

---

## 6. Remaining Operational Steps for External Launch

1. **Physical Camera & Microphone E2E Check:** Launch via `.\scripts\start_drawmentor.ps1` and test `http://127.0.0.1:8011` in Chrome/Edge with real webcam + microphone permissions for Levels 2 & 3.
2. **Real Domain & Cloud Deployment:** Copy `.env.production.example` to `.env.production` with strong secrets and run `docker compose -f docker-compose.prod.yml up -d --build` on a host with ports 80/443 for automatic Caddy HTTPS.
3. **Sub-2s Continuous Video/Voice Streaming (Optional Future Upgrade):** Current OpenAI REST Responses API (`gpt-4.1-mini`) measures ~21–24s per full vision+teaching turn; sub-2s continuous streaming requires adopting a WebRTC Multimodal Realtime API (OpenAI Realtime / Gemini Live).

### Opt-In Live OpenAI Integration Test
- Command: `RUN_LIVE_OPENAI_TESTS=1 C:\workspace\drawMentor\.venv\Scripts\python.exe -m pytest tests/test_live_openai_integration.py -v -s`
- Provider: Real `OpenAIModelProvider` (`gpt-4.1-mini` via OpenAI Responses API)
- Result: **1 passed, 0 failed** (`46.82s` total for 2 distinct synthetic drawings)
- **Measured End-to-End Latencies (Assessment vision + Teaching text per drawing):**
  - Drawing 1 (1-point perspective cube): **24,186.3 ms (~24.2 s)**
  - Drawing 2 (horizon + shaded plane): **21,250.3 ms (~21.3 s)**
- **Estimated API Cost Model:** `~$0.0025` per analyzed vision frame, `~$0.0006` per text turn (`$0.0000` in mock mode).

### Live Server Smoke Test
- `uvicorn drawmentor.main:app --host 127.0.0.1 --port 8019`:
  - `GET /health` → `200 OK`, `model_provider="openai"`, `is_mock=false`, `model_name="gpt-4.1-mini"`, `openai_key_configured=true`.
  - `GET /model-status` → `200 OK`, `silent_mock_fallback_disabled=true`.

---

## 5. Known Limitations, Gaps & Hardware Constraints

1. **Real-Time Vision Latency (OpenAI REST Responses API):** Measured full Assessment+Teaching calls on `gpt-4.1-mini` take ~21–24s (single Assessment vision call ~10–12s). Consequently, Level 2 and Level 3 **must not** call the vision model on every camera frame; `MediaGate` filters duplicates/noise/blur/occlusion locally (`<30ms`), and only meaningful changes trigger vision analysis. Sub-2-second continuous live video tutoring would require a WebRTC Realtime multimodal streaming model (e.g., OpenAI Realtime API with video or Gemini Live API).
2. **Physical Camera & Microphone Browser Testing:** Automated tests verify all Level 2 & Level 3 server endpoints, WebSocket framing, consent enforcement, change/occlusion gating, barge-in, mute, repeat, non-intervention, and provider-failure fallback using real synthetic PNG images. End-to-end physical webcam + microphone hardware testing requires opening `http://127.0.0.1:8011` in Chrome/Edge on the user's machine and granting browser camera/microphone permissions.
3. **Browser STT Support:** Browser Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) works natively in Chrome/Edge; browsers without it automatically fall back to the contextual text question input in the Level 3 panel.
4. **Pure-Python Image Decoding Scope:** `drawmentor/image_quality.py` performs pixel-level brightness/contrast/edge/occlusion analysis natively on 8-bit PNGs (Canvas camera snapshots & synthetic drawings) without requiring Pillow/OpenCV; for JPEG/WebP uploads, it checks dimensions + client Canvas metrics + explicit hints (installing `pillow` in the future would extend pixel-level blur checks to raw JPEGs uploaded directly from mobile cameras).

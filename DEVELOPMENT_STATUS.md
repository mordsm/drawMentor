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
- Result: **49 passed, 1 skipped (opt-in live OpenAI test), 0 failed** (`10.87s`).
- Baseline regression resolved: `test_repeated_difficulty_triggers_alternative_explanation` now passes deterministically via `DecisionEngine`.
- Added verification for: Level 2 prior-findings prompt propagation, Level 3 real LLM contextual voice Q&A + complete fix → re-verification loop (`fix_verified=True`), 3-stage progressive geometric SVGs, runtime-extensible Knowledge Base (`POST`/`DELETE /knowledge-base/entries`), recurring mistakes + skill trend sparklines, guided Initial Diagnostic plan, and automatic practice timer.

### Opt-In Live OpenAI Integration Test
- Command: `RUN_LIVE_OPENAI_TESTS=1 C:\workspace\drawMentor\.venv\Scripts\python.exe -m pytest tests/test_live_openai_integration.py -v -s`
- Provider: Real `OpenAIModelProvider` (`gpt-4.1-mini` via OpenAI Responses API, `OPENAI_TLS_VERIFY=true`)
- Result: **1 passed, 0 failed** (`42.02s` total)
- **Measured Live Latencies:**
  - Clean 1-point cube drawing (Assessment + Teaching): **17,842.2 ms (~17.8 s)**
  - Contrasting broken diverging/wrong-shadow drawing (distinct observations verified): **20,197.4 ms (~20.2 s)**
  - **Level 3 Real LLM Contextual Voice Q&A:** **2,364.6 ms (~2.36 s)**
- **Estimated API Cost Model:** `~$0.0025` per analyzed vision frame, `~$0.0006` per text/voice Q&A turn (`$0.0000` in mock mode).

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

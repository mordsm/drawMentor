from __future__ import annotations

from collections import defaultdict
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from drawmentor.db import models
from drawmentor.schemas.assessment import AssessmentOutput, SkillAssessment
from drawmentor.schemas.teaching import TeachingOutput
from drawmentor.skill_graph import detect_recurring_difficulty, normalize_skill_id


class StudentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_or_update(
        self,
        *,
        student_id: str,
        display_name: str | None = None,
        experience_level: str,
        preferred_feedback_length: str,
        preferred_tone: str,
        learning_goals: list[str] | None = None,
        preferences: dict | None = None,
        privacy_consent: bool = True,
        current_week: int | None = None,
        current_lesson_id: str | None = None,
        learning_mode: str | None = None,
    ) -> models.Student:
        student = self.db.get(models.Student, student_id)
        if student is None:
            student = models.Student(
                id=student_id,
                current_week=current_week or 1,
                current_lesson_id=current_lesson_id or "w1_d1",
                learning_mode=learning_mode or "guided",
            )
            self.db.add(student)
        student.display_name = display_name
        student.experience_level = experience_level
        student.preferred_feedback_length = preferred_feedback_length
        student.preferred_tone = preferred_tone
        student.learning_goals = learning_goals or []
        student.preferences_json = preferences or {}
        student.privacy_consent = privacy_consent
        if current_week is not None:
            student.current_week = current_week
        elif not student.current_week:
            student.current_week = 1
        if current_lesson_id is not None:
            student.current_lesson_id = current_lesson_id
        elif not student.current_lesson_id:
            student.current_lesson_id = "w1_d1"
        if learning_mode is not None:
            student.learning_mode = learning_mode
        elif not student.learning_mode:
            student.learning_mode = "guided"
        self.db.commit()
        self.db.refresh(student)
        return student

    def update(self, student_id: str, changes: dict) -> models.Student | None:
        student = self.db.get(models.Student, student_id)
        if student is None:
            return None
        for field, value in changes.items():
            if value is not None:
                setattr(student, field, value)
        self.db.commit()
        self.db.refresh(student)
        return student

    def get(self, student_id: str) -> models.Student | None:
        return self.db.get(models.Student, student_id)


class DrawMentorRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_student(self, student_id: str) -> models.Student | None:
        return self.db.get(models.Student, student_id)

    def get_drawing(self, drawing_id: str) -> models.Drawing | None:
        return self.db.get(models.Drawing, drawing_id)

    def get_assessment_by_request(self, request_id: str) -> models.Assessment | None:
        return (
            self.db.execute(
                select(models.Assessment).where(models.Assessment.request_id == request_id)
            )
            .scalars()
            .first()
        )

    def get_teaching_by_request(self, request_id: str) -> models.TeachingFeedback | None:
        return (
            self.db.execute(
                select(models.TeachingFeedback).where(models.TeachingFeedback.request_id == request_id)
            )
            .scalars()
            .first()
        )

    def latest_skill_scores(self, student_id: str) -> dict[str, float]:
        rows = (
            self.db.execute(
                select(models.StudentSkillObservation)
                .where(models.StudentSkillObservation.student_id == student_id)
                .order_by(models.StudentSkillObservation.created_at.asc())
            )
            .scalars()
            .all()
        )
        latest: dict[str, float] = {}
        for row in rows:
            latest[row.skill_id] = row.score
            latest[normalize_skill_id(row.skill_id)] = row.score
        return latest

    def skill_score_history(self, student_id: str) -> dict[str, list[float]]:
        rows = (
            self.db.execute(
                select(models.StudentSkillObservation)
                .where(models.StudentSkillObservation.student_id == student_id)
                .order_by(models.StudentSkillObservation.created_at.asc())
            )
            .scalars()
            .all()
        )
        history: dict[str, list[float]] = defaultdict(list)
        for row in rows:
            canon = normalize_skill_id(row.skill_id)
            history[canon].append(float(row.score))
        return dict(history)

    def detect_repeated_difficulty_skills(self, student_id: str) -> list[str]:
        history = self.skill_score_history(student_id)
        repeated: list[str] = []
        for skill_id, scores in history.items():
            is_rec, _ = detect_recurring_difficulty(scores)
            if is_rec:
                repeated.append(skill_id)
        return repeated

    def save_assessment(
        self,
        *,
        request_id: str,
        drawing_id: str,
        output: AssessmentOutput,
        confidence: float,
    ) -> models.Assessment:
        record = models.Assessment(
            id=f"asmt_{uuid4().hex}",
            request_id=request_id,
            drawing_id=drawing_id,
            payload_json=output.model_dump(mode="json"),
            confidence=confidence,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def save_skill_observations(
        self,
        *,
        student_id: str,
        drawing_id: str,
        assessments: list[SkillAssessment],
    ) -> list[models.StudentSkillObservation]:
        created: list[models.StudentSkillObservation] = []
        for item in assessments:
            obs = models.StudentSkillObservation(
                id=f"obs_{uuid4().hex}",
                student_id=student_id,
                drawing_id=drawing_id,
                skill_id=item.skill_id,
                score=item.score,
                confidence=item.confidence,
                evidence_finding_ids=list(item.evidence_finding_ids),
            )
            self.db.add(obs)
            created.append(obs)
        self.db.commit()
        return created

    def save_teaching_feedback(
        self,
        *,
        request_id: str,
        assessment_id: str,
        output: TeachingOutput,
        confidence: float,
    ) -> models.TeachingFeedback:
        record = models.TeachingFeedback(
            id=f"teach_{uuid4().hex}",
            request_id=request_id,
            assessment_id=assessment_id,
            payload_json=output.model_dump(mode="json"),
            confidence=confidence,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def upsert_lesson_progress(
        self,
        *,
        student_id: str,
        lesson_id: str,
        week_number: int,
        day_number: int,
        status: str,
        current_stage: str,
        increment_attempts: bool = False,
        rubric_level: int = 0,
        teacher_decision: str | None = None,
        manual_override_used: bool | None = None,
    ) -> models.StudentLessonProgress:
        existing = (
            self.db.execute(
                select(models.StudentLessonProgress).where(
                    models.StudentLessonProgress.student_id == student_id,
                    models.StudentLessonProgress.lesson_id == lesson_id,
                )
            )
            .scalars()
            .first()
        )
        if existing is None:
            existing = models.StudentLessonProgress(
                id=f"lp_{uuid4().hex}",
                student_id=student_id,
                lesson_id=lesson_id,
                week_number=week_number,
                day_number=day_number,
                status=status,
                current_stage=current_stage,
                attempts_count=1 if increment_attempts else 0,
                best_rubric_level=rubric_level,
                teacher_decision=teacher_decision,
                manual_override_used=bool(manual_override_used),
            )
            self.db.add(existing)
        else:
            existing.status = status
            existing.current_stage = current_stage
            if increment_attempts:
                existing.attempts_count = (existing.attempts_count or 0) + 1
            existing.best_rubric_level = max(existing.best_rubric_level or 0, rubric_level)
            if teacher_decision is not None:
                existing.teacher_decision = teacher_decision
            if manual_override_used is not None:
                existing.manual_override_used = manual_override_used
        self.db.commit()
        self.db.refresh(existing)
        return existing

    def save_student_decision(
        self,
        *,
        student_id: str,
        drawing_id: str | None,
        lesson_id: str | None,
        decision: dict,
    ) -> models.StudentDecision:
        rec = models.StudentDecision(
            id=f"dec_{uuid4().hex}",
            student_id=student_id,
            drawing_id=drawing_id,
            lesson_id=lesson_id,
            rule_id=str(decision.get("rule_id", "RULE_UNKNOWN")),
            action=str(decision.get("action", "practice_more")),
            target_skill_id=str(decision.get("target_skill_id", "line_control")),
            recommended_exercise_id=str(decision.get("recommended_exercise_id", "general_drill")),
            rationale_he=str(decision.get("rationale_he", "")),
            evidence_summary=list(decision.get("evidence_summary", [])),
            confidence=float(decision.get("confidence", 0.75)),
        )
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def list_student_decisions(self, student_id: str, limit: int = 30) -> list[dict]:
        rows = (
            self.db.execute(
                select(models.StudentDecision)
                .where(models.StudentDecision.student_id == student_id)
                .order_by(models.StudentDecision.created_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )
        return [
            {
                "decision_id": r.id,
                "drawing_id": r.drawing_id,
                "lesson_id": r.lesson_id,
                "rule_id": r.rule_id,
                "action": r.action,
                "target_skill_id": r.target_skill_id,
                "recommended_exercise_id": r.recommended_exercise_id,
                "rationale_he": r.rationale_he,
                "evidence_summary": r.evidence_summary,
                "confidence": r.confidence,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]

    def save_practice_log(
        self,
        *,
        student_id: str,
        drawing_id: str | None,
        skill_id: str,
        difficulty_level: int,
        duration_seconds: int,
        coaching_level: int = 0,
        notes: str | None = None,
    ) -> models.StudentPracticeLog:
        rec = models.StudentPracticeLog(
            id=f"prac_{uuid4().hex}",
            student_id=student_id,
            drawing_id=drawing_id,
            skill_id=normalize_skill_id(skill_id),
            difficulty_level=difficulty_level,
            duration_seconds=max(0, int(duration_seconds)),
            coaching_level=coaching_level,
            notes=notes,
        )
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def get_practice_summary(self, student_id: str) -> dict:
        rows = (
            self.db.execute(
                select(models.StudentPracticeLog)
                .where(models.StudentPracticeLog.student_id == student_id)
                .order_by(models.StudentPracticeLog.created_at.desc())
            )
            .scalars()
            .all()
        )
        total_seconds = sum(r.duration_seconds for r in rows)
        by_skill: dict[str, int] = defaultdict(int)
        by_coaching_level: dict[str, int] = defaultdict(int)
        for r in rows:
            by_skill[r.skill_id] += r.duration_seconds
            by_coaching_level[str(r.coaching_level)] += r.duration_seconds
        return {
            "total_practice_seconds": total_seconds,
            "total_practice_minutes": round(total_seconds / 60.0, 1),
            "sessions_logged": len(rows),
            "seconds_by_skill": dict(by_skill),
            "seconds_by_coaching_level": dict(by_coaching_level),
        }

    def get_same_difficulty_comparisons(self, student_id: str) -> list[dict]:
        """Pair earlier vs latest drawings evaluated on the same canonical skill & consistent criteria."""
        obs_rows = (
            self.db.execute(
                select(models.StudentSkillObservation)
                .where(models.StudentSkillObservation.student_id == student_id)
                .order_by(models.StudentSkillObservation.created_at.asc())
            )
            .scalars()
            .all()
        )
        by_skill: dict[str, list[models.StudentSkillObservation]] = defaultdict(list)
        for row in obs_rows:
            by_skill[normalize_skill_id(row.skill_id)].append(row)

        comparisons: list[dict] = []
        for skill_id, items in by_skill.items():
            # Pick distinct drawings earliest vs latest for the same skill
            seen_drawings: list[models.StudentSkillObservation] = []
            seen_ids: set[str] = set()
            for item in items:
                if item.drawing_id not in seen_ids:
                    seen_drawings.append(item)
                    seen_ids.add(item.drawing_id)
            if len(seen_drawings) < 2:
                continue
            first_obs = seen_drawings[0]
            last_obs = seen_drawings[-1]
            first_drawing = self.db.get(models.Drawing, first_obs.drawing_id)
            last_drawing = self.db.get(models.Drawing, last_obs.drawing_id)
            delta = round(last_obs.score - first_obs.score, 3)
            comparisons.append(
                {
                    "skill_id": skill_id,
                    "criteria": "consistent_skill_graph_rubric_0_3",
                    "baseline": {
                        "drawing_id": first_obs.drawing_id,
                        "storage_url": first_drawing.storage_url if first_drawing else None,
                        "task_description": first_drawing.task_description if first_drawing else None,
                        "score": round(first_obs.score, 3),
                        "created_at": first_obs.created_at.isoformat() if first_obs.created_at else None,
                    },
                    "latest": {
                        "drawing_id": last_obs.drawing_id,
                        "storage_url": last_drawing.storage_url if last_drawing else None,
                        "task_description": last_drawing.task_description if last_drawing else None,
                        "score": round(last_obs.score, 3),
                        "created_at": last_obs.created_at.isoformat() if last_obs.created_at else None,
                    },
                    "score_delta": delta,
                    "trend": "improved" if delta >= 0.05 else ("declined" if delta <= -0.05 else "steady"),
                    "total_attempts_compared": len(seen_drawings),
                }
            )
        return comparisons

    def get_skill_trends(self, student_id: str) -> dict[str, list[dict]]:
        """Chronological score history per canonical skill for visual trend charts."""
        from drawmentor.skill_graph import score_to_rubric

        rows = (
            self.db.execute(
                select(models.StudentSkillObservation)
                .where(models.StudentSkillObservation.student_id == student_id)
                .order_by(models.StudentSkillObservation.created_at.asc())
            )
            .scalars()
            .all()
        )
        trends: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            canon = normalize_skill_id(r.skill_id)
            rubric_lvl, rubric_lbl = score_to_rubric(float(r.score))
            trends[canon].append(
                {
                    "drawing_id": r.drawing_id,
                    "score": round(float(r.score), 3),
                    "rubric_level": rubric_lvl,
                    "rubric_label_he": rubric_lbl,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
            )
        return dict(trends)

    def get_recurring_mistakes(self, student_id: str) -> list[dict]:
        """Count specific repeated visual mistake categories across persisted assessments."""
        from drawmentor.knowledge_base import list_common_mistakes

        rows = (
            self.db.execute(
                select(models.Assessment, models.Drawing)
                .join(models.Drawing, models.Drawing.id == models.Assessment.drawing_id)
                .where(models.Drawing.student_id == student_id)
                .order_by(models.Assessment.created_at.asc())
            )
            .all()
        )
        by_skill: dict[str, dict] = {}
        for assessment, drawing in rows:
            payload = assessment.payload_json or {}
            for finding in payload.get("improvement_findings", []):
                canon = normalize_skill_id(str(finding.get("category", "line_control")))
                bucket = by_skill.setdefault(
                    canon,
                    {
                        "skill_id": canon,
                        "occurrences": 0,
                        "drawing_ids": [],
                        "latest_observation": "",
                        "high_severity_count": 0,
                    },
                )
                if drawing.id not in bucket["drawing_ids"]:
                    bucket["drawing_ids"].append(drawing.id)
                bucket["occurrences"] += 1
                bucket["latest_observation"] = str(finding.get("observation", ""))
                if finding.get("severity") == "high":
                    bucket["high_severity_count"] += 1

        mistakes_out: list[dict] = []
        for canon, info in by_skill.items():
            if info["occurrences"] < 2:
                continue
            kb_matches = list_common_mistakes(skill_id=canon)
            kb_ref = kb_matches[0] if kb_matches else None
            mistakes_out.append(
                {
                    "skill_id": canon,
                    "occurrences": info["occurrences"],
                    "distinct_drawings": len(info["drawing_ids"]),
                    "high_severity_count": info["high_severity_count"],
                    "latest_observation": info["latest_observation"],
                    "mistake_id": kb_ref["mistake_id"] if kb_ref else f"recurring_{canon}",
                    "fix_he": kb_ref["fix_he"] if kb_ref else "פרק את התרגיל לקווי עזר בהירים ובצע בדיקה חוזרת.",
                    "socratic_prompt_he": kb_ref["socratic_prompt_he"] if kb_ref else None,
                }
            )
        mistakes_out.sort(key=lambda item: (-item["occurrences"], item["skill_id"]))
        return mistakes_out

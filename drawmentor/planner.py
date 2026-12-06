from __future__ import annotations

from typing import Any

from drawmentor.decision_engine import SKILL_TO_EXERCISE
from drawmentor.skill_graph import (
    SKILL_GRAPH,
    evaluate_skill_mastery,
    get_skill,
    get_skill_graph_payload,
    normalize_skill_id,
    recommended_skills_for_level,
)

PACE_SETTINGS: dict[str, dict[str, Any]] = {
    "relaxed": {
        "pace": "relaxed",
        "label_he": "קצב רגוע",
        "sessions_per_week": 3,
        "minutes_per_session": 15,
        "max_new_skills_per_week": 1,
    },
    "standard": {
        "pace": "standard",
        "label_he": "קצב רגיל (מומלץ)",
        "sessions_per_week": 5,
        "minutes_per_session": 30,
        "max_new_skills_per_week": 1,
    },
    "intensive": {
        "pace": "intensive",
        "label_he": "קצב מואץ",
        "sessions_per_week": 6,
        "minutes_per_session": 45,
        "max_new_skills_per_week": 2,
    },
}


def build_personalized_plan(
    *,
    student_id: str,
    experience_level: str,
    learning_goals: list[str],
    skill_scores_history: dict[str, list[float]],
    preferences: dict[str, Any] | None = None,
    latest_decision: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate an adaptive personal study plan from level, goals, Skill Graph gaps, pace & skips."""
    prefs = preferences or {}
    pace_key = str(prefs.get("pace") or "standard").lower()
    if pace_key not in PACE_SETTINGS:
        pace_key = "standard"
    pace_cfg = PACE_SETTINGS[pace_key]

    skipped_skills = {normalize_skill_id(s) for s in prefs.get("skipped_skills", []) if s}
    selected_goal_skill = prefs.get("selected_focus_skill")
    selected_focus_canon = normalize_skill_id(selected_goal_skill) if selected_goal_skill else None

    graph_state = get_skill_graph_payload(skill_scores_history)
    mastered_set = set(graph_state["mastered_skills"])

    # Normalize history
    norm_hist: dict[str, list[float]] = {}
    for raw_k, vals in skill_scores_history.items():
        canon = normalize_skill_id(raw_k)
        norm_hist.setdefault(canon, []).extend(vals)

    recurring_gaps: list[dict[str, Any]] = []
    for sid, node in SKILL_GRAPH.items():
        m = evaluate_skill_mastery(sid, norm_hist.get(sid, []))
        if m.get("is_recurring_difficulty") and sid not in skipped_skills:
            recurring_gaps.append(
                {
                    "skill_id": sid,
                    "name_he": node.name_he,
                    "latest_score": m["latest_score"],
                    "attempts": m["attempts"],
                }
            )

    # Candidate ordered skills respecting prerequisites, experience level, and student goals
    ordered_nodes = recommended_skills_for_level(
        experience_level=experience_level,
        mastered_skills=mastered_set | skipped_skills,
        learning_goals=learning_goals,
    )

    # Build active stages queue
    plan_steps: list[dict[str, Any]] = []

    # 1. If student explicitly chose a focus skill, honor it first (noting missing prerequisites transparently)
    if selected_focus_canon and selected_focus_canon in SKILL_GRAPH and selected_focus_canon not in mastered_set:
        node = SKILL_GRAPH[selected_focus_canon]
        ex_id, ex_title, _ = SKILL_TO_EXERCISE.get(selected_focus_canon, (f"drill_{selected_focus_canon}", node.name_he, ""))
        missing_prereqs = [p for p in node.prerequisites if p not in mastered_set]
        plan_steps.append(
            {
                "priority": 1,
                "skill_id": node.skill_id,
                "skill_name_he": node.name_he,
                "level": node.level,
                "exercise_id": ex_id,
                "exercise_title": ex_title,
                "recommended_minutes": pace_cfg["minutes_per_session"],
                "reason_he": "בחירת מוקד ישירה של התלמיד"
                + (
                    f" (שים לב: מיומנויות קדם שטרם הושלמו: {', '.join(missing_prereqs)})"
                    if missing_prereqs
                    else ""
                ),
                "missing_prerequisites": missing_prereqs,
                "source": "student_goal_override",
            }
        )

    # 2. Recurring difficulties get immediate remediation priority
    for gap in recurring_gaps:
        sid = gap["skill_id"]
        if any(step["skill_id"] == sid for step in plan_steps):
            continue
        node = SKILL_GRAPH[sid]
        ex_id, ex_title, _ = SKILL_TO_EXERCISE.get(sid, (f"drill_{sid}", node.name_he, ""))
        plan_steps.append(
            {
                "priority": len(plan_steps) + 1,
                "skill_id": sid,
                "skill_name_he": node.name_he,
                "level": node.level,
                "exercise_id": f"{ex_id}_breakdown",
                "exercise_title": f"חיזוק מפורק: {ex_title}",
                "recommended_minutes": max(10, pace_cfg["minutes_per_session"] - 5),
                "reason_he": f"קושי חוזר שזוהה ב-{gap['attempts']} ניסיונות (ציון אחרון {gap['latest_score']:.2f}).",
                "missing_prerequisites": [],
                "source": "recurring_difficulty_remediation",
            }
        )

    # 3. Fill remaining personalized roadmap steps according to Skill Graph prerequisites & level
    for node in ordered_nodes:
        if any(step["skill_id"] == node.skill_id for step in plan_steps):
            continue
        ex_id, ex_title, _ = SKILL_TO_EXERCISE.get(node.skill_id, (f"drill_{node.skill_id}", node.name_he, ""))
        missing_prereqs = [p for p in node.prerequisites if p not in mastered_set]
        plan_steps.append(
            {
                "priority": len(plan_steps) + 1,
                "skill_id": node.skill_id,
                "skill_name_he": node.name_he,
                "level": node.level,
                "exercise_id": ex_id,
                "exercise_title": ex_title,
                "recommended_minutes": pace_cfg["minutes_per_session"],
                "reason_he": (
                    f"מותאם לרמת {experience_level} ולמטרות הלימוד שלך לאחר השלמת מיומנויות הקדם."
                    if not missing_prereqs
                    else f"שלב המשך במסלול (דורש חיזוק של {', '.join(missing_prereqs)})."
                ),
                "missing_prerequisites": missing_prereqs,
                "source": "skill_graph_progression",
            }
        )
        if len(plan_steps) >= 6:
            break

    # 4. Initial diagnostic recommendation if student has zero observations
    needs_initial_diagnostic = sum(len(v) for v in norm_hist.values()) == 0
    current_focus = plan_steps[0] if plan_steps else None

    return {
        "student_id": student_id,
        "experience_level": experience_level,
        "learning_goals": learning_goals,
        "pace": pace_cfg,
        "needs_initial_diagnostic": needs_initial_diagnostic,
        "mastered_skills": sorted(mastered_set),
        "skipped_skills": sorted(skipped_skills),
        "recurring_difficulties": recurring_gaps,
        "current_focus": current_focus,
        "upcoming_steps": plan_steps,
        "latest_decision": latest_decision,
        "skill_graph": graph_state,
    }

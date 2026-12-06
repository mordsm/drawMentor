from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SkillNode:
    skill_id: str
    name_he: str
    name_en: str
    level: int  # 1=foundation, 2=core, 3=intermediate, 4=advanced
    parent_id: str | None = None
    prerequisites: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()
    mastery_min_score: float = 0.72
    mastery_min_attempts: int = 2
    description_he: str = ""
    rubric: dict[int, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "name_he": self.name_he,
            "name_en": self.name_en,
            "level": self.level,
            "parent_id": self.parent_id,
            "prerequisites": list(self.prerequisites),
            "aliases": list(self.aliases),
            "mastery_min_score": self.mastery_min_score,
            "mastery_min_attempts": self.mastery_min_attempts,
            "description_he": self.description_he,
            "rubric": {str(k): v for k, v in self.rubric.items()},
        }


SKILL_GRAPH: dict[str, SkillNode] = {
    "line_control": SkillNode(
        skill_id="line_control",
        name_he="שליטה בקו ובעיפרון",
        name_en="Line Control",
        level=1,
        prerequisites=(),
        aliases=("line_quality", "line_quality.basic", "line_control.basic"),
        mastery_min_score=0.72,
        mastery_min_attempts=2,
        description_he="קו רציף, אחיזה רפויה, שליטה בלחץ העיפרון והבחנה בין קו בנייה לקו סופי.",
        rubric={
            0: "קווים מהוססים, קטועים או חרוטים חזק מדי בדף.",
            1: "קווים רציפים בחלקם אך מתעקלים או מחטיאים את נקודת היעד.",
            2: "קווים בטוחים וישרים רוב הזמן עם הבחנה בין קו בנייה בהיר לקו סופי.",
            3: "שליטה מלאה בלחץ העיפרון, קווים זורמים מתנועת כתף ומעברים חלקים בין עוביי קו.",
        },
    ),
    "observation": SkillNode(
        skill_id="observation",
        name_he="התבוננות מדויקת ומדידה חזותית",
        name_en="Observation & Visual Measurement",
        level=1,
        prerequisites=("line_control",),
        aliases=("observation.basic",),
        mastery_min_score=0.70,
        mastery_min_attempts=2,
        description_he="ראיית זוויות אמיתיות, צורות שליליות והשוואת נקודות ייחוס לפני ציור פרטים.",
        rubric={
            0: "ציור מהזיכרון במקום התבוננות בחפץ או בהפניה.",
            1: "זיהוי חלקי של צורות חיצוניות אך החמצת זוויות ומרווחים שליליים.",
            2: "שימוש עקבי בנקודות ייחוס ובזוויות להערכת צורת העצם.",
            3: "דיוק גבוה בתרגום תצפית ישירה לצורות, זוויות וחלל שלילי.",
        },
    ),
    "basic_shapes": SkillNode(
        skill_id="basic_shapes",
        name_he="צורות בסיסיות ובניית נפח",
        name_en="Basic Shapes & Form",
        level=1,
        prerequisites=("line_control",),
        aliases=("form", "form.basic", "basic_shapes.basic"),
        mastery_min_score=0.70,
        mastery_min_attempts=2,
        description_he="פירוק אובייקטים לקובייה, כדור, גליל וחרוט ובניית אליפסות וצירי סימטריה.",
        rubric={
            0: "הציור שטוח לחלוטין ללא הבחנה בין פאות או נפח.",
            1: "ניסיון לבנות נפח אך אליפסות או פאות נראות שטוחות או מעוותות.",
            2: "פירוק ברור של החפץ לגליל, קובייה או כדור עם תחושת תלת-ממד.",
            3: "בנייה תלת-ממדית משכנעת כולל קווי מעטפת וצירים פנימיים.",
        },
    ),
    "proportion": SkillNode(
        skill_id="proportion",
        name_he="פרופורציות ויחסי גובה-רוחב",
        name_en="Proportion",
        level=2,
        prerequisites=("line_control", "observation"),
        aliases=("proportion.basic",),
        mastery_min_score=0.72,
        mastery_min_attempts=2,
        description_he="שמירה על יחסי גובה-רוחב נכונים והשוואה עקבית בין חלקי העצם.",
        rubric={
            0: "חוסר התאמה בולט ביחס גובה-רוחב או בין חלקי החפץ.",
            1: "זיהוי כללי של הצורה אך סטייה ביחסים בין חלקים מרכזיים.",
            2: "יחסי גובה-רוחב קרובים למציאות עם שימוש בקווי בדיקה וצירים.",
            3: "מדידה חזותית מדויקת של יחסים, זוויות ומרווחים שליליים.",
        },
    ),
    "perspective": SkillNode(
        skill_id="perspective",
        name_he="פרספקטיבה ועומק מרחבי",
        name_en="Perspective",
        level=2,
        prerequisites=("basic_shapes", "proportion"),
        aliases=("perspective.basic",),
        mastery_min_score=0.72,
        mastery_min_attempts=2,
        description_he="הבנת קו אופק, נקודות מגוז והתכנסות עקבית של קווי עומק.",
        rubric={
            0: "קווי עומק מתבדרים או סותרים זה את זה.",
            1: "חלק מקווי העומק פונים לכיוון כללי נכון אך ללא התכנסות עקבית.",
            2: "התכנסות עקבית אל נקודת מגוז אחת או שתיים עם סטיות קלות.",
            3: "שליטה מלאה בקו אופק, נקודות מגוז וקיצור עומק.",
        },
    ),
    "perspective.one_point": SkillNode(
        skill_id="perspective.one_point",
        name_he="פרספקטיבה בנקודת מגוז אחת",
        name_en="1-Point Perspective",
        level=2,
        parent_id="perspective",
        prerequisites=("basic_shapes",),
        aliases=("one_point_perspective", "perspective_1pt"),
        mastery_min_score=0.72,
        mastery_min_attempts=2,
        description_he="קו אופק ברור והתכנסות כל קווי העומק אל נקודת מגוז יחידה.",
        rubric={
            0: "קווי עומק אינם מתכנסים כלל לכיוון נקודת מגוז.",
            1: "חלק מקווי העומק מתכנסים אך הקווים האנכיים/אופקיים נוטים.",
            2: "התכנסות עקבית לנקודת מגוז אחת ושמירה על מקבילות החזית.",
            3: "שליטה מלאה בנקודת מגוז אחת, עומק מדויק וקופסאות בגבהים שונים ביחס לאופק.",
        },
    ),
    "perspective.two_point": SkillNode(
        skill_id="perspective.two_point",
        name_he="פרספקטיבה בשתי נקודות מגוז",
        name_en="2-Point Perspective",
        level=3,
        parent_id="perspective",
        prerequisites=("perspective.one_point",),
        aliases=("two_point_perspective", "perspective_2pt"),
        mastery_min_score=0.74,
        mastery_min_attempts=2,
        description_he="בניית קופסאות ומבנים בזווית עם שתי נקודות מגוז על קו אופק אחד ואנכים ישרים.",
        rubric={
            0: "בלבול בין כיווני ההתכנסות ימין ושמאל או קווים מתבדרים.",
            1: "שתי פאות פונות לצדדים אך נקודות המגוז אינן יושבות על אותו קו אופק.",
            2: "התכנסות ברורה לשתי נקודות מגוז ושמירה על קווים אנכיים ישרים.",
            3: "דיוק מלא בשתי נקודות מגוז, חלוקת משטחים בעומק ותחושת מרחב טבעית.",
        },
    ),
    "perspective.three_point": SkillNode(
        skill_id="perspective.three_point",
        name_he="פרספקטיבה בשלוש נקודות מגוז",
        name_en="3-Point Perspective",
        level=4,
        parent_id="perspective",
        prerequisites=("perspective.two_point",),
        aliases=("three_point_perspective", "perspective_3pt"),
        mastery_min_score=0.75,
        mastery_min_attempts=2,
        description_he="מבט על (מעוף הציפור) או מבט תחתית עם התכנסות של הקווים האנכיים לנקודת מגוז שלישית.",
        rubric={
            0: "אנכים נותרים מקבילים או נוטים בכיוונים סותרים ללא נקודת מגוז שלישית.",
            1: "ניסיון ליצור מבט על/תחתית אך הזוויות מוגזמות או לא עקביות.",
            2: "שלוש נקודות מגוז עקביות עם תחושת גובה או עומק ברורה.",
            3: "שליטה מלאה במבט על ותחתית עם קיצור משכנע וללא עיוות שוליים.",
        },
    ),
    "light_and_shadow": SkillNode(
        skill_id="light_and_shadow",
        name_he="אור, צל וערכי בהירות",
        name_en="Light & Shadow",
        level=3,
        prerequisites=("basic_shapes",),
        aliases=("light_and_shadow.basic", "shading", "value"),
        mastery_min_score=0.72,
        mastery_min_attempts=2,
        description_he="זיהוי מקור אור יחיד, הפרדה בין מישור מואר למוצל, צל עצמי וצל מוטל.",
        rubric={
            0: "אין הבחנה בין אזור מואר לאזור מוצל, או הצללה אקראית.",
            1: "קיים אזור כהה ואזור בהיר אך כיוון הצל אינו עקבי עם מקור האור.",
            2: "הפרדה ברורה ל-3 ערכי טון (אור, חצי-טון, צל) וצל מוטל בכיוון הנכון.",
            3: "מעברי טון מבוקרים, הבחנה בין צל עצמי לצל מוטל ואור חוזר.",
        },
    ),
    "composition": SkillNode(
        skill_id="composition",
        name_he="קומפוזיציה ואיזון בדף",
        name_en="Composition",
        level=3,
        prerequisites=("proportion", "basic_shapes"),
        aliases=("composition.basic",),
        mastery_min_score=0.72,
        mastery_min_attempts=2,
        description_he="מיקום מאוזן בדף, מוקד עניין, חפיפה ליצירת עומק ושימוש בחלל שלילי.",
        rubric={
            0: "הציור חתוך בשולי הדף או ממוקם באקראיות ללא מוקד.",
            1: "הנושא נכנס לדף אך הקומפוזיציה צפופה מדי או ריקה מדי בצד אחד.",
            2: "איזון טוב בדף עם מוקד עניין ברור ומרווחים נושמים.",
            3: "הולכת עין מכוונת, איזון ערכים ומשקלים חזותיים וחלוקת עומק ברורה.",
        },
    ),
    "textures": SkillNode(
        skill_id="textures",
        name_he="חומרים ומרקמים",
        name_en="Textures & Materials",
        level=4,
        prerequisites=("line_control", "light_and_shadow"),
        aliases=("textures.basic", "materials"),
        mastery_min_score=0.74,
        mastery_min_attempts=2,
        description_he="אפיון פני שטח שונים (עץ, בד, זכוכית, מתכת) בעזרת כיוון קו, קצוות וניגודיות.",
        rubric={
            0: "כל החומרים נראים זהים ללא אפיון מרקם או קצה.",
            1: "ניסיון לסמן מרקם אך הוא אחיד מדי ומכסה את הנפח הבסיסי.",
            2: "הבחנה ברורה בין משטח מבריק למאט מבלי לאבד את מבנה האור והצל.",
            3: "תיאור אמין וחסכוני של חומרים המשרת את הנפח ואת מוקד העניין.",
        },
    ),
}

ALIAS_TO_CANONICAL: dict[str, str] = {}
for _sid, _node in SKILL_GRAPH.items():
    ALIAS_TO_CANONICAL[_sid] = _sid
    for _alias in _node.aliases:
        ALIAS_TO_CANONICAL[_alias] = _sid

ALL_SUPPORTED_CATEGORIES: tuple[str, ...] = (
    "line_control",
    "line_quality",
    "basic_shapes",
    "form",
    "proportion",
    "perspective",
    "perspective.one_point",
    "perspective.two_point",
    "perspective.three_point",
    "light_and_shadow",
    "composition",
    "observation",
    "textures",
)


def normalize_skill_id(raw_skill_id: str) -> str:
    cleaned = (raw_skill_id or "").strip().lower()
    if cleaned in ALIAS_TO_CANONICAL:
        return ALIAS_TO_CANONICAL[cleaned]
    base = cleaned.split(".")[0]
    if base in ALIAS_TO_CANONICAL:
        return ALIAS_TO_CANONICAL[base]
    return cleaned or "line_control"


def get_skill(skill_id: str) -> SkillNode | None:
    canonical = normalize_skill_id(skill_id)
    return SKILL_GRAPH.get(canonical)


def get_prerequisites(skill_id: str) -> list[str]:
    node = get_skill(skill_id)
    if not node:
        return []
    return list(node.prerequisites)


def score_to_rubric(score: float) -> tuple[int, str]:
    if score < 0.35:
        return 0, "טרם נרכשה"
    if score < 0.60:
        return 1, "שליטה ראשונית"
    if score < 0.85:
        return 2, "שליטה סבירה עם טעויות"
    return 3, "שליטה עצמאית"


def evaluate_skill_mastery(skill_id: str, scores: list[float]) -> dict[str, Any]:
    node = get_skill(skill_id)
    min_score = node.mastery_min_score if node else 0.72
    min_attempts = node.mastery_min_attempts if node else 2
    if not scores:
        return {
            "skill_id": normalize_skill_id(skill_id),
            "attempts": 0,
            "latest_score": 0.0,
            "average_score": 0.0,
            "rubric_level": 0,
            "rubric_label_he": "טרם נרכשה",
            "mastered": False,
            "mastery_gap": min_score,
            "recurrence_status": "none",
        }
    latest = scores[-1]
    avg = sum(scores) / len(scores)
    recent_window = scores[-min_attempts:]
    mastered = len(scores) >= min_attempts and all(s >= min_score for s in recent_window)
    rubric_level, rubric_label = score_to_rubric(latest)
    is_recurring, recurrence_status = detect_recurring_difficulty(scores)
    return {
        "skill_id": normalize_skill_id(skill_id),
        "attempts": len(scores),
        "latest_score": round(latest, 3),
        "average_score": round(avg, 3),
        "rubric_level": rubric_level,
        "rubric_label_he": rubric_label,
        "mastered": mastered,
        "mastery_gap": round(max(0.0, min_score - latest), 3),
        "is_recurring_difficulty": is_recurring,
        "recurrence_status": recurrence_status,
    }


def detect_recurring_difficulty(scores: list[float], low_threshold: float = 0.58) -> tuple[bool, str]:
    """Distinguish between a one-off mistake and a recurring difficulty."""
    if not scores:
        return False, "none"
    low_count = sum(1 for s in scores if s < low_threshold)
    if len(scores) >= 2 and scores[-1] < low_threshold and scores[-2] < low_threshold:
        return True, "recurring"
    if low_count >= 2 and scores[-1] < low_threshold:
        return True, "recurring"
    if scores[-1] < low_threshold:
        return False, "one_off"
    return False, "improving"


def get_skill_graph_payload(skill_scores_history: dict[str, list[float]] | None = None) -> dict[str, Any]:
    history = skill_scores_history or {}
    normalized_history: dict[str, list[float]] = {}
    for raw_key, values in history.items():
        canon = normalize_skill_id(raw_key)
        normalized_history.setdefault(canon, []).extend(values)

    mastered_set: set[str] = set()
    nodes_out: list[dict[str, Any]] = []
    for sid, node in SKILL_GRAPH.items():
        mastery = evaluate_skill_mastery(sid, normalized_history.get(sid, []))
        if mastery["mastered"]:
            mastered_set.add(sid)
        nodes_out.append({**node.to_dict(), "status": mastery})

    for item in nodes_out:
        prereqs = item["prerequisites"]
        missing_prereqs = [p for p in prereqs if p not in mastered_set]
        item["unlocked"] = len(missing_prereqs) == 0
        item["missing_prerequisites"] = missing_prereqs

    edges = [
        {"from": prereq, "to": node.skill_id}
        for node in SKILL_GRAPH.values()
        for prereq in node.prerequisites
    ]
    return {
        "nodes": nodes_out,
        "edges": edges,
        "mastered_skills": sorted(mastered_set),
    }


def recommended_skills_for_level(
    experience_level: str,
    mastered_skills: set[str],
    learning_goals: list[str] | None = None,
) -> list[SkillNode]:
    """Return ordered skill candidates respecting prerequisites, student level, and goals."""
    target_level = {
        "beginner": 1,
        "unknown": 1,
        "intermediate": 2,
        "advanced": 4,
    }.get((experience_level or "beginner").lower(), 1)

    goal_text = " ".join(learning_goals or []).lower()
    goal_boosts: set[str] = set()
    goal_keywords = {
        "perspective": ("פרספקטיב", "perspective", "מגוז", "עומק", "בניין", "קוביי"),
        "perspective.one_point": ("נקודת מגוז אחת", "1-point", "one point", "פרספקטיב"),
        "perspective.two_point": ("שתי נקודות מגוז", "2-point", "two point"),
        "perspective.three_point": ("שלוש נקודות מגוז", "3-point", "three point"),
        "proportion": ("פרופורצ", "proportion", "יחס", "דיוקן", "גוף"),
        "light_and_shadow": ("אור", "צל", "הצלל", "shadow", "light", "shading"),
        "composition": ("קומפוזיצ", "composition", "איזון"),
        "textures": ("מרקם", "חומר", "texture", "material"),
        "observation": ("התבוננ", "observation", "טבע דומם"),
        "line_control": ("קו", "עיפרון", "line"),
        "basic_shapes": ("צורות", "נפח", "גופים", "form", "shape"),
    }
    for sid, words in goal_keywords.items():
        if any(w in goal_text for w in words):
            goal_boosts.add(sid)

    candidates: list[tuple[int, int, int, SkillNode]] = []
    for node in SKILL_GRAPH.values():
        if node.skill_id in mastered_skills:
            continue
        prereqs_met = all(
            p in mastered_skills
            or (experience_level == "advanced" and SKILL_GRAPH[p].level <= 3)
            or (experience_level == "intermediate" and SKILL_GRAPH[p].level <= 1)
            for p in node.prerequisites
        )
        # Keep prerequisites strict for beginners
        if experience_level in ("beginner", "unknown") and not all(p in mastered_skills for p in node.prerequisites):
            if node.prerequisites:
                continue
        elif not prereqs_met:
            continue

        goal_rank = 0 if node.skill_id in goal_boosts else 1
        level_distance = abs(node.level - target_level)
        candidates.append((goal_rank, level_distance, node.level, node))

    if not candidates:
        # Fallback to lowest-level unmastered skills
        for node in SKILL_GRAPH.values():
            if node.skill_id not in mastered_skills:
                candidates.append((1, abs(node.level - target_level), node.level, node))

    candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3].skill_id))
    return [item[3] for item in candidates]

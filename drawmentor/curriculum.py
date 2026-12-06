from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).parent / "data" / "curriculum.json"


def _svg_wrap(inner: str, title: str = "") -> str:
    return (
        '<svg viewBox="0 0 260 170" xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="{title}">'
        '<rect x="2" y="2" width="256" height="166" rx="8" fill="#fbfbf8" stroke="#d8dbe0"/>'
        f"{inner}"
        "</svg>"
    )


def _visual_materials_for_lesson(lesson_id: str, skill_id: str, week_number: int) -> dict[str, Any]:
    if lesson_id == "w1_d1":
        return {
            "final_product": {
                "title": "תוצר סופי: קווים רציפים בין נקודות + ספל מהתבוננות",
                "caption": "קווים נקיים הנמתחים בתנועה אחת מנקודה לנקודה ולצידם מתאר ספל בקו בהיר.",
                "svg": _svg_wrap(
                    '<circle cx="30" cy="35" r="4" fill="#256f68"/><circle cx="145" cy="35" r="4" fill="#256f68"/>'
                    '<line x1="30" y1="35" x2="145" y2="35" stroke="#202124" stroke-width="2"/>'
                    '<circle cx="30" cy="70" r="4" fill="#256f68"/><circle cx="145" cy="85" r="4" fill="#256f68"/>'
                    '<line x1="30" y1="70" x2="145" y2="85" stroke="#202124" stroke-width="2"/>'
                    '<circle cx="30" cy="115" r="4" fill="#256f68"/><circle cx="145" cy="105" r="4" fill="#256f68"/>'
                    '<line x1="30" y1="115" x2="145" y2="105" stroke="#202124" stroke-width="2"/>'
                    '<line x1="205" y1="30" x2="205" y2="140" stroke="#9aa0a6" stroke-dasharray="3 3"/>'
                    '<ellipse cx="205" cy="48" rx="24" ry="8" fill="none" stroke="#202124" stroke-width="2"/>'
                    '<path d="M181 48 L185 122 Q205 132 225 122 L229 48" fill="none" stroke="#202124" stroke-width="2"/>'
                    '<path d="M227 62 Q246 65 246 86 Q246 107 226 108" fill="none" stroke="#202124" stroke-width="2"/>',
                    "תוצר סופי שיעור 1",
                ),
            },
            "step_by_step": [
                {
                    "step": 1,
                    "title": "שלב 1: סימון שתי נקודות יעד ברורות",
                    "caption": "מסמנים נקודת התחלה ונקודת סיום לפני שמניחים את העיפרון לקו.",
                    "svg": _svg_wrap(
                        '<circle cx="45" cy="85" r="5" fill="#256f68"/>'
                        '<circle cx="215" cy="85" r="5" fill="#256f68"/>'
                        '<text x="45" y="65" font-size="11" fill="#62666d" text-anchor="middle">התחלה</text>'
                        '<text x="215" y="65" font-size="11" fill="#62666d" text-anchor="middle">יעד למבט</text>',
                        "שלב 1 סימון נקודות",
                    ),
                },
                {
                    "step": 2,
                    "title": "שלב 2: תנועת אימון באוויר (Ghosting)",
                    "caption": "מניעים את היד מהכתף פעמיים מעל הדף מבלי לגעת בנייר.",
                    "svg": _svg_wrap(
                        '<circle cx="45" cy="85" r="5" fill="#256f68"/>'
                        '<circle cx="215" cy="85" r="5" fill="#256f68"/>'
                        '<path d="M45 80 Q130 68 215 80" fill="none" stroke="#256f68" stroke-width="1.8" stroke-dasharray="5 4"/>'
                        '<polygon points="215,80 206,76 207,84" fill="#256f68"/>',
                        "שלב 2 תנועה באוויר",
                    ),
                },
                {
                    "step": 3,
                    "title": "שלב 3: מתיחת קו אחד רציף ובטוח",
                    "caption": "מורידים את העיפרון ומושכים קו אחד נקי אל נקודת היעד.",
                    "svg": _svg_wrap(
                        '<circle cx="45" cy="85" r="5" fill="#256f68"/>'
                        '<circle cx="215" cy="85" r="5" fill="#256f68"/>'
                        '<line x1="45" y1="85" x2="215" y2="85" stroke="#202124" stroke-width="2.4"/>',
                        "שלב 3 קו רציף",
                    ),
                },
            ],
            "common_mistake": {
                "title": "שגיאה נפוצה: 'קו פרוותי' וקטוע",
                "caption": "שרטוט איטי במקטעים קטנים חופפים מתוך תנועת אצבעות נוקשה.",
                "svg": _svg_wrap(
                    '<circle cx="45" cy="85" r="4" fill="#8a4b14"/>'
                    '<circle cx="215" cy="85" r="4" fill="#8a4b14"/>'
                    '<line x1="45" y1="86" x2="82" y2="81" stroke="#8a4b14" stroke-width="2"/>'
                    '<line x1="74" y1="89" x2="115" y2="83" stroke="#8a4b14" stroke-width="2"/>'
                    '<line x1="108" y1="87" x2="152" y2="91" stroke="#8a4b14" stroke-width="2"/>'
                    '<line x1="144" y1="82" x2="186" y2="88" stroke="#8a4b14" stroke-width="2"/>'
                    '<line x1="178" y1="84" x2="215" y2="86" stroke="#8a4b14" stroke-width="2"/>',
                    "שגיאה נפוצה קו פרוותי",
                ),
            },
            "correction_demo": {
                "title": "הדגמת התיקון: קו אחד מכתף משוחררת",
                "caption": "עדיף קו אחד רציף ובהיר (גם אם סטה במילימטר) על פני קו מהוסס וקטוע.",
                "svg": _svg_wrap(
                    '<line x1="45" y1="62" x2="215" y2="62" stroke="#9aa0a6" stroke-width="1.3"/>'
                    '<line x1="45" y1="105" x2="215" y2="105" stroke="#256f68" stroke-width="2.5"/>'
                    '<text x="130" y="50" font-size="11" fill="#62666d" text-anchor="middle">1. קו בנייה בהיר כנוצה</text>'
                    '<text x="130" y="130" font-size="11" fill="#256f68" text-anchor="middle">2. קו סופי רציף בתנועה אחת</text>',
                    "תיקון קו רציף",
                ),
            },
        }

    if lesson_id == "w1_d2":
        return {
            "final_product": {
                "title": "תוצר סופי: מקבילים ומסגרות פרופורציה",
                "caption": "קבוצות קווים מקבילים ומלבנים ישרים המחולקים בצירי אמצע.",
                "svg": _svg_wrap(
                    '<line x1="25" y1="35" x2="110" y2="35" stroke="#202124" stroke-width="2"/>'
                    '<line x1="25" y1="55" x2="110" y2="55" stroke="#202124" stroke-width="2"/>'
                    '<line x1="25" y1="75" x2="110" y2="75" stroke="#202124" stroke-width="2"/>'
                    '<rect x="135" y="30" width="95" height="110" fill="none" stroke="#202124" stroke-width="2"/>'
                    '<line x1="182.5" y1="30" x2="182.5" y2="140" stroke="#256f68" stroke-dasharray="4 3"/>'
                    '<line x1="135" y1="85" x2="230" y2="85" stroke="#256f68" stroke-dasharray="4 3"/>',
                    "תוצר סופי שיעור 2",
                ),
            },
            "step_by_step": [
                {
                    "step": 1,
                    "title": "שלב 1: שני קווים אופקיים מקבילים",
                    "caption": "קובעים את הגבול העליון והתחתון של המסגרת.",
                    "svg": _svg_wrap(
                        '<line x1="65" y1="40" x2="195" y2="40" stroke="#202124" stroke-width="2"/>'
                        '<line x1="65" y1="130" x2="195" y2="130" stroke="#202124" stroke-width="2"/>',
                        "שלב 1 קווים אופקיים",
                    ),
                },
                {
                    "step": 2,
                    "title": "שלב 2: סגירת הדפנות האנכיות",
                    "caption": "משווים את הקווים האנכיים לשולי הדף כדי שלא ייטו הצידה.",
                    "svg": _svg_wrap(
                        '<rect x="65" y="40" width="130" height="90" fill="none" stroke="#202124" stroke-width="2"/>',
                        "שלב 2 סגירת מלבן",
                    ),
                },
                {
                    "step": 3,
                    "title": "שלב 3: הוספת ציר סימטריה מרכזי",
                    "caption": "חוצים את המלבן בקו אנכי ואופקי בהיר לבדיקת שוויון שני הצדדים.",
                    "svg": _svg_wrap(
                        '<rect x="65" y="40" width="130" height="90" fill="none" stroke="#202124" stroke-width="2"/>'
                        '<line x1="130" y1="32" x2="130" y2="138" stroke="#256f68" stroke-width="1.6" stroke-dasharray="4 3"/>'
                        '<line x1="57" y1="85" x2="203" y2="85" stroke="#256f68" stroke-width="1.6" stroke-dasharray="4 3"/>',
                        "שלב 3 צירי אמצע",
                    ),
                },
            ],
            "common_mistake": {
                "title": "שגיאה נפוצה: מלבן טרפזי נוטה",
                "caption": "הדפנות מתקרבות זו לזו בחלק התחתון במקום להישאר מקבילות.",
                "svg": _svg_wrap(
                    '<polygon points="65,40 195,40 170,130 88,130" fill="none" stroke="#8a4b14" stroke-width="2"/>',
                    "שגיאה נפוצה מלבן טרפזי",
                ),
            },
            "correction_demo": {
                "title": "הדגמת התיקון: השוואת רוחב עליון ותחתון",
                "caption": "בדיקת מרחק שווה מציר האמצע בחלק העליון ובחלק התחתון של המסגרת.",
                "svg": _svg_wrap(
                    '<rect x="65" y="40" width="130" height="90" fill="none" stroke="#256f68" stroke-width="2.2"/>'
                    '<line x1="130" y1="35" x2="130" y2="135" stroke="#256f68" stroke-dasharray="4 3"/>',
                    "תיקון מלבן מאוזן",
                ),
            },
        }

    if lesson_id == "w1_d3":
        return {
            "final_product": {
                "title": "תוצר סופי: עיגולים בהקפה כפולה ועיגול חסום בריבוע",
                "caption": "עיגולים מאוזנים שגובהם שווה לרוחבם בזכות תנועה סיבובית מהכתף.",
                "svg": _svg_wrap(
                    '<rect x="30" y="35" width="96" height="96" fill="none" stroke="#9aa0a6" stroke-dasharray="4 3"/>'
                    '<circle cx="78" cy="83" r="48" fill="none" stroke="#202124" stroke-width="2"/>'
                    '<circle cx="190" cy="85" r="42" fill="none" stroke="#202124" stroke-width="2"/>'
                    '<path d="M188 43 Q198 30 206 36" fill="none" stroke="#256f68" stroke-width="2"/>',
                    "תוצר סופי שיעור 3",
                ),
            },
            "step_by_step": [
                {
                    "step": 1,
                    "title": "שלב 1: ריבוע וצירי אמצע (+)",
                    "caption": "מסמנים ריבוע וצלב מרכזי שקובע את 4 נקודות המגע של העיגול.",
                    "svg": _svg_wrap(
                        '<rect x="80" y="35" width="100" height="100" fill="none" stroke="#9aa0a6"/>'
                        '<line x1="130" y1="35" x2="130" y2="135" stroke="#256f68" stroke-dasharray="3 3"/>'
                        '<line x1="80" y1="85" x2="180" y2="85" stroke="#256f68" stroke-dasharray="3 3"/>',
                        "שלב 1 ריבוע וצלב",
                    ),
                },
                {
                    "step": 2,
                    "title": "שלב 2: סיבוב באוויר ו-2 הקפות קלות",
                    "caption": "מקיפים פעמיים בקו חלש מאוד העובר דרך 4 נקודות המגע.",
                    "svg": _svg_wrap(
                        '<rect x="80" y="35" width="100" height="100" fill="none" stroke="#d8dbe0"/>'
                        '<circle cx="130" cy="85" r="50" fill="none" stroke="#9aa0a6" stroke-width="1.5"/>'
                        '<ellipse cx="130" cy="85" rx="52" ry="48" fill="none" stroke="#9aa0a6" stroke-width="1.2"/>',
                        "שלב 2 שתי הקפות",
                    ),
                },
                {
                    "step": 3,
                    "title": "שלב 3: בחירת הקו המדויק והדגשה עדינה",
                    "caption": "מדגישים את מסלול העיגול המאוזן ביותר מתוך ההקפות הבהירות.",
                    "svg": _svg_wrap(
                        '<circle cx="130" cy="85" r="50" fill="none" stroke="#202124" stroke-width="2.4"/>',
                        "שלב 3 עיגול מאוזן",
                    ),
                },
            ],
            "common_mistake": {
                "title": "שגיאה נפוצה: עיגול מעוך ונוקשה בקו איטי",
                "caption": "ציור איטי מהאצבעות יוצר צורת תפוח-אדמה א-סימטרית עם בליטות.",
                "svg": _svg_wrap(
                    '<path d="M90 60 Q135 35 175 65 Q190 105 150 130 Q95 138 78 100 Z" fill="none" stroke="#8a4b14" stroke-width="2.2"/>',
                    "שגיאה נפוצה עיגול מעוך",
                ),
            },
            "correction_demo": {
                "title": "הדגמת התיקון: ציר שווה-זרועות וסיבוב כתף",
                "caption": "שמירה על מרחק שווה מהמרכז לכל 4 הכיוונים.",
                "svg": _svg_wrap(
                    '<line x1="130" y1="35" x2="130" y2="135" stroke="#256f68" stroke-dasharray="3 3"/>'
                    '<line x1="80" y1="85" x2="180" y2="85" stroke="#256f68" stroke-dasharray="3 3"/>'
                    '<circle cx="130" cy="85" r="50" fill="none" stroke="#256f68" stroke-width="2.4"/>',
                    "תיקון עיגול מאוזן",
                ),
            },
        }

    if lesson_id == "w1_d4":
        return {
            "final_product": {
                "title": "תוצר סופי: סולם אליפסות וגליל תלת-ממדי",
                "caption": "אליפסות סימטריות סביב ציר מרכזי עם קצוות מעוגלים ברכות.",
                "svg": _svg_wrap(
                    '<line x1="75" y1="20" x2="75" y2="150" stroke="#256f68" stroke-dasharray="3 3"/>'
                    '<ellipse cx="75" cy="40" rx="42" ry="7" fill="none" stroke="#202124" stroke-width="1.8"/>'
                    '<ellipse cx="75" cy="75" rx="42" ry="14" fill="none" stroke="#202124" stroke-width="1.8"/>'
                    '<ellipse cx="75" cy="120" rx="42" ry="22" fill="none" stroke="#202124" stroke-width="1.8"/>'
                    '<line x1="195" y1="25" x2="195" y2="145" stroke="#256f68" stroke-dasharray="3 3"/>'
                    '<ellipse cx="195" cy="48" rx="34" ry="11" fill="none" stroke="#202124" stroke-width="2"/>'
                    '<ellipse cx="195" cy="125" rx="34" ry="14" fill="none" stroke="#202124" stroke-width="2"/>'
                    '<line x1="161" y1="48" x2="161" y2="125" stroke="#202124" stroke-width="2"/>'
                    '<line x1="229" y1="48" x2="229" y2="125" stroke="#202124" stroke-width="2"/>',
                    "תוצר סופי שיעור 4",
                ),
            },
            "step_by_step": [
                {
                    "step": 1,
                    "title": "שלב 1: ציר אנכי וציר אופקי מאונכים (90°)",
                    "caption": "הציר האופקי קובע את רוחב האליפסה והאנכי את גובהה.",
                    "svg": _svg_wrap(
                        '<line x1="130" y1="30" x2="130" y2="140" stroke="#256f68" stroke-width="1.6" stroke-dasharray="4 3"/>'
                        '<line x1="60" y1="85" x2="200" y2="85" stroke="#256f68" stroke-width="1.6"/>',
                        "שלב 1 צירים לאליפסה",
                    ),
                },
                {
                    "step": 2,
                    "title": "שלב 2: סימון קשתות מעוגלות בקצוות",
                    "caption": "מוודאים ששני הקצוות מתעגלים כפרסה ולא נסגרים בזווית חדה.",
                    "svg": _svg_wrap(
                        '<line x1="60" y1="85" x2="200" y2="85" stroke="#d8dbe0"/>'
                        '<path d="M72 72 Q55 85 72 98" fill="none" stroke="#256f68" stroke-width="2.4"/>'
                        '<path d="M188 72 Q205 85 188 98" fill="none" stroke="#256f68" stroke-width="2.4"/>',
                        "שלב 2 קצוות מעוגלים",
                    ),
                },
                {
                    "step": 3,
                    "title": "שלב 3: השלמת האליפסה בשתי הקפות רכות",
                    "caption": "החצי העליון והחצי התחתון שווים בגובהם כראי.",
                    "svg": _svg_wrap(
                        '<line x1="60" y1="85" x2="200" y2="85" stroke="#256f68" stroke-dasharray="3 3"/>'
                        '<ellipse cx="130" cy="85" rx="70" ry="24" fill="none" stroke="#202124" stroke-width="2.3"/>',
                        "שלב 3 אליפסה שלמה",
                    ),
                },
            ],
            "common_mistake": {
                "title": "שגיאה נפוצה: אליפסת 'לימון/עין' עם קצוות חדים",
                "caption": "חיבור שתי קשתות בזווית חדה בקצוות הורס את תחושת הנפח העגול.",
                "svg": _svg_wrap(
                    '<path d="M60 85 Q130 50 200 85 Q130 120 60 85 Z" fill="none" stroke="#8a4b14" stroke-width="2.2"/>',
                    "שגיאה נפוצה קצוות לימון",
                ),
            },
            "correction_demo": {
                "title": "הדגמת התיקון: קצוות עגולים וסימטריה סביב הציר",
                "caption": "האליפסה מסתובבת ברכות בקצוות ושומרת על גובה שווה מעל ומתחת לציר.",
                "svg": _svg_wrap(
                    '<line x1="60" y1="85" x2="200" y2="85" stroke="#256f68" stroke-dasharray="3 3"/>'
                    '<ellipse cx="130" cy="85" rx="70" ry="24" fill="none" stroke="#256f68" stroke-width="2.4"/>',
                    "תיקון אליפסה מעוגלת",
                ),
            },
        }

    # Default / w1_d5 cup construction and general structured forms
    return {
        "final_product": {
            "title": "תוצר סופי: בניית כוס/ספל תלת-ממדי מצירים ואליפסות",
            "caption": "כוס בנויה סביב ציר סימטריה מרכזי, אליפסה עליונה פתוחה ובסיס אליפטי מעוגל ויציב.",
            "svg": _svg_wrap(
                '<rect x="85" y="30" width="90" height="112" fill="none" stroke="#d8dbe0" stroke-dasharray="3 3"/>'
                '<line x1="130" y1="20" x2="130" y2="152" stroke="#256f68" stroke-dasharray="4 3"/>'
                '<ellipse cx="130" cy="42" rx="42" ry="12" fill="none" stroke="#202124" stroke-width="2.2"/>'
                '<ellipse cx="130" cy="130" rx="34" ry="11" fill="none" stroke="#9aa0a6" stroke-dasharray="3 3"/>'
                '<path d="M96 130 Q130 143 164 130" fill="none" stroke="#202124" stroke-width="2.2"/>'
                '<line x1="88" y1="42" x2="96" y2="130" stroke="#202124" stroke-width="2.2"/>'
                '<line x1="172" y1="42" x2="164" y2="130" stroke="#202124" stroke-width="2.2"/>'
                '<path d="M170 60 Q198 64 198 90 Q198 116 166 116" fill="none" stroke="#202124" stroke-width="2"/>',
                "תוצר סופי בניית כוס",
            ),
        },
        "step_by_step": [
            {
                "step": 1,
                "title": "שלב 1: מלבן פרופורציות וציר סימטריה אנכי",
                "caption": "קובעים את היחס בין גובה הכוס לרוחבה ומסמנים קו אמצע אנכי.",
                "svg": _svg_wrap(
                    '<rect x="85" y="30" width="90" height="110" fill="none" stroke="#9aa0a6" stroke-width="1.6"/>'
                    '<line x1="130" y1="20" x2="130" y2="150" stroke="#256f68" stroke-width="1.8" stroke-dasharray="4 3"/>',
                    "שלב 1 מלבן וציר",
                ),
            },
            {
                "step": 2,
                "title": "שלב 2: שרטוט האליפסה העליונה והתחתונה",
                "caption": "מציירים אליפסה מלאה למעלה ואליפסה מלאה (בקו בהיר) גם בבסיס הכוס.",
                "svg": _svg_wrap(
                    '<line x1="130" y1="20" x2="130" y2="150" stroke="#256f68" stroke-dasharray="4 3"/>'
                    '<ellipse cx="130" cy="42" rx="42" ry="12" fill="none" stroke="#202124" stroke-width="1.8"/>'
                    '<ellipse cx="130" cy="130" rx="34" ry="11" fill="none" stroke="#202124" stroke-width="1.8"/>',
                    "שלב 2 שתי אליפסות",
                ),
            },
            {
                "step": 3,
                "title": "שלב 3: חיבור הדפנות והדגשת הקשת הקדמית",
                "caption": "מחברים את קצוות האליפסות ומדגישים את קו הבסיס הקדמי המעוגל.",
                "svg": _svg_wrap(
                    '<line x1="130" y1="20" x2="130" y2="150" stroke="#256f68" stroke-dasharray="4 3"/>'
                    '<ellipse cx="130" cy="42" rx="42" ry="12" fill="none" stroke="#202124" stroke-width="2.2"/>'
                    '<path d="M88 42 L96 130 Q130 143 164 130 L172 42" fill="none" stroke="#202124" stroke-width="2.2"/>',
                    "שלב 3 חיבור דפנות",
                ),
            },
        ],
        "common_mistake": {
            "title": "שגיאה נפוצה: פתח עליון צר/שפיצי ובסיס ישר ושטוח",
            "caption": "כאשר בסיס הכוס מצויר כקו ישר אופקי והפתח העליון שטוח, הכוס מאבדת את הנפח התלת-ממדי שלה.",
            "svg": _svg_wrap(
                '<path d="M95 50 Q130 43 165 50 Q130 57 95 50 Z" fill="none" stroke="#8a4b14" stroke-width="2"/>'
                '<line x1="95" y1="50" x2="100" y2="132" stroke="#8a4b14" stroke-width="2"/>'
                '<line x1="165" y1="50" x2="160" y2="132" stroke="#8a4b14" stroke-width="2"/>'
                '<line x1="100" y1="132" x2="160" y2="132" stroke="#8a4b14" stroke-width="2.4"/>',
                "שגיאה נפוצה בסיס שטוח",
            ),
        },
        "correction_demo": {
            "title": "הדגמת התיקון: אליפסה סימטרית ובסיס מקביל לפתח",
            "caption": "קשת הבסיס מתעגלת במקביל לחלק הקדמי של האליפסה העליונה.",
            "svg": _svg_wrap(
                '<line x1="130" y1="22" x2="130" y2="148" stroke="#256f68" stroke-dasharray="4 3"/>'
                '<ellipse cx="130" cy="42" rx="42" ry="12" fill="none" stroke="#256f68" stroke-width="2.3"/>'
                '<path d="M88 42 L96 130 Q130 143 164 130 L172 42" fill="none" stroke="#256f68" stroke-width="2.3"/>',
                "תיקון כוס תלת ממדית",
            ),
        },
    }


def _build_generated_lesson(week: dict[str, Any], day_number: int) -> dict[str, Any]:
    week_num = week["week_number"]
    lesson_id = f"w{week_num}_d{day_number}"
    topic = week["topic"]
    core_skill = week["core_skill"]
    skill_id = week["primary_skill_id"]
    day_focus_titles = {
        1: "היכרות עם העיקרון ותרגול מודרך בסיסי",
        2: "דיוק ומדידה חזותית של המיומנות",
        3: "יישום על צורות פשוטות מהתבוננות",
        4: "שילוב דרגת קושי גבוהה יותר ואתגר",
        5: "משימה מסכמת שבועית והשוואת התקדמות",
    }
    sub_title = day_focus_titles.get(day_number, "תרגול ממוקד")
    return {
        "lesson_id": lesson_id,
        "week_number": week_num,
        "day_number": day_number,
        "title": f"שבוע {week_num} שיעור {day_number}: {topic} — {sub_title}",
        "skill_id": skill_id,
        "categories": week["categories"],
        "duration_minutes": 30,
        "is_diagnostic": day_number == 5,
        "learning_goal": f"לפתח שליטה ב{core_skill} ({topic}) באמצעות תרגול ממוקד והתבוננות.",
        "desired_outcome": f"ביצוע ברור של תרגיל {core_skill} תוך שמירה על עקרונות הבנייה והקו.",
        "stages": {
            "warmup": {
                "title": "א. חימום — 5 דקות: רענון שליטה בקו ובצורות קודמות",
                "duration_minutes": 5,
                "instructions": "מתח 5 קווים ישרים מכתף משוחררת ו-3 אליפסות סימטריות סביב ציר לפני תחילת הנושא החדש.",
                "checklist": ["קו בנייה בהיר ורציף", "תנועה חופשית מהכתף"],
            },
            "demo": {
                "title": f"ב. הסבר והדגמה — 5 דקות: {topic} ({core_skill})",
                "duration_minutes": 5,
                "explanation": week["description"],
                "key_principle": f"התחל תמיד מקווי בנייה בהירים ופשוטים לבדיקת {core_skill} לפני הדגשת פרטים.",
            },
            "practice": {
                "title": f"ג. תרגול מעשי — 15 דקות: {core_skill}",
                "duration_minutes": 15,
                "what_to_draw": f"בצע תרגיל ממוקד בנושא '{topic}' ({core_skill}) על חפץ אמיתי המונח מולך או לפי תבנית השיעור.",
                "how_to_start": "סמן תחילה מסגרת פרופורציה וציר מרכזי בקו חלש מאוד.",
                "what_to_check": f"בדוק את ה-{core_skill} ביחס לקווי הבנייה לפני מעבר לקו כהה.",
                "basic_exercise": f"תרגיל בסיסי ב{topic}: התמקד ב-{core_skill} על עצם בודד ופשוט.",
                "challenge_exercise": f"תרגיל אתגר ב{topic}: שלב שני עצמים במרחב תוך הקפדה על {core_skill}.",
            },
            "feedback": {
                "title": "ד. בדיקה ומשוב — 5 דקות",
                "duration_minutes": 5,
                "instructions": "העלה צילום ברור של הציור לקבלת ניתוח עד 3 נקודות לשיפור והנחיית תיקון מרכזית אחת.",
                "observation_prompt": f"התבונן בציור: האם ה-{core_skill} עקבי בין כל חלקי הציור?",
            },
            "decision": {
                "title": "ה. החלטה על המשך",
                "duration_minutes": 2,
                "instructions": "לאחר המשוב, בחר אם להעלות גרסה מתוקנת, לתרגל שוב עם הסבר חלופי, או להתקדם לשיעור הבא.",
            },
        },
        "alternative_explanation": f"פרק את המשימה לשני שלבים נפרדים: תחילה סמן רק את קווי הבנייה הבהירים של {core_skill}, בדוק אותם ממרחק זרוע, ורק אז המשך.",
        "visual_materials": _visual_materials_for_lesson(lesson_id, skill_id, week_num),
    }


@lru_cache
def load_curriculum() -> dict[str, Any]:
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    lessons_by_id: dict[str, dict[str, Any]] = {}
    ordered_lessons: list[dict[str, Any]] = []

    for lesson in raw.get("week_1_lessons", []):
        enriched = dict(lesson)
        enriched["visual_materials"] = _visual_materials_for_lesson(
            enriched["lesson_id"], enriched["skill_id"], enriched["week_number"]
        )
        lessons_by_id[enriched["lesson_id"]] = enriched
        ordered_lessons.append(enriched)

    for week in raw.get("weeks", []):
        w_num = week["week_number"]
        for day_num in range(1, 6):
            l_id = f"w{w_num}_d{day_num}"
            if l_id not in lessons_by_id:
                generated = _build_generated_lesson(week, day_num)
                lessons_by_id[l_id] = generated
                ordered_lessons.append(generated)

    raw["lessons"] = ordered_lessons
    raw["lessons_by_id"] = lessons_by_id
    return raw


def get_lesson(lesson_id: str) -> dict[str, Any] | None:
    curriculum = load_curriculum()
    return curriculum["lessons_by_id"].get(lesson_id)


def get_next_lesson_id(current_lesson_id: str) -> str:
    curriculum = load_curriculum()
    ordered = curriculum["lessons"]
    for idx, item in enumerate(ordered):
        if item["lesson_id"] == current_lesson_id:
            if idx + 1 < len(ordered):
                return ordered[idx + 1]["lesson_id"]
            return current_lesson_id
    return "w1_d1"


def score_to_rubric_level(score: float, observation_count: int = 1) -> int:
    """Map continuous skill score (0.0-1.0) and exercise count to Rubric 0-3.

    Mastery progression requires multiple exercises rather than a single image score:
    - Level 3 (Independent Mastery) requires >= 2 observations and score >= 0.80.
    - Level 2 (Reasonable Control) requires score >= 0.60 (or >= 0.55 with >= 2 observations).
    - Level 1 (Initial Control) requires score >= 0.30.
    - Level 0 (Not Yet Acquired) for score < 0.30 or 0 observations.
    """
    if observation_count <= 0 or score < 0.30:
        return 0
    if score >= 0.80 and observation_count >= 2:
        return 3
    if score >= 0.60:
        return 2
    return 1


def rubric_label_he(level: int) -> str:
    labels = load_curriculum().get("rubric_levels", {})
    return labels.get(str(level), labels.get("0", "טרם נרכשה"))

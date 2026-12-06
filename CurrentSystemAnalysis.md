# ניתוח המערכת הקיימת — `drawMentor` (`CurrentSystemAnalysis.md`)

**נתיב הפרויקט:** `c:\workspace\drawMentor`  
**פורט הרצה:** `8011` (`http://127.0.0.1:8011/`)  
**טכנולוגיות ליבה:** Python 3.12+, FastAPI, SQLAlchemy 2.0 (SQLite `drawmentor.db`), Pydantic v2, Vanilla HTML/CSS/JS (RTL + דו-לשוני עברית/אנגלית), OpenAI Responses API (`gpt-4.1-mini` עם `strict: true` JSON Schema) + `MockModelProvider` לבדיקות אופליין.

---

## 1. מבנה הפרויקט הקיים

```text
c:\workspace\drawMentor\
├── pyproject.toml                 # הגדרות חבילה ותלויות (FastAPI, SQLAlchemy, Alembic, httpx, pytest)
├── README.md                      # הוראות הרצה ובדיקה
├── start-drawmentor.bat           # סקריפט הפעלה מהירה ופתיחת דפדפן בפורט 8011
├── scripts\
│   └── start-drawmentor.ps1       # ניהול תהליך Uvicorn ברקע ובדיקת /health
├── alembic\                       # תשתית מיגרציות (0001_initial.py)
├── drawmentor\
│   ├── main.py                    # אתחול FastAPI, חיבור ראוטרים ומיפוי קבצים סטטיים (/ ו-/static ו-/images)
│   ├── config.py                  # הגדרות Pydantic Settings (.env)
│   ├── contracts.py               # חוזי סוכנים גנריים: AgentContext, AgentRequest, AgentResponse, Agent
│   ├── dependencies.py            # הזרקת תלויות (get_db, get_model_provider, get_image_storage, get_workflow)
│   ├── model_provider.py          # פרוטוקול ModelProvider, MockModelProvider ו-OpenAIModelProvider
│   ├── workflow.py                # DrawingFeedbackWorkflow (תזמור AssessmentAgent -> TeachingAgent)
│   ├── feedback_quality.py        # ולידציית עקביות פיזיקלית של אור וצל בעברית ובאנגלית
│   ├── repositories.py            # StudentRepository (יצירה, עדכון ושליפת פרופיל תלמיד)
│   ├── api.py                     # נתיבי ה-REST API הציבוריים והפנימיים
│   ├── agents\
│   │   ├── assessment.py          # AssessmentAgent — ניתוח חזותי של הציור בלבד (ללא הוראה)
│   │   └── teaching.py            # TeachingAgent — הפקת משוב פדגוגי ותרגיל המשך מתוך ממצאי ההערכה בלבד
│   ├── db\
│   │   ├── models.py              # מודלי SQLAlchemy: Student, Drawing, Assessment, TeachingFeedback, StudentSkillObservation
│   │   └── session.py             # ניהול חיבור SQLite והשלמת עמודות תאימות אוטומטית (_ensure_sqlite_compat_columns)
│   ├── schemas\
│   │   ├── api.py                 # סכמות בקשה/תגובה של ה-API
│   │   ├── assessment.py          # סכמות קלט/פלט של AssessmentAgent (כולל ImageRegion ו-VisualFinding)
│   │   └── teaching.py            # סכמות קלט/פלט של TeachingAgent (FeedbackPoint, Exercise)
│   ├── services\
│   │   └── image_storage.py       # LocalImageStorageService לשמירת תמונות ב-data/images
│   └── web\
│       ├── index.html             # מסך עבודה ראשי (העלאת ציור, כלי סיבוב/ניגודיות, משוב, מיומנויות והיסטוריה)
│       ├── app.js                 # לוגיקת צד-לקוח למסך הראשי + תרגום דו-לשוני (עברית/אנגלית)
│       ├── students.html          # מסך קליטת/עריכת פרופיל תלמיד
│       ├── student.js             # לוגיקת קליטת תלמיד ושמירת מזהה תלמיד ב-localStorage
│       └── styles.css             # עיצוב רספונסיבי תומך RTL ודיאגרמות CSS לקובייה/אור/צל/פרספקטיבה
└── tests\                         # חבילת בדיקות אוטומטיות (pytest)
    ├── conftest.py
    ├── test_agents.py
    ├── test_api.py
    ├── test_dependencies.py
    ├── test_feedback_quality.py
    ├── test_model_provider.py
    └── test_workflow.py
```

---

## 2. ניתוח רכיבי המערכת הקיימים

### א. ממשק המשתמש (`drawmentor/web/`)
1. **מסך ראשי ([`index.html`](file:///c:/workspace/drawMentor/drawmentor/web/index.html), [`app.js`](file:///c:/workspace/drawMentor/drawmentor/web/app.js)):**
   - תומך ב-RTL ובעברית כברירת מחדל (עם כפתור החלפה לאנגלית).
   - מציג את התלמיד הפעיל (`localStorage: drawmentor-student-id`, ברירת מחדל `student-1`) וקישור למסך תלמיד.
   - כולל כלי עיבוד מקדים לתמונה על גבי `Canvas` לפני שליחה: סיבוב שמאלה/ימינה (`90°`), כוונון ניגודיות (`80%–140%`), והצגת שכבת-על (`SVG`) של חצי אור וצל.
   - טופס העלאה חופשי עם ערכי ברירת מחדל קבועים ("צייר קובייה עם מקור אור אחד", כוונה, מקור אור, וצ'קבוקסים לבחירת קטגוריות: פרספקטיבה, אור וצל, איכות קו, פרופורציה, צורה).
   - אזור תוצאות המציג:
     - תצוגה מקדימה של הציור שהועלה.
     - מדריך חזותי קבוע של קובייה עם קרן אור וצל (`visual-guide`).
     - כרטיסי משוב: חוזקה (`strength`), שיפור מרכזי (`primary_improvement`), ותרגיל המשך עם שלבים מתקפלים (`<details>`) המציגים דיאגרמת CSS קטנה לפי מילות מפתח.
     - רשימת התקדמות מיומנויות (`latest`, `average`, `observations`).
     - רשימת ציורים אחרונים (טקסטואלית בלבד — ללא הצגת תמונות הציורים הקודמים או השוואה חזותית).
2. **מסך קליטת תלמיד ([`students.html`](file:///c:/workspace/drawMentor/drawmentor/web/students.html), [`student.js`](file:///c:/workspace/drawMentor/drawmentor/web/student.js)):**
   - מאפשר יצירה ועריכה של פרופיל תלמיד: מזהה, שם תצוגה, רמת ניסיון (`beginner` / `intermediate` / `advanced` / `unknown`), טון מועדף (`encouraging` / `gentle` / `direct`), אורך משוב (`brief` / `standard` / `detailed`), מטרות לימוד והסכמת פרטיות.

### ב. מסד הנתונים (`drawmentor/db/`)
מנוהל ב-SQLAlchemy מול SQLite ([`models.py`](file:///c:/workspace/drawMentor/drawmentor/db/models.py)) עם מנגנון שדרוג עמודות בטוח ללא מחיקת מידע ב-[`session.py`](file:///c:/workspace/drawMentor/drawmentor/db/session.py):
1. **`students` (`Student`):** `id`, `display_name`, `experience_level`, `preferred_feedback_length`, `preferred_tone`, `learning_goals` (JSON), `preferences_json` (JSON), `privacy_consent`, `created_at`, `updated_at`.
2. **`drawings` (`Drawing`):** `id`, `student_id`, `image_path`, `storage_url`, `mime_type`, `task_description`, `student_intent`, `medium`, `metadata_json` (JSON), `created_at`.
3. **`assessments` (`Assessment`):** `id`, `request_id`, `drawing_id`, `payload_json` (JSON), `confidence`, `created_at`.
4. **`teaching_feedback` (`TeachingFeedback`):** `id`, `request_id`, `assessment_id`, `payload_json` (JSON), `confidence`, `created_at`.
5. **`student_skill_observations` (`StudentSkillObservation`):** `id`, `student_id`, `drawing_id`, `skill_id`, `score` (`0.0–1.0`), `confidence`, `evidence_finding_ids` (JSON), `created_at`.

### ג. מנגנון השיעורים ותוכנית הלימודים
- **חסר במערכת הקיימת:** כיום אין במערכת ישות של תוכנית לימודים (Curriculum), שבועות לימוד (1–12), שיעורים מובנים (5 שלבים לשיעור), או מצבי למידה (לימוד מודרך / תרגול חופשי / אתגר אישי). המערכת פועלת כרגע כטופס בדיקת ציור בודד (Ad-hoc) עם טקסט ברירת מחדל של קובייה.

### ד. יכולות ה-AI ומנוע ההוראה (`drawmentor/agents/`, `workflow.py`, `feedback_quality.py`)
המערכת בנויה בארכיטקטורה דו-סוכנית מצוינת ומופרדת היטב:
1. **[`AssessmentAgent`](file:///c:/workspace/drawMentor/drawmentor/agents/assessment.py):**
   - מקבל אך ורק את התמונה (`image_url`), תיאור המשימה, כוונת התלמיד, כיוון האור והקטגוריות המבוקשות.
   - מפיק אובייקט מובנה [`AssessmentOutput`](file:///c:/workspace/drawMentor/drawmentor/schemas/assessment.py):
     - `strengths` ו-`improvement_findings` (רשימת `VisualFinding` עם `observation`, `interpretation`, `severity`, `confidence`, `region: ImageRegion(x, y, width, height)`, `evidence`).
     - `skill_assessments` (רשימת `SkillAssessment` עם `skill_id`, `score` בין 0 ל-1, `confidence`, `evidence_finding_ids`).
     - `requires_clarification` ו-`clarification_question` כאשר הכוונה או התמונה אינם ברורים.
2. **[`TeachingAgent`](file:///c:/workspace/drawMentor/drawmentor/agents/teaching.py):**
   - **אינו רואה את התמונה ישירות** — מקבל אך ורק את ה-`AssessmentOutput` המאומת ואת העדפות התלמיד (`TeachingPreferences`), כדי למנוע המצאת ממצאים חזותיים שלא זוהו בשלב ההערכה.
   - מפיק [`TeachingOutput`](file:///c:/workspace/drawMentor/drawmentor/schemas/teaching.py): `strength`, `primary_improvement`, `optional_additional_point`, ו-`exercise`.
   - עובר ולידציה כפולה:
     - [`validate_teaching_output`](file:///c:/workspace/drawMentor/drawmentor/agents/teaching.py#L104-L137): מוודא שהמורה משתמש אך ורק ב-`finding_id` וב-`skill_id` שקיימים ב-`AssessmentOutput`.
     - [`validate_feedback_quality`](file:///c:/workspace/drawMentor/drawmentor/feedback_quality.py): מוודא שאין סתירה פיזיקלית בהנחיות אור וצל (בעברית ובאנגלית).

### ה. ניהול התקדמות והיסטוריה
- נשמרות תצפיות מיומנות (`student_skill_observations`) עם ציון רציף `0.0–1.0`, ונשלפות ב-`GET /students/{student_id}/skills` (ציון אחרון, ממוצע, כמות תצפיות).
- נשמרת היסטוריית ציורים (`GET /students/{student_id}/drawings`) והיסטוריית משובים (`GET /students/{student_id}/feedback`).
- **מה חסר בניהול ההתקדמות:**
  - אין סולם Rubric מפורש של `0–3` (`0` טרם נרכשה, `1` שליטה ראשונית, `2` שליטה סבירה עם טעויות, `3` שליטה עצמאית).
  - אין קישור בין ניסיון מקורי לניסיון מתוקן (`parent_drawing_id` / `attempt_number` / `lesson_id`).
  - אין מעקב אחר השלמת שלבי שיעור, קשיים חוזרים, והחלטת מורה על המשך (קידום שיעור / תרגול נוסף / הסבר חלופי) או בקשת מעבר ידני של התלמיד.

---

## 3. נקודות חוזק ארכיטקטוניות לשימור מלא
1. **הפרדת הרשויות בין `AssessmentAgent` ל-`TeachingAgent`** והוולידציה הקשיחה ביניהם.
2. **תמיכה מובנית ב-`MockModelProvider` מול `OpenAIModelProvider`** המאפשרת הרצת בדיקות אוטומטיות מלאות ללא תלות ברשת וללא שבירה בעת נפילת AI.
3. **כלים מובנים לעיבוד מקדים של הציור בדפדפן (`Canvas` סיבוב וניגודיות)** ושמירת תמונת המקור ב-`LocalImageStorageService`.
4. **מנגנון מיגרציה תואם לאחור ב-SQLite (`_ensure_sqlite_compat_columns`)** המאפשר הוספת עמודות וטבלאות ללא פגיעה בנתונים קיימים.
5. **שכבת API קיימת (`/health`, `/students`, `/drawings`, `/feedback`)** המכוסה ב-14 בדיקות אוטומטיות עובדות.

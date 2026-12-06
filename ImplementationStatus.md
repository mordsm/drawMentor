# סטטוס מימוש השדרוג — `drawMentor` (`ImplementationStatus.md`)

**תאריך עדכון:** 2026-11-08  
**נתיב הפרויקט:** `c:\workspace\drawMentor`  
**כתובת המערכת:** `http://127.0.0.1:8011/`

---

## 1. מה הושלם במלואו (Completed)

### א. מסמכי ניתוח, תכנון ובדיקות קבלה (סעיף 15)
- [CurrentSystemAnalysis.md](file:///c:/workspace/drawMentor/CurrentSystemAnalysis.md) — ניתוח המערכת הקיימת.
- [GapAnalysis.md](file:///c:/workspace/drawMentor/GapAnalysis.md) — טבלת ניתוח פערים מלאה (קיים / קיים חלקית / חסר).
- [UpgradePlan.md](file:///c:/workspace/drawMentor/UpgradePlan.md) — תוכנית שדרוג מינימלית ומדורגת ללא פגיעה בקיים.
- [AcceptanceTests.md](file:///c:/workspace/drawMentor/AcceptanceTests.md) — מפרט בדיקות קבלה אוטומטיות וידניות.

### ב. תוכנית לימודים מובנית של 12 שבועות ו-Rubrics (סעיפים 3, 4, 7, 10)
- **[`drawmentor/data/curriculum.json`](file:///c:/workspace/drawMentor/drawmentor/data/curriculum.json)** ו-**[`drawmentor/curriculum.py`](file:///c:/workspace/drawMentor/drawmentor/curriculum.py)**:
  - תוכנית לימודים של **12 שבועות × 5 ימים בשבוע (60 שיעורים של כ-30 דקות)** הניתנת לעריכה כקובץ JSON מובנה.
  - **מימוש עשיר ומלא מקצה לקצה לשבוע 1 (5 שיעורים מרמת אפס):**
    1. `w1_d1`: אחיזת עיפרון, לחץ קו וחיבור בין שתי נקודות + ציור התבוננות חופשי ראשון (ציור אבחון).
    2. `w1_d2`: קווים מקבילים, זוויות ובניית מסגרות ביד חופשית.
    3. `w1_d3`: עיגולים שוטפים מתנועת כתף ותיקון קו תוך כדי תנועה.
    4. `w1_d4`: אליפסות בדרגות פתיחה שונות (מניעת "קצוות לימון").
    5. `w1_d5`: ציור כוס/ספל אמיתי מהתבוננות באמצעות צירים ואליפסות (להשוואה מול היום הראשון).
  - **5 שלבים מובנים לכל שיעור:** (א) חימום — 5 דק', (ב) הסבר והדגמה — 5 דק', (ג) תרגול מעשי בסיסי + אתגר — 15 דק', (ד) בדיקה ומשוב — 5 דק', (ה) החלטה על המשך.
  - **חומרי הדגמה חזותיים קבועים (SVG פדגוגיים ללא יצירת AI בכל כניסה):** לכל שיעור קיימים (1) תוצר סופי, (2) 3 שלבי ביצוע מדורגים, (3) שגיאה נפוצה, (4) הדגמת התיקון.
  - **Rubrics בני 4 רמות (`0–3`)** לכל מיומנות (`0` טרם נרכשה, `1` שליטה ראשונית, `2` שליטה סבירה עם טעויות, `3` שליטה עצמאית) והתקדמות המבוססת על ביצועים במספר תרגילים.

### ג. שדרוג מסד הנתונים והתמדת התקדמות (סעיף 9)
- **[`drawmentor/db/models.py`](file:///c:/workspace/drawMentor/drawmentor/db/models.py)** ו-**[`drawmentor/db/session.py`](file:///c:/workspace/drawMentor/drawmentor/db/session.py)**:
  - הרחבת טבלת `students` (`current_week`, `current_lesson_id`, `learning_mode`) וטבלת `drawings` (`lesson_id`, `lesson_stage`, `parent_drawing_id`, `attempt_number`, `is_baseline`) באמצעות מיגרציית SQLite תואמת לאחור ללא מחיקת מידע קיים.
  - הוספת טבלת `student_lesson_progress` (`StudentLessonProgress`) לשמירת סטטוס כל שיעור, מספר ניסיונות, רמת Rubric מיטבית, המלצת המורה ושימוש במעבר ידני (`manual_override`).

### ד. מנוע הוראה אישי (AI Tutor) ומנגנון משוב על ציורים (סעיפים 5, 6, 13)
- **[`drawmentor/agents/assessment.py`](file:///c:/workspace/drawMentor/drawmentor/agents/assessment.py)**, **[`drawmentor/agents/teaching.py`](file:///c:/workspace/drawMentor/drawmentor/agents/teaching.py)** ו-**[`drawmentor/workflow.py`](file:///c:/workspace/drawMentor/drawmentor/workflow.py)**:
  - **בדיקת איכות צילום (`image_quality_status`):** זיהוי תמונה מטושטשת (`blurry`), תאורה חלשה (`poor_lighting`) או זווית מצלמה מעוותת (`distorted_angle`) ובקשת צילום חוזר לפני מתן ציון; וטיפול מותאם בציור חלקי (`partial`).
  - **משוב ממוקד לפי 10 כללי המורה האישי:** זיהוי חוזקה ספציפית, עד 3 נקודות לשיפור (`improvement_points_summary`), בחירת תיקון מרכזי אחד (`primary_improvement`), הסבר **מדוע התיקון חשוב** (`why_it_matters`), ו**שאלת התבוננות** לתלמיד (`observation_question`).
  - **זיהוי קשיים חוזרים והסבר חלופי:** כאשר תלמיד מתקשה באותה מיומנות במספר ניסיונות, המערכת עוברת אוטומטית להמלצת `alternative_explanation` ומציגה גישת הסבר פשוטה יותר.
  - **חוסן בנפילת שירות AI:** מנגנון Fallback מבוקר ב-`DrawingFeedbackWorkflow` המונע קריסה (`503`) בעת כשל רשת/API של ספק ה-AI.

### ה. שדרוג ממשק המשתמש ו-API (סעיפים 8, 11)
- **[`drawmentor/api.py`](file:///c:/workspace/drawMentor/drawmentor/api.py)**:
  - נוספו הנתיבים `GET /curriculum`, `GET /curriculum/lessons/{lesson_id}`, `GET /students/{student_id}/progress`, `POST /students/{student_id}/lesson-decision`, ו-`POST /students/{student_id}/mode` תוך שימור מלא של כל הנתיבים הקיימים.
- **[`drawmentor/web/index.html`](file:///c:/workspace/drawMentor/drawmentor/web/index.html)**, **[`drawmentor/web/app.js`](file:///c:/workspace/drawMentor/drawmentor/web/app.js)**, **[`drawmentor/web/styles.css`](file:///c:/workspace/drawMentor/drawmentor/web/styles.css)**:
  - תמיכה ב-3 מצבי למידה: **לימוד מודרך (ברירת מחדל)**, **תרגול חופשי**, ו**אתגר אישי**.
  - חלוקת מסך השיעור ל-4 האזורים: **אזור הדגמה** (עם דפדוף בשלבים ומודאל הגדלה/Zoom), **אזור הוראות** (5 שלבי השיעור), **אזור עבודה ומשוב** (סימוני תיקון חזותיים בשכבת-על נפרדת ללא שינוי תמונת המקור + העלאת גרסה משופרת + החלטה על המשך ומעבר ידני), ו**אזור התקדמות והשוואת ציורים (לפני/אחרי)**.

### ו. בדיקות אוטומטיות (סעיף 12)
- **[`tests/test_curriculum_and_tutor.py`](file:///c:/workspace/drawMentor/tests/test_curriculum_and_tutor.py)**:
  - נוספו 11 בדיקות קבלה ומקרי קצה חדשות המכסות את כל 10 קריטריוני הקבלה + תמונה מטושטשת, ציור חלקי, קושי חוזר, נפילת AI ושמירת תמונת המקור ללא שינוי.

---

## 2. מה חסר / מיועד להרחבה בהמשך (Remaining / Phase E Expansion)
1. **איורי SVG ייעודיים ומותאמים אישית לכל אחד מ-55 השיעורים של שבועות 2–12:**
   - כרגע כל 60 השיעורים (שבועות 1–12) קיימים ופעילים במלואם ב-API ובממשק עם 5 שלבים לכל שיעור; לשבוע 1 נבנו איורי SVG פדגוגיים ייעודיים לכל שיעור (`w1_d1`–`w1_d5`), בעוד שבועות 2–12 משתמשים בתבנית ההדגמה התלת-ממדית הכללית עד להוספת איורים ייעודיים לכל שבוע.
2. **הדגמות וידאו/אנימציה מוקלטות:**
   - המערכת תומכת כעת ברצף שלבי הדגמה חזותיים מדורגים אינטראקטיביים ובהגדלה (Zoom); במידה ויתווספו קובצי וידאו/אנימציה לתיקיית `web/`, ניתן להציגם באותו אזור הדגמה.

---

## 3. מה לא אומת אוטומטית ודורש אימות שימוש חי (Unverified / Manual Verification)
1. **כיול איכות המשוב של מודל הראייה החי (`OpenAI gpt-4.1-mini`) מול צילומי מחברת אמיתיים של תלמידים ברמות שונות (שלב ד'):**
   - הבדיקות האוטומטיות מאמתות את כל החוזים, הולידציות והזרימה מול `MockModelProvider` ו-Fake Providers; מומלץ לבצע ניסוי חי עם 3–5 צילומי עיפרון אמיתיים של שבוע 1 בכתובת `http://127.0.0.1:8011/`.
2. **הרצת `pytest` בטרמינל המקומי:**
   - להרצת כל הבדיקות האוטומטיות בטרמינל המקומי:
     ```powershell
     cd C:\workspace\drawMentor
     uv run --extra test pytest
     ```
   - להפעלת השרת המעודכן על פורט `8011`:
     ```powershell
     powershell.exe -ExecutionPolicy Bypass -File C:\workspace\drawMentor\scripts\start-drawmentor.ps1 -Restart
     ```

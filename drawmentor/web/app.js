const studentForm = document.querySelector("#student-form");
const drawingForm = document.querySelector("#drawing-form");
const statusEl = document.querySelector("#status");
const preview = document.querySelector("#preview");
const feedbackEl = document.querySelector("#feedback");
const skillsEl = document.querySelector("#skills");
const historyEl = document.querySelector("#history");
const languageToggle = document.querySelector("#language-toggle");
const fileInput = document.querySelector("#drawing-file");
const rotateLeftButton = document.querySelector("#rotate-left");
const rotateRightButton = document.querySelector("#rotate-right");
const toggleOverlayButton = document.querySelector("#toggle-overlay");
const contrastInput = document.querySelector("#contrast");
const previewCanvas = document.querySelector("#preview-canvas");
const previewContext = previewCanvas.getContext("2d");
const annotationOverlay = document.querySelector("#annotation-overlay");
const activeStudentLabel = document.querySelector("#active-student-label");

let selectedImage = null;
let selectedFile = null;
let rotationDegrees = 0;
let overlayVisible = false;

const translations = {
  he: {
    subtitle: "העלו ציור בעיפרון, תארו את התרגיל, וקבלו צעד אימון ממוקד.",
    studentId: "מזהה תלמיד",
    level: "רמה",
    levelBeginner: "מתחיל",
    levelIntermediate: "בינוני",
    levelAdvanced: "מתקדם",
    levelUnknown: "לא ידוע",
    tone: "טון",
    toneEncouraging: "מעודד",
    toneGentle: "עדין",
    toneDirect: "ישיר",
    saveStudent: "שמירת תלמיד",
    studentScreen: "מסך תלמיד",
    activeStudent: "תלמיד פעיל",
    changeStudent: "החלפת תלמיד",
    drawingImage: "תמונת הציור",
    exercise: "תרגיל",
    intent: "כוונה",
    lightSource: "מקור אור",
    categories: "מוקדי משוב",
    categoryPerspective: "פרספקטיבה",
    categoryLight: "אור וצל",
    categoryLine: "איכות קו",
    categoryProportion: "פרופורציה",
    categoryForm: "צורה",
    uploadFeedback: "העלאה וקבלת משוב",
    ready: "מוכן",
    feedback: "משוב",
    noFeedback: "אין משוב עדיין.",
    skillProgress: "התקדמות מיומנויות",
    noSkills: "אין תצפיות מיומנות עדיין.",
    recentDrawings: "ציורים אחרונים",
    noDrawings: "לא נטענו ציורים.",
    toggle: "English",
    savingStudent: "שומר תלמיד...",
    studentSaved: "התלמיד נשמר.",
    chooseImage: "בחרו תמונה קודם.",
    uploadingDrawing: "מעלה ציור...",
    requestingFeedback: "מבקש משוב...",
    feedbackReady: "המשוב מוכן.",
    latest: "אחרון",
    average: "ממוצע",
    observations: "תצפיות",
    drawing: "ציור",
    pencil: "עיפרון",
    clarificationNeeded: "נדרשת הבהרה",
    noTeaching: "לא חזר משוב הוראה.",
    feedbackBlocked: "המשוב נחסם לבדיקה",
    warnings: "אזהרות",
    strength: "חוזקה",
    mainImprovement: "שיפור מרכזי",
    minutes: "דקות",
    rotateLeft: "סיבוב שמאלה",
    rotateRight: "סיבוב ימינה",
    showOverlay: "הצג חצי אור",
    hideOverlay: "הסתר חצי אור",
    contrast: "ניגודיות",
    visualGuide: "הסבר חזותי",
    visualGuideText: "החץ הבהיר מציין את כיוון האור, והקו המקווקו מציין את כיוון הצל הצפוי. זהו מדריך נפרד ואינו מצויר על גבי העבודה שלך.",
  },
  en: {
    subtitle: "Upload a pencil drawing, describe the exercise, and get one focused next step.",
    studentId: "Student ID",
    level: "Level",
    levelBeginner: "Beginner",
    levelIntermediate: "Intermediate",
    levelAdvanced: "Advanced",
    levelUnknown: "Unknown",
    tone: "Tone",
    toneEncouraging: "Encouraging",
    toneGentle: "Gentle",
    toneDirect: "Direct",
    saveStudent: "Save student",
    studentScreen: "Student screen",
    activeStudent: "Active student",
    changeStudent: "Change student",
    drawingImage: "Drawing image",
    exercise: "Exercise",
    intent: "Intent",
    lightSource: "Light source",
    categories: "Feedback focus",
    categoryPerspective: "Perspective",
    categoryLight: "Light and shadow",
    categoryLine: "Line quality",
    categoryProportion: "Proportion",
    categoryForm: "Form",
    uploadFeedback: "Upload and get feedback",
    ready: "Ready",
    feedback: "Feedback",
    noFeedback: "No feedback yet.",
    skillProgress: "Skill Progress",
    noSkills: "No skill observations yet.",
    recentDrawings: "Recent Drawings",
    noDrawings: "No drawings loaded.",
    toggle: "עברית",
    savingStudent: "Saving student...",
    studentSaved: "Student saved.",
    chooseImage: "Choose an image first.",
    uploadingDrawing: "Uploading drawing...",
    requestingFeedback: "Requesting feedback...",
    feedbackReady: "Feedback ready.",
    latest: "latest",
    average: "average",
    observations: "observations",
    drawing: "Drawing",
    pencil: "pencil",
    clarificationNeeded: "Clarification needed",
    noTeaching: "No teaching feedback returned.",
    feedbackBlocked: "Feedback held for review",
    warnings: "Warnings",
    strength: "Strength",
    mainImprovement: "Main improvement",
    minutes: "minutes",
    rotateLeft: "Rotate left",
    rotateRight: "Rotate right",
    showOverlay: "Show light arrows",
    hideOverlay: "Hide light arrows",
    contrast: "Contrast",
    visualGuide: "Visual guide",
    visualGuideText: "The light arrow shows the light direction, and the dashed line shows the expected cast-shadow direction. This guide is separate from your drawing.",
  },
};

let currentLanguage = localStorage.getItem("drawmentor-language") || "he";

function t(key) {
  return translations[currentLanguage][key] || translations.en[key] || key;
}

function applyLanguage(language) {
  currentLanguage = language === "en" ? "en" : "he";
  localStorage.setItem("drawmentor-language", currentLanguage);
  document.documentElement.lang = currentLanguage;
  document.documentElement.dir = currentLanguage === "he" ? "rtl" : "ltr";
  document.querySelectorAll("[data-i18n]").forEach((item) => {
    item.textContent = t(item.dataset.i18n);
  });
  languageToggle.textContent = t("toggle");
  toggleOverlayButton.textContent = overlayVisible ? t("hideOverlay") : t("showOverlay");
}

function studentId() {
  return document.querySelector("#student-id").value.trim();
}

function syncActiveStudent() {
  const id = localStorage.getItem("drawmentor-student-id") || "student-1";
  const label = localStorage.getItem("drawmentor-student-label") || id;
  document.querySelector("#student-id").value = id;
  activeStudentLabel.textContent = label;
}

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", isError);
}

function buildStudentIntent() {
  return document.querySelector("#student-intent").value.trim();
}

function lightSourcePosition() {
  return document.querySelector("#light-source").value.trim();
}

async function loadImageFromFile(file) {
  const image = new Image();
  image.src = URL.createObjectURL(file);
  await image.decode();
  URL.revokeObjectURL(image.src);
  return image;
}

function renderPreparedPreview() {
  if (!selectedImage) return;
  const turnsSideways = Math.abs(rotationDegrees % 180) === 90;
  previewCanvas.width = turnsSideways ? selectedImage.naturalHeight : selectedImage.naturalWidth;
  previewCanvas.height = turnsSideways ? selectedImage.naturalWidth : selectedImage.naturalHeight;
  previewContext.save();
  previewContext.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
  previewContext.filter = `contrast(${contrastInput.value}%)`;
  previewContext.translate(previewCanvas.width / 2, previewCanvas.height / 2);
  previewContext.rotate((rotationDegrees * Math.PI) / 180);
  previewContext.drawImage(
    selectedImage,
    -selectedImage.naturalWidth / 2,
    -selectedImage.naturalHeight / 2,
  );
  previewContext.restore();
  preview.style.display = "none";
  previewCanvas.style.display = "block";
  annotationOverlay.style.display = overlayVisible ? "block" : "none";
}

function preparedImageFile(originalFile) {
  return new Promise((resolve) => {
    previewCanvas.toBlob((blob) => {
      const filename = originalFile.name.replace(/\.[^.]+$/, ".png");
      resolve(new File([blob], filename, { type: "image/png" }));
    }, "image/png");
  });
}

function preprocessingMetadata(categories) {
  return {
    rotation_degrees: rotationDegrees,
    contrast_percent: Number(contrastInput.value),
    response_language: currentLanguage === "he" ? "hebrew" : "english",
    light_source_position: lightSourcePosition(),
    feedback_focus: categories,
    overlay_visible: overlayVisible,
    processed_before_analysis: true,
  };
}

async function postJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

studentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    setStatus(t("savingStudent"));
    await postJson("/students", {
      student_id: studentId(),
      experience_level: document.querySelector("#experience-level").value,
      preferred_feedback_length: "brief",
      preferred_tone: document.querySelector("#tone").value,
    });
    setStatus(t("studentSaved"));
    await refreshStudentData();
  } catch (error) {
    setStatus(error.message, true);
  }
});

drawingForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = selectedFile || fileInput.files[0];
  if (!file) {
    setStatus(t("chooseImage"), true);
    return;
  }

  try {
    setStatus(t("uploadingDrawing"));
    if (!selectedImage) {
      selectedImage = await loadImageFromFile(file);
    }
    renderPreparedPreview();

    const formData = new FormData();
    formData.append("student_id", studentId());
    formData.append("task_description", document.querySelector("#task-description").value.trim());
    formData.append("student_intent", buildStudentIntent());
    formData.append("medium", "pencil");
    const categories = Array.from(document.querySelectorAll("input[name='category']:checked")).map((item) => item.value);
    formData.append("preprocessing_metadata", JSON.stringify(preprocessingMetadata(categories)));
    formData.append("file", await preparedImageFile(file));

    const upload = await fetch("/drawings", { method: "POST", body: formData });
    if (!upload.ok) {
      throw new Error(await upload.text());
    }
    const drawing = await upload.json();

    setStatus(t("requestingFeedback"));
    const feedback = await postJson("/feedback", {
      request_id: `req-${Date.now()}`,
      student_id: studentId(),
      drawing_id: drawing.drawing_id,
      task_description: document.querySelector("#task-description").value.trim(),
      student_intent: buildStudentIntent(),
      light_source_position: lightSourcePosition(),
      response_language: currentLanguage === "he" ? "hebrew" : "english",
      requested_categories: categories,
    });

    renderFeedback(feedback);
    await refreshStudentData();
    setStatus(t("feedbackReady"));
  } catch (error) {
    setStatus(error.message, true);
  }
});

languageToggle.addEventListener("click", () => {
  applyLanguage(currentLanguage === "he" ? "en" : "he");
});

fileInput.addEventListener("change", async () => {
  selectedFile = fileInput.files[0] || null;
  if (!selectedFile) return;
  rotationDegrees = 0;
  selectedImage = await loadImageFromFile(selectedFile);
  renderPreparedPreview();
});

rotateLeftButton.addEventListener("click", () => {
  rotationDegrees = (rotationDegrees + 270) % 360;
  renderPreparedPreview();
});

rotateRightButton.addEventListener("click", () => {
  rotationDegrees = (rotationDegrees + 90) % 360;
  renderPreparedPreview();
});

toggleOverlayButton.addEventListener("click", () => {
  overlayVisible = !overlayVisible;
  annotationOverlay.style.display = overlayVisible && selectedImage ? "block" : "none";
  toggleOverlayButton.textContent = overlayVisible ? t("hideOverlay") : t("showOverlay");
});

contrastInput.addEventListener("input", renderPreparedPreview);

async function refreshStudentData() {
  const id = studentId();
  if (!id) return;
  await Promise.all([loadSkills(id), loadHistory(id)]);
}

async function loadSkills(id) {
  const response = await fetch(`/students/${encodeURIComponent(id)}/skills`);
  if (!response.ok) return;
  const skills = await response.json();
  if (!skills.length) {
    skillsEl.className = "empty";
    skillsEl.textContent = t("noSkills");
    return;
  }
  skillsEl.className = "";
  skillsEl.innerHTML = skills.map((skill) => `
    <div class="list-item">
      <strong>${escapeHtml(skill.skill_id)}</strong>
      <div>${t("latest")} ${skill.latest_score.toFixed(2)} · ${t("average")} ${skill.average_score.toFixed(2)} · ${skill.observation_count} ${t("observations")}</div>
    </div>
  `).join("");
}

async function loadHistory(id) {
  const response = await fetch(`/students/${encodeURIComponent(id)}/drawings`);
  if (!response.ok) return;
  const drawings = await response.json();
  if (!drawings.length) {
    historyEl.className = "empty";
    historyEl.textContent = t("noDrawings");
    return;
  }
  historyEl.className = "";
  historyEl.innerHTML = drawings.map((drawing) => `
    <div class="list-item">
      <strong>${escapeHtml(drawing.task_description || t("drawing"))}</strong>
      <div>${escapeHtml(drawing.medium || t("pencil"))} · ${escapeHtml(drawing.mime_type)}</div>
    </div>
  `).join("");
}

function renderFeedback(feedback) {
  if (feedback.status === "clarification_required") {
    feedbackEl.className = "";
    feedbackEl.innerHTML = `
      <div class="feedback-card">
        <strong>${t("clarificationNeeded")}</strong>
        <div>${escapeHtml(feedback.clarification_question || "")}</div>
      </div>
    `;
    return;
  }
  const teaching = feedback.teaching;
  if (!teaching) {
    feedbackEl.className = "empty";
    feedbackEl.innerHTML = feedback.warnings?.length ? warningCard(feedback) : escapeHtml(t("noTeaching"));
    return;
  }
  feedbackEl.className = "";
  feedbackEl.innerHTML = `
    ${teaching.strength ? pointCard(t("strength"), teaching.strength) : ""}
    ${pointCard(t("mainImprovement"), teaching.primary_improvement)}
    <div class="feedback-card">
      <strong>${escapeHtml(teaching.exercise.title)}</strong>
      <div>${teaching.exercise.duration_minutes} ${t("minutes")}</div>
      <ol class="steps">
        ${teaching.exercise.steps.map((step) => exerciseStepItem(step)).join("")}
      </ol>
    </div>
  `;
}

function exerciseStepItem(step) {
  const guide = guideForStep(step);
  return `
    <li class="explainable-step">
      <details>
        <summary>${escapeHtml(step)}</summary>
        <div class="step-explanation">
          ${guideDiagram(guide.kind)}
          <p>${escapeHtml(guide.text)}</p>
        </div>
      </details>
    </li>
  `;
}

function guideForStep(step) {
  const normalized = step.toLowerCase();
  if (hasAny(normalized, ["צל שמוטל", "צל מוטל", "cast shadow"])) {
    return {
      kind: "cast-shadow",
      text: currentLanguage === "he"
        ? "צל מוטל הוא הצורה הכהה שנופלת על הרצפה או השולחן, לא על הקובייה עצמה. אם האור מגיע ממעלה שמאל וקדימה, הצל נמשך לצד ההפוך: בדרך כלל ימינה ואחורה/למטה על המשטח."
        : "A cast shadow is the dark shape on the table or ground, not on the cube itself. If the light comes from upper-left/front, the shadow travels in the opposite direction, usually to the right and back/down across the surface.",
    };
  }
  if (hasAny(normalized, ["הצל", "shad", "בהיר", "כהה", "dark", "light"])) {
    return {
      kind: "shading",
      text: currentLanguage === "he"
        ? "חשוב על הקובייה כשלושה משטחים שונים. המשטח שפונה אל מקור האור נשאר הכי בהיר, המשטח הצדדי מקבל אפור בינוני, והמשטח שמתרחק מהאור מקבל אפור כהה יותר. המעבר לא חייב להיות מרוח; מספיק הבדל ברור בין הפאות."
        : "Think of the cube as three separate planes. The plane facing the light stays brightest, the side plane gets a middle gray, and the plane turned away from the light becomes darker. It does not need heavy blending; a clear value difference is enough.",
    };
  }
  if (hasAny(normalized, ["פרספקט", "נקודת", "יעד", "vanishing", "perspective"])) {
    return {
      kind: "perspective",
      text: currentLanguage === "he"
        ? "בפרספקטיבה, קווים שמתרחקים מאיתנו לא נשארים מקבילים לגמרי בציור; הם כאילו מצביעים לאותה נקודה רחוקה. אפשר להאריך בעדינות את קווי העומק בדמיון ולבדוק שהם נפגשים באותו אזור."
        : "In perspective, edges that move away from us do not stay perfectly parallel on the page; they appear to aim toward the same distant point. Lightly imagine extending the depth lines and check that they meet in the same area.",
    };
  }
  if (hasAny(normalized, ["מקור האור", "light source", "אור"])) {
    return {
      kind: "light-source",
      text: currentLanguage === "he"
        ? "סימון מקור האור הוא רק תזכורת קטנה לעצמך: חץ או שמש קטנה בכיוון שממנו האור מגיע. אחרי שמסמנים אותו, כל ההצללות והצל המוטל צריכים להתנהג לפי אותו כיוון."
        : "Marking the light source is a small reminder to yourself: an arrow or tiny sun from the direction the light comes from. Once it is marked, every shaded face and cast shadow should follow that same direction.",
    };
  }
  return {
    kind: "cube",
    text: currentLanguage === "he"
      ? "לפני הפרטים, בנה קובייה פשוטה עם פאה קדמית, פאה עליונה ופאה צדדית. כששלוש הפאות ברורות, קל יותר להחליט איפה האור, איפה הכהה ואיפה הצל."
      : "Before adding details, build a simple cube with a front face, top face, and side face. Once the three planes are clear, it is easier to decide where the light, dark, and shadow belong.",
  };
}

function hasAny(value, needles) {
  return needles.some((needle) => value.includes(needle));
}

function guideDiagram(kind) {
  return `
    <div class="step-diagram step-diagram-${kind}" aria-hidden="true">
      <span class="step-cube-front"></span>
      <span class="step-cube-top"></span>
      <span class="step-cube-side"></span>
      <span class="step-light"></span>
      <span class="step-shadow"></span>
      <span class="step-vanish"></span>
      <span class="step-line step-line-one"></span>
      <span class="step-line step-line-two"></span>
    </div>
  `;
}

function warningCard(feedback) {
  return `
    <div class="feedback-card">
      <strong>${t("feedbackBlocked")}</strong>
      <div>${escapeHtml(feedback.status)}</div>
      <p>${t("warnings")}</p>
      <ol class="steps">
        ${feedback.warnings.map((warning) => `<li>${escapeHtml(warning)}</li>`).join("")}
      </ol>
    </div>
  `;
}

function pointCard(label, point) {
  return `
    <div class="feedback-card">
      <strong>${label}: ${escapeHtml(point.title)}</strong>
      <div>${escapeHtml(point.explanation)}</div>
      <p>${escapeHtml(point.practical_action)}</p>
    </div>
  `;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

applyLanguage(currentLanguage);
syncActiveStudent();
refreshStudentData();

const studentForm = document.querySelector("#student-form");
const drawingForm = document.querySelector("#drawing-form");
const statusEl = document.querySelector("#status");
const preview = document.querySelector("#preview");
const feedbackEl = document.querySelector("#feedback");
const skillsEl = document.querySelector("#skills");
const historyEl = document.querySelector("#history");
const comparisonGalleryEl = document.querySelector("#comparison-gallery");
const languageToggle = document.querySelector("#language-toggle");
const fileInput = document.querySelector("#drawing-file");
const rotateLeftButton = document.querySelector("#rotate-left");
const rotateRightButton = document.querySelector("#rotate-right");
const toggleOverlayButton = document.querySelector("#toggle-overlay");
const contrastInput = document.querySelector("#contrast");
const previewCanvas = document.querySelector("#preview-canvas");
const previewContext = previewCanvas.getContext("2d");
const annotationOverlay = document.querySelector("#annotation-overlay");
const findingRegionsLayer = document.querySelector("#finding-regions-layer");
const activeStudentLabel = document.querySelector("#active-student-label");
const activeLessonBadge = document.querySelector("#active-lesson-badge");

const weekSelector = document.querySelector("#week-selector");
const lessonSelector = document.querySelector("#lesson-selector");
const currentLessonTitle = document.querySelector("#current-lesson-title");
const currentSkillBadge = document.querySelector("#current-skill-badge");
const stageHeading = document.querySelector("#stage-heading");
const stageBody = document.querySelector("#stage-body");
const stageExtraDetails = document.querySelector("#stage-extra-details");
const desiredOutcomeText = document.querySelector("#desired-outcome-text");

const demoSvgContainer = document.querySelector("#demo-svg-container");
const demoStepTitle = document.querySelector("#demo-step-title");
const demoStepCaption = document.querySelector("#demo-step-caption");
const demoStepControls = document.querySelector("#demo-step-controls");
const demoStepIndicator = document.querySelector("#demo-step-indicator");
const prevDemoStepBtn = document.querySelector("#prev-demo-step");
const nextDemoStepBtn = document.querySelector("#next-demo-step");
const zoomDemoBtn = document.querySelector("#zoom-demo-btn");
const zoomModal = document.querySelector("#zoom-modal");
const zoomModalTitle = document.querySelector("#zoom-modal-title");
const zoomModalBody = document.querySelector("#zoom-modal-body");
const closeZoomModalBtn = document.querySelector("#close-zoom-modal");

const revisionBanner = document.querySelector("#revision-banner");
const cancelRevisionBtn = document.querySelector("#cancel-revision-btn");
const uploadRevisionBtn = document.querySelector("#upload-revision-btn");
const decisionControls = document.querySelector("#decision-controls");
const teacherRecommendationBanner = document.querySelector("#teacher-recommendation-banner");
const btnDecisionAdvance = document.querySelector("#btn-decision-advance");
const btnDecisionPractice = document.querySelector("#btn-decision-practice");
const btnDecisionAlt = document.querySelector("#btn-decision-alt");
const btnDecisionOverride = document.querySelector("#btn-decision-override");
const progressSummaryLine = document.querySelector("#progress-summary-line");
const systemRecommendationText = document.querySelector("#system-recommendation-text");

let selectedImage = null;
let selectedFile = null;
let rotationDegrees = 0;
let overlayVisible = false;

let curriculumData = null;
let activeLesson = null;
let activeStage = "warmup";
let activeDemoView = "steps";
let activeDemoStepIndex = 0;
let activeLearningMode = "guided";
let lastUploadedDrawingId = null;
let pendingParentDrawingId = null;
let lastUploadedStorageUrl = null;
let pendingDiagnosisMode = "ongoing";
let practiceSessionStartedAt = Date.now();

const translations = {
  he: {
    subtitle: "מורה אישי אינטראקטיבי לציור: תוכנית 12 שבועות מרמת אפס ועד ציור עצמאי.",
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
    learningModeTitle: "מצב עבודה:",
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
    feedback: "משוב המורה האישי",
    noFeedback: "אין משוב עדיין.",
    skillProgress: "התקדמות מיומנויות (Rubric 0–3)",
    noSkills: "אין תצפיות מיומנות עדיין.",
    recentDrawings: "ציורים קודמים והשוואת התקדמות",
    noDrawings: "לא נטענו ציורים.",
    toggle: "English",
    savingStudent: "שומר תלמיד...",
    studentSaved: "התלמיד נשמר.",
    chooseImage: "בחרו תמונה קודם.",
    uploadingDrawing: "מעלה ציור...",
    requestingFeedback: "מבקש משוב מהמורה האישי...",
    feedbackReady: "המשוב מוכן.",
    latest: "אחרון",
    average: "ממוצע",
    observations: "תצפיות",
    drawing: "ציור",
    pencil: "עיפרון",
    clarificationNeeded: "נדרש צילום ברור יותר או הבהרה",
    noTeaching: "לא חזר משוב הוראה.",
    feedbackBlocked: "המשוב נחסם לבדיקה",
    warnings: "אזהרות",
    strength: "חוזקה שזוהתה בציור",
    mainImprovement: "תיקון מרכזי אחד לביצוע כעת",
    whyItMatters: "מדוע התיקון חשוב",
    observationQuestion: "שאלת התבוננות עבורך",
    upToThreePoints: "נקודות לשיפור שזוהו בבדיקה",
    minutes: "דקות",
    rotateLeft: "סיבוב שמאלה",
    rotateRight: "סיבוב ימינה",
    showOverlay: "הצג סימוני תיקון וחצי אור",
    hideOverlay: "הסתר סימוני תיקון וחצי אור",
    contrast: "ניגודיות",
    visualGuide: "הסבר חזותי וסימוני עזר",
    visualGuideText: "הסימונים מוצגים על גבי שכבת-על שקופה להמחשת ציר הסימטריה, כיוון האור והאזור הדורש שיפור — ציור המקור שלך נשמר שלם ללא כל שינוי.",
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
    learningModeTitle: "Learning mode:",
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
    whyItMatters: "Why this correction matters",
    observationQuestion: "Observation question",
    upToThreePoints: "Identified improvement points",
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
  return document.querySelector("#student-id").value.trim() || "student-1";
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

async function ensureStudentExists(id) {
  const check = await fetch(`/students/${encodeURIComponent(id)}`);
  if (check.ok) {
    return check.json();
  }
  return postJson("/students", {
    student_id: id,
    display_name: localStorage.getItem("drawmentor-student-label") || id,
    experience_level: "beginner",
    preferred_feedback_length: "brief",
    preferred_tone: "encouraging",
    current_week: 1,
    current_lesson_id: "w1_d1",
    learning_mode: "guided",
  });
}

async function loadCurriculumAndInit() {
  try {
    await ensureStudentExists(studentId());
    const res = await fetch("/curriculum");
    if (res.ok) {
      curriculumData = await res.json();
      populateWeekSelector();
    }
    await refreshStudentData();
  } catch (err) {
    setStatus(err.message, true);
  }
}

function populateWeekSelector() {
  if (!curriculumData || !weekSelector) return;
  weekSelector.innerHTML = curriculumData.weeks
    .map(
      (w) =>
        `<option value="${w.week_number}">שבוע ${w.week_number}: ${escapeHtml(w.topic)} (${escapeHtml(w.core_skill)})</option>`,
    )
    .join("");
}

function populateLessonSelector(weekNum, selectedLessonId) {
  if (!curriculumData || !lessonSelector) return;
  const lessons = curriculumData.lessons.filter((l) => l.week_number === Number(weekNum));
  lessonSelector.innerHTML = lessons
    .map((l) => `<option value="${l.lesson_id}">יום ${l.day_number}: ${escapeHtml(l.title)}</option>`)
    .join("");
  if (selectedLessonId && lessons.some((l) => l.lesson_id === selectedLessonId)) {
    lessonSelector.value = selectedLessonId;
  }
}

function selectLesson(lessonId) {
  if (!curriculumData) return;
  const found = curriculumData.lessons.find((l) => l.lesson_id === lessonId) || curriculumData.lessons[0];
  if (!found) return;
  activeLesson = found;
  if (weekSelector) weekSelector.value = String(found.week_number);
  populateLessonSelector(found.week_number, found.lesson_id);

  if (currentLessonTitle) currentLessonTitle.textContent = found.title;
  if (currentSkillBadge) currentSkillBadge.textContent = `מיומנות: ${found.skill_id}`;
  if (activeLessonBadge) activeLessonBadge.textContent = `שבוע ${found.week_number} · יום ${found.day_number}`;
  if (desiredOutcomeText) desiredOutcomeText.textContent = found.desired_outcome || "";

  if (found.stages && found.stages.practice) {
    document.querySelector("#task-description").value = found.stages.practice.what_to_draw || found.title;
    document.querySelector("#student-intent").value = found.learning_goal || "רציתי לבצע את התרגיל באופן מדויק.";
  }
  if (Array.isArray(found.categories)) {
    document.querySelectorAll("input[name='category']").forEach((cb) => {
      cb.checked = found.categories.includes(cb.value);
    });
  }

  activeStage = "warmup";
  activeDemoView = "steps";
  activeDemoStepIndex = 0;
  renderLessonStage();
  renderDemoZone();
}

function renderLessonStage() {
  if (!activeLesson || !activeLesson.stages) return;
  document.querySelectorAll(".stage-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.stage === activeStage);
  });
  const stageObj = activeLesson.stages[activeStage] || activeLesson.stages.warmup;
  if (!stageObj) return;
  stageHeading.textContent = stageObj.title || "";

  if (activeStage === "warmup") {
    stageBody.textContent = stageObj.instructions || "";
    const checks = (stageObj.checklist || []).map((c) => `<li>✓ ${escapeHtml(c)}</li>`).join("");
    stageExtraDetails.innerHTML = checks ? `<ul class="stage-checklist">${checks}</ul>` : "";
  } else if (activeStage === "demo") {
    stageBody.textContent = stageObj.explanation || "";
    stageExtraDetails.innerHTML = stageObj.key_principle
      ? `<div class="principle-highlight"><strong>עיקרון מפתח:</strong> ${escapeHtml(stageObj.key_principle)}</div>`
      : "";
  } else if (activeStage === "practice") {
    stageBody.textContent = stageObj.what_to_draw || "";
    stageExtraDetails.innerHTML = `
      <div class="practice-breakdown">
        <div><strong>איך להתחיל:</strong> ${escapeHtml(stageObj.how_to_start || "")}</div>
        <div><strong>מה לבדוק בעין:</strong> ${escapeHtml(stageObj.what_to_check || "")}</div>
        <div><strong>תרגיל בסיסי:</strong> ${escapeHtml(stageObj.basic_exercise || "")}</div>
        <div><strong>תרגיל אתגר:</strong> ${escapeHtml(stageObj.challenge_exercise || "")}</div>
      </div>
    `;
  } else if (activeStage === "feedback") {
    stageBody.textContent = stageObj.instructions || "";
    stageExtraDetails.innerHTML = stageObj.observation_prompt
      ? `<div class="principle-highlight"><strong>שאלה להתבוננות עצמית:</strong> ${escapeHtml(stageObj.observation_prompt)}</div>`
      : "";
  } else if (activeStage === "decision") {
    stageBody.textContent = stageObj.instructions || "";
    stageExtraDetails.innerHTML = activeLesson.alternative_explanation
      ? `<div class="principle-highlight"><strong>טיפ להסבר חלופי:</strong> ${escapeHtml(activeLesson.alternative_explanation)}</div>`
      : "";
  }
}

function renderDemoZone() {
  if (!activeLesson || !activeLesson.visual_materials) return;
  const vm = activeLesson.visual_materials;
  document.querySelectorAll(".demo-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.demoView === activeDemoView);
  });

  if (activeDemoView === "steps") {
    const steps = vm.step_by_step || [];
    if (!steps.length) return;
    if (activeDemoStepIndex >= steps.length) activeDemoStepIndex = 0;
    const stepItem = steps[activeDemoStepIndex];
    demoSvgContainer.innerHTML = stepItem.svg || "";
    demoStepTitle.textContent = stepItem.title || "";
    demoStepCaption.textContent = stepItem.caption || "";
    demoStepControls.classList.remove("hidden");
    demoStepIndicator.textContent = `שלב ${activeDemoStepIndex + 1} מתוך ${steps.length}`;
  } else {
    demoStepControls.classList.add("hidden");
    const mapKey =
      activeDemoView === "final"
        ? "final_product"
        : activeDemoView === "mistake"
          ? "common_mistake"
          : "correction_demo";
    const block = vm[mapKey] || vm.final_product;
    if (block) {
      demoSvgContainer.innerHTML = block.svg || "";
      demoStepTitle.textContent = block.title || "";
      demoStepCaption.textContent = block.caption || "";
    }
  }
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

function renderVisualAnnotationsOnOverlay(assessment) {
  if (!findingRegionsLayer) return;
  findingRegionsLayer.innerHTML = "";
  if (!assessment) return;
  const findings = [...(assessment.improvement_findings || []), ...(assessment.strengths || [])];
  findings.forEach((f) => {
    if (!f.region) return;
    const x = Math.round(f.region.x * 100);
    const y = Math.round(f.region.y * 100);
    const w = Math.round(f.region.width * 100);
    const h = Math.round(f.region.height * 100);
    const isStrength = f.severity === "info";
    const color = isStrength ? "#256f68" : "#c2501f";
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", String(x));
    rect.setAttribute("y", String(y));
    rect.setAttribute("width", String(w));
    rect.setAttribute("height", String(h));
    rect.setAttribute("fill", "none");
    rect.setAttribute("stroke", color);
    rect.setAttribute("stroke-width", "1.1");
    rect.setAttribute("stroke-dasharray", isStrength ? "none" : "2.5 1.5");
    rect.setAttribute("rx", "2");
    findingRegionsLayer.appendChild(rect);
  });
  if (selectedImage && findings.some((f) => f.region)) {
    overlayVisible = true;
    annotationOverlay.style.display = "block";
    toggleOverlayButton.textContent = t("hideOverlay");
  }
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
    lesson_id: activeLesson ? activeLesson.lesson_id : "w1_d1",
    parent_drawing_id: pendingParentDrawingId,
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
    await ensureStudentExists(studentId());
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
    if (activeLesson) {
      formData.append("lesson_id", activeLesson.lesson_id);
      formData.append("lesson_stage", activeStage);
    }
    if (pendingParentDrawingId) {
      formData.append("parent_drawing_id", pendingParentDrawingId);
    }
    const categories = Array.from(document.querySelectorAll("input[name='category']:checked")).map((item) => item.value);
    formData.append("preprocessing_metadata", JSON.stringify(preprocessingMetadata(categories)));
    formData.append("file", await preparedImageFile(file));

    const upload = await fetch("/drawings", { method: "POST", body: formData });
    if (!upload.ok) {
      throw new Error(await upload.text());
    }
    const drawing = await upload.json();
    lastUploadedDrawingId = drawing.drawing_id;
    lastUploadedStorageUrl = drawing.storage_url;
    pendingParentDrawingId = null;
    if (revisionBanner) revisionBanner.classList.add("hidden");

    const elapsedPracticeSec = Math.max(10, Math.round((Date.now() - practiceSessionStartedAt) / 1000));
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
      lesson_id: activeLesson ? activeLesson.lesson_id : "w1_d1",
      diagnosis_mode: pendingDiagnosisMode,
      practice_duration_seconds: elapsedPracticeSec,
    });
    pendingDiagnosisMode = "ongoing";
    practiceSessionStartedAt = Date.now();

    activeStage = "feedback";
    renderLessonStage();
    renderFeedback(feedback);
    renderVisualAnnotationsOnOverlay(feedback.assessment);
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

document.querySelectorAll(".stage-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    activeStage = tab.dataset.stage;
    renderLessonStage();
  });
});

document.querySelectorAll(".demo-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    activeDemoView = tab.dataset.demoView;
    renderDemoZone();
  });
});

if (prevDemoStepBtn) {
  prevDemoStepBtn.addEventListener("click", () => {
    if (!activeLesson?.visual_materials?.step_by_step) return;
    const len = activeLesson.visual_materials.step_by_step.length;
    activeDemoStepIndex = (activeDemoStepIndex - 1 + len) % len;
    renderDemoZone();
  });
}

if (nextDemoStepBtn) {
  nextDemoStepBtn.addEventListener("click", () => {
    if (!activeLesson?.visual_materials?.step_by_step) return;
    const len = activeLesson.visual_materials.step_by_step.length;
    activeDemoStepIndex = (activeDemoStepIndex + 1) % len;
    renderDemoZone();
  });
}

if (zoomDemoBtn) {
  zoomDemoBtn.addEventListener("click", () => {
    if (!zoomModal) return;
    zoomModalTitle.textContent = demoStepTitle.textContent || "הדגמה מוגדלת";
    zoomModalBody.innerHTML = demoSvgContainer.innerHTML + `<p>${escapeHtml(demoStepCaption.textContent || "")}</p>`;
    zoomModal.classList.remove("hidden");
  });
}

if (closeZoomModalBtn) {
  closeZoomModalBtn.addEventListener("click", () => {
    if (zoomModal) zoomModal.classList.add("hidden");
  });
}

if (weekSelector) {
  weekSelector.addEventListener("change", () => {
    const w = Number(weekSelector.value);
    populateLessonSelector(w);
    if (lessonSelector.value) {
      selectLesson(lessonSelector.value);
    }
  });
}

if (lessonSelector) {
  lessonSelector.addEventListener("change", async () => {
    selectLesson(lessonSelector.value);
    try {
      await postJson(`/students/${encodeURIComponent(studentId())}/mode`, {
        learning_mode: activeLearningMode,
        selected_lesson_id: lessonSelector.value,
      });
    } catch (_) {
      // ignore offline
    }
  });
}

document.querySelectorAll(".mode-btn[data-mode]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    if (!btn.dataset.mode) return;
    activeLearningMode = btn.dataset.mode;
    document.querySelectorAll(".mode-btn[data-mode]").forEach((b) => b.classList.toggle("active", b === btn));
    try {
      await postJson(`/students/${encodeURIComponent(studentId())}/mode`, {
        learning_mode: activeLearningMode,
        selected_lesson_id: activeLesson ? activeLesson.lesson_id : "w1_d1",
      });
      await refreshStudentData();
    } catch (err) {
      setStatus(err.message, true);
    }
  });
});

if (uploadRevisionBtn) {
  uploadRevisionBtn.addEventListener("click", () => {
    pendingParentDrawingId = lastUploadedDrawingId;
    if (revisionBanner) revisionBanner.classList.remove("hidden");
    fileInput.focus();
    setStatus("בחר צילום של הציור המתוקן והעלה אותו להשוואה מול הניסיון הקודם.");
  });
}

if (cancelRevisionBtn) {
  cancelRevisionBtn.addEventListener("click", () => {
    pendingParentDrawingId = null;
    if (revisionBanner) revisionBanner.classList.add("hidden");
  });
}

async function submitLessonDecision(action) {
  if (!activeLesson) return;
  try {
    const result = await postJson(`/students/${encodeURIComponent(studentId())}/lesson-decision`, {
      lesson_id: activeLesson.lesson_id,
      action,
    });
    setStatus(result.message_he || "ההחלטה נשמרה.");
    if (result.current_lesson_id && result.current_lesson_id !== activeLesson.lesson_id) {
      selectLesson(result.current_lesson_id);
    } else if (action === "alternative_explanation") {
      activeStage = "decision";
      renderLessonStage();
    }
    await refreshStudentData();
  } catch (err) {
    setStatus(err.message, true);
  }
}

if (btnDecisionAdvance) btnDecisionAdvance.addEventListener("click", () => submitLessonDecision("advance"));
if (btnDecisionPractice) btnDecisionPractice.addEventListener("click", () => submitLessonDecision("practice_more"));
if (btnDecisionAlt) btnDecisionAlt.addEventListener("click", () => submitLessonDecision("alternative_explanation"));
if (btnDecisionOverride) btnDecisionOverride.addEventListener("click", () => submitLessonDecision("manual_override"));

async function refreshStudentData() {
  const id = studentId();
  if (!id) return;
  await Promise.all([loadSkills(id), loadHistory(id), loadStudentProgress(id)]);
}

async function loadStudentProgress(id) {
  const response = await fetch(`/students/${encodeURIComponent(id)}/progress`);
  if (!response.ok) return;
  const prog = await response.json();
  activeLearningMode = prog.learning_mode || "guided";
  document.querySelectorAll(".mode-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === activeLearningMode);
  });

  if (curriculumData && !activeLesson && prog.current_lesson_id) {
    selectLesson(prog.current_lesson_id);
  }
  if (progressSummaryLine) {
    progressSummaryLine.innerHTML = `<strong>שבוע ${prog.current_week} · שיעור נוכחי: ${escapeHtml(prog.current_lesson_id)}</strong> · שיעורים שהושלמו: ${prog.completed_lessons.length}`;
  }
  if (systemRecommendationText) {
    if (activeLearningMode === "personal_challenge" && prog.personal_challenge) {
      systemRecommendationText.textContent = `${prog.personal_challenge.title}: ${prog.personal_challenge.task_description}`;
      document.querySelector("#task-description").value = prog.personal_challenge.task_description;
    } else {
      systemRecommendationText.textContent = prog.system_recommendation || "";
    }
  }
  renderComparisonPairs(prog.comparison_pairs || []);
}

function renderComparisonPairs(pairs) {
  if (!comparisonGalleryEl) return;
  if (!pairs.length) {
    comparisonGalleryEl.innerHTML = "";
    return;
  }
  comparisonGalleryEl.innerHTML = pairs
    .slice(0, 2)
    .map(
      (pair) => `
      <div class="comparison-card">
        <strong>${escapeHtml(pair.label_he)}</strong>
        <div class="comparison-pair-grid">
          <figure>
            <img src="${escapeHtml(pair.earlier.storage_url)}" alt="ציור קודם" loading="lazy" />
            <figcaption>ניסיון ${pair.earlier.attempt_number || 1} (${escapeHtml(pair.earlier.lesson_id || "")})</figcaption>
          </figure>
          <figure>
            <img src="${escapeHtml(pair.later.storage_url)}" alt="ציור מתוקן/אחרון" loading="lazy" />
            <figcaption>ניסיון ${pair.later.attempt_number || 2} (${escapeHtml(pair.later.lesson_id || "")})</figcaption>
          </figure>
        </div>
      </div>
    `,
    )
    .join("");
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
  skillsEl.innerHTML = skills
    .map(
      (skill) => `
    <div class="list-item">
      <div class="topbar">
        <strong>${escapeHtml(skill.skill_id)}</strong>
        <span class="badge">Rubric ${skill.rubric_level ?? 0}/3</span>
      </div>
      <div>${escapeHtml(skill.rubric_label_he || "")}</div>
      <div>${t("latest")} ${skill.latest_score.toFixed(2)} · ${t("average")} ${skill.average_score.toFixed(2)} · ${skill.observation_count} ${t("observations")}</div>
    </div>
  `,
    )
    .join("");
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
  historyEl.innerHTML = drawings
    .map(
      (drawing) => `
    <div class="list-item history-drawing-item">
      <div class="topbar">
        <strong>${escapeHtml(drawing.task_description || t("drawing"))}</strong>
        <span class="badge">ניסיון ${drawing.attempt_number || 1}${drawing.is_baseline ? " · ציור השוואה" : ""}</span>
      </div>
      <div>${escapeHtml(drawing.lesson_id || "")} · ${escapeHtml(drawing.medium || t("pencil"))} · ${escapeHtml(drawing.mime_type)}</div>
    </div>
  `,
    )
    .join("");
}

function renderFeedback(feedback) {
  if (uploadRevisionBtn && lastUploadedDrawingId) {
    uploadRevisionBtn.classList.remove("hidden");
  }
  if (feedback.status === "provider_failed") {
    feedbackEl.className = "";
    feedbackEl.innerHTML = `
      <div class="feedback-card provider-error-card" role="alert">
        <strong>שגיאת ספק AI — האבחון לא הוחלף ב-Mock</strong>
        <div>${escapeHtml(feedback.provider_error || "הקריאה למודל האמיתי נכשלה. בדוק חיבור רשת / מפתח API ונסה שוב.")}</div>
        <small>מצב מודל: ${escapeHtml(feedback.model_provider || "openai")} (${escapeHtml(feedback.model_name || "")})</small>
      </div>
    `;
    if (decisionControls) decisionControls.classList.add("hidden");
    return;
  }
  if (feedback.status === "clarification_required") {
    feedbackEl.className = "";
    feedbackEl.innerHTML = `
      <div class="feedback-card warning-card">
        <strong>${t("clarificationNeeded")}</strong>
        <div>${escapeHtml(feedback.clarification_question || "")}</div>
        ${
          feedback.assessment?.uncertainties?.length
            ? `<p>${escapeHtml(feedback.assessment.uncertainties.join(" "))}</p>`
            : ""
        }
      </div>
    `;
    if (decisionControls) decisionControls.classList.add("hidden");
    return;
  }
  const teaching = feedback.teaching;
  if (!teaching) {
    feedbackEl.className = "empty";
    feedbackEl.innerHTML = feedback.warnings?.length ? warningCard(feedback) : escapeHtml(t("noTeaching"));
    return;
  }

  const providerBannerHtml = feedback.is_mock
    ? `<div class="feedback-card mock-warning-card"><strong>שים לב: מצב Mock פעיל</strong><div>תוצאות אלו הן סימולציה דטרמיניסטית לבדיקות ואינן אבחון ראייה אמיתי.</div></div>`
    : `<div class="feedback-card real-model-card"><strong>אבחון מודל אמיתי (${escapeHtml(feedback.model_name || "OpenAI")})</strong></div>`;

  const decisionHtml = feedback.decision
    ? `<div class="feedback-card decision-rationale-card"><strong>החלטת מנוע החוקים (${escapeHtml(feedback.decision.rule_id || "")}):</strong><div>${escapeHtml(
        feedback.decision.rationale_he || "",
      )}</div></div>`
    : "";

  const hintsHtml = teaching.hints_before_solution?.length
    ? `<details class="feedback-card"><summary><strong>רמזים מדורגים לפני הפתרון המלא</strong></summary><ul class="steps">${teaching.hints_before_solution
        .map((h) => `<li>${escapeHtml(h)}</li>`)
        .join("")}</ul></details>`
    : "";

  const socraticHtml = teaching.socratic_questions?.length
    ? `<div class="feedback-card highlight-question"><strong>שאלות סוקרטיות להתבוננות:</strong><ul class="steps">${teaching.socratic_questions
        .map((q) => `<li>${escapeHtml(q)}</li>`)
        .join("")}</ul></div>`
    : "";

  const checkHtml = teaching.understanding_check_question
    ? `<div class="feedback-card"><strong>בדיקת הבנה:</strong><div>${escapeHtml(teaching.understanding_check_question)}</div></div>`
    : "";

  const stages = feedback.svg_demonstration?.stages || [];
  const overlaySvg = feedback.svg_demonstration?.evidence_overlay?.overlay_svg || "";
  const studentCompareImg = lastUploadedStorageUrl
    ? `<div class="side-compare-drawing"><img src="${escapeHtml(lastUploadedStorageUrl)}" alt="ציור התלמיד" /><div class="side-compare-overlay">${overlaySvg}</div></div>`
    : "";
  const stageBtnsHtml = stages.length
    ? `<div class="row stage-demo-btns">${stages
        .map(
          (st, idx) =>
            `<button type="button" class="secondary-button fb-svg-stage-btn${idx === stages.length - 1 ? " active" : ""}" data-stage-idx="${idx}">${escapeHtml(st.title_he)}</button>`,
        )
        .join("")}</div>`
    : "";
  const svgDemoHtml = feedback.svg_demonstration?.svg
    ? `<div class="feedback-card svg-demo-card">
         <strong>${escapeHtml(feedback.svg_demonstration.title_he || "הדגמה גאומטרית והשוואה לדוגמה")}</strong>
         ${stageBtnsHtml}
         <div class="side-by-side-demo">
           ${studentCompareImg ? `<figure><figcaption>הציור שלך (+ סימוני ראיות מאומתות)</figcaption>${studentCompareImg}</figure>` : ""}
           <figure><figcaption id="fb-svg-stage-caption">הדגמה גאומטרית מדויקת</figcaption><div id="fb-svg-stage-viewport" class="svg-demo-wrap">${feedback.svg_demonstration.svg}</div></figure>
         </div>
       </div>`
    : "";

  const uncertaintiesHtml = feedback.assessment?.uncertainties?.length
    ? `<div class="feedback-card uncertainty-box"><strong>הבחנה בין ממצא מאומת לאי-ודאות בצילום:</strong><div>${escapeHtml(
        feedback.assessment.uncertainties.join(" | "),
      )}</div></div>`
    : "";

  const summaryListHtml = teaching.improvement_points_summary?.length
    ? `<div class="feedback-card"><strong>${t("upToThreePoints")} (עד 2 תיקונים ממוקדים):</strong><ol class="steps">${teaching.improvement_points_summary
        .slice(0, 2)
        .map((pt) => `<li>${escapeHtml(pt)}</li>`)
        .join("")}</ol></div>`
    : "";

  const whyHtml = teaching.why_it_matters
    ? `<div class="feedback-card"><strong>${t("whyItMatters")}:</strong><div>${escapeHtml(teaching.why_it_matters)}</div></div>`
    : "";

  const obsQuestionHtml = teaching.observation_question && !teaching.socratic_questions?.length
    ? `<div class="feedback-card highlight-question"><strong>${t("observationQuestion")}:</strong><div>${escapeHtml(
        teaching.observation_question,
      )}</div></div>`
    : "";

  const altHtml = teaching.alternative_explanation
    ? `<div class="feedback-card"><strong>הסבר חלופי מותאם אישית:</strong><div>${escapeHtml(
        teaching.alternative_explanation,
      )}</div></div>`
    : "";

  feedbackEl.className = "";
  feedbackEl.innerHTML = `
    ${providerBannerHtml}
    ${decisionHtml}
    ${teaching.strength ? pointCard(t("strength"), teaching.strength) : ""}
    ${summaryListHtml}
    ${pointCard(t("mainImprovement"), teaching.primary_improvement)}
    ${whyHtml}
    ${hintsHtml}
    ${socraticHtml}
    ${obsQuestionHtml}
    ${checkHtml}
    ${altHtml}
    ${svgDemoHtml}
    ${uncertaintiesHtml}
    <div class="feedback-card">
      <strong>${escapeHtml(teaching.exercise.title)}</strong>
      <div>${teaching.exercise.duration_minutes} ${t("minutes")}</div>
      <ol class="steps">
        ${teaching.exercise.steps.map((step) => exerciseStepItem(step)).join("")}
      </ol>
    </div>
  `;
  if (stages.length) {
    feedbackEl.querySelectorAll(".fb-svg-stage-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.stageIdx || 0);
        const st = stages[idx];
        if (!st) return;
        const vp = feedbackEl.querySelector("#fb-svg-stage-viewport");
        const cap = feedbackEl.querySelector("#fb-svg-stage-caption");
        if (vp) vp.innerHTML = st.svg;
        if (cap) cap.textContent = st.title_he;
        feedbackEl.querySelectorAll(".fb-svg-stage-btn").forEach((b) => b.classList.toggle("active", b === btn));
      });
    });
  }
  if (typeof window.refreshTutorPanels === "function") {
    window.refreshTutorPanels();
  }

  if (decisionControls) {
    decisionControls.classList.remove("hidden");
    const recMap = {
      advance: "המלצת המורה: הציור מראה שליטה טובה — מומלץ להמשיך לשיעור הבא!",
      practice_more: "המלצת המורה: בצע ניסיון מתוקן אחד לפי ההנחיה למעלה כדי לבסס את המיומנות.",
      alternative_explanation: "המלצת המורה: זיהינו קושי חוזר — מומלץ להיעזר בהסבר החלופי הפשוט יותר ולנסות שוב.",
    };
    teacherRecommendationBanner.textContent =
      recMap[teaching.recommended_next_action] || recMap.practice_more;
  }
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
      ? "לפני הפרטים, בנה צורה פשוטה עם ציר אמצע וקווי בנייה בהירים. כשהמבנה ברור, קל יותר להחליט איפה להדגיש את הקו."
      : "Before adding details, build a simple form with light construction lines.",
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
      <p><strong>הוראת ביצוע:</strong> ${escapeHtml(point.practical_action)}</p>
    </div>
  `;
}

window.startGuidedInitialDiagnostic = async function startGuidedInitialDiagnostic() {
  const sid = studentId();
  await ensureStudentExists(sid);
  const res = await fetch(`/students/${encodeURIComponent(sid)}/diagnostic-plan`);
  if (!res.ok) return;
  const diag = await res.json();
  document.querySelector("#task-description").value = diag.task_description_he;
  document.querySelector("#student-intent").value = diag.student_intent_he;
  document.querySelector("#light-source").value = diag.light_source_position_he;
  document.querySelectorAll("input[name='category']").forEach((cb) => {
    cb.checked = true;
  });
  pendingDiagnosisMode = "initial_diagnostic";
  practiceSessionStartedAt = Date.now();
  setStatus(`אבחון ראשוני מונחה פעיל (${diag.estimated_minutes} דק') — צלם והעלה ציור בסיס למיפוי כל המיומנויות.`);
  document.querySelector("#drawing-form")?.scrollIntoView({ behavior: "smooth" });
};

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
loadCurriculumAndInit();

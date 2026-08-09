const form = document.querySelector("#student-intake-form");
const statusEl = document.querySelector("#student-intake-status");
const previewEl = document.querySelector("#student-profile-preview");
const idInput = document.querySelector("#intake-student-id");
const displayNameInput = document.querySelector("#display-name");
const levelInput = document.querySelector("#intake-experience-level");
const toneInput = document.querySelector("#intake-tone");
const goalsInput = document.querySelector("#learning-goals");
const feedbackLengthInput = document.querySelector("#feedback-length");
const privacyConsentInput = document.querySelector("#privacy-consent");

const activeStudentId = localStorage.getItem("drawmentor-student-id") || "student-1";
idInput.value = activeStudentId;

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", isError);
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

async function fetchStudent(studentId) {
  const response = await fetch(`/students/${encodeURIComponent(studentId)}`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

function payload() {
  const goals = goalsInput.value
    .split(/\r?\n/)
    .map((goal) => goal.trim())
    .filter(Boolean);
  return {
    student_id: idInput.value.trim(),
    display_name: displayNameInput.value.trim() || null,
    experience_level: levelInput.value,
    preferred_feedback_length: feedbackLengthInput.value,
    preferred_tone: toneInput.value,
    learning_goals: goals,
    preferences: {
      workspace_language: localStorage.getItem("drawmentor-language") || "he",
    },
    privacy_consent: privacyConsentInput.checked,
  };
}

function fillForm(student) {
  if (!student) return;
  idInput.value = student.student_id;
  displayNameInput.value = student.display_name || "";
  levelInput.value = student.experience_level || "unknown";
  toneInput.value = student.preferred_tone || "encouraging";
  feedbackLengthInput.value = student.preferred_feedback_length || "brief";
  goalsInput.value = (student.learning_goals || []).join("\n");
  privacyConsentInput.checked = student.privacy_consent !== false;
  renderPreview(student);
}

function renderPreview(student) {
  if (!student) {
    previewEl.className = "empty";
    previewEl.textContent = "עדיין לא נטען פרופיל תלמיד.";
    return;
  }
  previewEl.className = "";
  previewEl.innerHTML = `
    <div class="list-item">
      <strong>${escapeHtml(student.display_name || student.student_id)}</strong>
      <div>${escapeHtml(student.experience_level)} · ${escapeHtml(student.preferred_tone)} · ${escapeHtml(student.preferred_feedback_length)}</div>
      <div>${(student.learning_goals || []).map(escapeHtml).join(", ") || "אין מטרות עדיין"}</div>
    </div>
  `;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const body = payload();
    setStatus("שומר פרופיל תלמיד...");
    const student = await postJson("/students", body);
    localStorage.setItem("drawmentor-student-id", student.student_id);
    localStorage.setItem("drawmentor-student-label", student.display_name || student.student_id);
    renderPreview(student);
    setStatus("פרופיל התלמיד נשמר.");
  } catch (error) {
    setStatus(error.message, true);
  }
});

idInput.addEventListener("change", async () => {
  const studentId = idInput.value.trim();
  if (!studentId) return;
  try {
    const student = await fetchStudent(studentId);
    fillForm(student);
    setStatus(student ? "פרופיל תלמיד נטען." : "פרופיל תלמיד חדש.");
  } catch (error) {
    setStatus(error.message, true);
  }
});

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

fetchStudent(activeStudentId)
  .then((student) => {
    fillForm(student);
    setStatus(student ? "פרופיל תלמיד נטען." : "מוכן");
  })
  .catch((error) => setStatus(error.message, true));

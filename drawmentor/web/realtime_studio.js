/* DrawMentor Personal Tutor Panels + 3-Level Real-Time Coaching Studio */
(function () {
  // Automatically attach Bearer token to same-origin fetch requests when signed in
  const _origFetch = window.fetch.bind(window);
  window.fetch = (input, init = {}) => {
    const token = localStorage.getItem("drawmentor-jwt");
    if (token && typeof input === "string" && input.startsWith("/")) {
      const headers = new Headers(init.headers || {});
      if (!headers.has("Authorization")) {
        headers.set("Authorization", `Bearer ${token}`);
      }
      init = { ...init, headers };
    }
    return _origFetch(input, init);
  };

  const modelBanner = document.querySelector("#model-mode-banner");
  const metricsSummaryBadge = document.querySelector("#metrics-summary-badge");
  const toggleAuthPanelBtn = document.querySelector("#toggle-auth-panel-btn");
  const authPanel = document.querySelector("#auth-panel");
  const authStatusLabel = document.querySelector("#auth-status-label");
  const authEmailInput = document.querySelector("#auth-email");
  const authPasswordInput = document.querySelector("#auth-password");
  const authLoginBtn = document.querySelector("#auth-login-btn");
  const authRegisterBtn = document.querySelector("#auth-register-btn");
  const authLogoutBtn = document.querySelector("#auth-logout-btn");
  const authFeedbackMsg = document.querySelector("#auth-feedback-msg");
  const rtServerSttBtn = document.querySelector("#rt-server-stt-btn");
  let mediaRecorder = null;
  let audioChunks = [];
  const planBox = document.querySelector("#personalized-plan-box");
  const skillGraphGrid = document.querySelector("#skill-graph-grid");
  const decisionsLogBox = document.querySelector("#decisions-log-box");
  const kbSearchInput = document.querySelector("#kb-search-input");
  const kbSearchBtn = document.querySelector("#kb-search-btn");
  const kbResultsBox = document.querySelector("#kb-results-box");
  const kbAddSection = document.querySelector("#kb-add-section");
  const kbAddSkill = document.querySelector("#kb-add-skill");
  const kbAddTitle = document.querySelector("#kb-add-title");
  const kbAddBody = document.querySelector("#kb-add-body");
  const kbAddSubmitBtn = document.querySelector("#kb-add-submit-btn");
  const startInitialDiagBtn = document.querySelector("#start-initial-diagnostic-btn");
  const rtPreflightBtn = document.querySelector("#rt-preflight-btn");
  const rtPreflightReport = document.querySelector("#rt-preflight-report");
  const refreshPlanBtn = document.querySelector("#refresh-plan-btn");
  const paceSelect = document.querySelector("#plan-pace-select");
  const focusSkillSelect = document.querySelector("#plan-focus-skill");
  const savePlanPrefsBtn = document.querySelector("#save-plan-prefs-btn");
  const consciousSkipBtn = document.querySelector("#conscious-skip-btn");

  // Real-Time Coaching Studio DOM
  const rtLevelTabs = document.querySelectorAll("[data-rt-level]");
  const rtDisclaimer = document.querySelector("#rt-level-disclaimer");
  const rtSkillSelect = document.querySelector("#rt-skill-select");
  const rtIntervalSelect = document.querySelector("#rt-interval-select");
  const rtFrequencySelect = document.querySelector("#rt-frequency-select");
  const rtMediaConsent = document.querySelector("#rt-media-consent");
  const rtStartBtn = document.querySelector("#rt-start-session-btn");
  const rtPauseBtn = document.querySelector("#rt-pause-btn");
  const rtResumeBtn = document.querySelector("#rt-resume-btn");
  const rtStopBtn = document.querySelector("#rt-stop-btn");
  const rtWorkspace = document.querySelector("#rt-session-workspace");
  const rtCameraStatus = document.querySelector("#rt-camera-status-badge");
  const rtTelemetryBadge = document.querySelector("#rt-telemetry-badge");
  const rtStepsList = document.querySelector("#rt-steps-list");
  const rtLevel1Controls = document.querySelector("#rt-level1-controls");
  const rtStepFile = document.querySelector("#rt-step-file");
  const rtSubmitStepBtn = document.querySelector("#rt-submit-step-btn");
  const rtCameraBox = document.querySelector("#rt-camera-box");
  const rtVideo = document.querySelector("#rt-video");
  const rtCanvas = document.querySelector("#rt-capture-canvas");
  const rtLevel3VoiceControls = document.querySelector("#rt-level3-voice-controls");
  const rtMicBtn = document.querySelector("#rt-mic-btn");
  const rtBargeInBtn = document.querySelector("#rt-barge-in-btn");
  const rtRepeatBtn = document.querySelector("#rt-repeat-btn");
  const rtMuteBtn = document.querySelector("#rt-mute-btn");
  const rtSkipStepBtn = document.querySelector("#rt-skip-step-btn");
  const rtQuestionInput = document.querySelector("#rt-question-input");
  const rtAskBtn = document.querySelector("#rt-ask-btn");
  const rtLiveMessage = document.querySelector("#rt-live-message");
  const rtFallbackBox = document.querySelector("#rt-fallback-box");
  const rtDemoSvg = document.querySelector("#rt-demo-svg");

  let selectedRtLevel = 1;
  let activeSession = null;
  let mediaStream = null;
  let snapshotTimer = null;
  let wsConn = null;
  let speechRec = null;
  let currentPlanData = null;

  function activeStudentId() {
    const inp = document.querySelector("#student-id");
    return (inp && inp.value.trim()) || localStorage.getItem("drawmentor-student-id") || "student-1";
  }

  function esc(val) {
    return String(val ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  async function loadModelStatus() {
    if (!modelBanner) return;
    try {
      const res = await fetch("/model-status");
      if (!res.ok) return;
      const data = await res.json();
      modelBanner.textContent = data.banner_he;
      modelBanner.className = data.is_mock
        ? "model-mode-banner model-mode-mock"
        : "model-mode-banner model-mode-real";
    } catch {
      modelBanner.textContent = "לא ניתן לטעון את סטטוס המודל מהשרת.";
      modelBanner.className = "model-mode-banner model-mode-error";
    }
  }

  async function refreshTutorPanels() {
    const sid = activeStudentId();
    try {
      const check = await fetch(`/students/${encodeURIComponent(sid)}`);
      if (!check.ok) {
        await fetch("/students", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ student_id: sid, experience_level: "beginner" }),
        });
      }
      const res = await fetch(`/students/${encodeURIComponent(sid)}/analytics`);
      if (!res.ok) return;
      const analytics = await res.json();
      currentPlanData = analytics.personalized_plan;
      renderPlan(analytics);
      renderSkillGraph(analytics.skill_graph);
      renderDecisionsAndPractice(analytics);
    } catch (err) {
      if (decisionsLogBox) decisionsLogBox.textContent = `שגיאה בטעינת נתוני התוכנית: ${err.message}`;
    }
  }
  window.refreshTutorPanels = refreshTutorPanels;

  function renderPlan(analytics) {
    if (!planBox || !analytics.personalized_plan) return;
    const plan = analytics.personalized_plan;
    if (paceSelect && plan.pace?.pace) paceSelect.value = plan.pace.pace;
    const focus = plan.current_focus;
    planBox.innerHTML = `
      <div class="feedback-card">
        <strong>מוקד נוכחי מומלץ (${esc(plan.pace?.label_he || "רגיל")})</strong>
        ${
          focus
            ? `<div><strong>${esc(focus.skill_name_he)}</strong> — ${esc(focus.exercise_title)} (${focus.recommended_minutes} דק')</div>
               <p>${esc(focus.reason_he)}</p>`
            : "<div>השלמת את כל המיומנויות הפעילות!</div>"
        }
        <small>מיומנויות שנרכשו: ${plan.mastered_skills.length} · דילוגים מודעים: ${plan.skipped_skills.length}</small>
      </div>
      <div class="feedback-card">
        <strong>השלבים הבאים במסלול האישי</strong>
        <ol class="steps">
          ${(plan.upcoming_steps || [])
            .slice(0, 4)
            .map((s) => `<li><strong>${esc(s.skill_name_he)}:</strong> ${esc(s.exercise_title)}</li>`)
            .join("")}
        </ol>
      </div>
    `;
  }

  function renderSkillGraph(graph) {
    if (!skillGraphGrid || !graph?.nodes) return;
    skillGraphGrid.innerHTML = graph.nodes
      .map((node) => {
        const st = node.status || {};
        const cls = st.mastered
          ? "skill-node mastered"
          : st.is_recurring_difficulty
            ? "skill-node recurring"
            : node.unlocked
              ? "skill-node unlocked"
              : "skill-node locked";
        return `
          <article class="${cls}">
            <div class="topbar">
              <strong>${esc(node.name_he)}</strong>
              <span class="badge">Rubric ${st.rubric_level ?? 0}/3</span>
            </div>
            <small>רמה ${node.level} · תלות: ${node.prerequisites.length ? esc(node.prerequisites.join(", ")) : "ללא"}</small>
            <div>ניסיונות: ${st.attempts ?? 0} · ציון אחרון: ${(st.latest_score ?? 0).toFixed(2)}</div>
            ${st.is_recurring_difficulty ? `<div class="tag-warn">זוהה קושי חוזר — פירוק משימה מומלץ</div>` : ""}
          </article>
        `;
      })
      .join("");
  }

  function buildTrendSparklineSvg(points) {
    if (!points || points.length < 2) return "";
    const w = 130;
    const h = 30;
    const step = w / Math.max(1, points.length - 1);
    const coords = points
      .map((pt, i) => `${(i * step).toFixed(1)},${(h - Math.max(0.05, Math.min(0.95, pt.score)) * h).toFixed(1)}`)
      .join(" ");
    return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-label="מגמת ציון"><polyline fill="none" stroke="#256f68" stroke-width="2" points="${coords}"/></svg>`;
  }

  function renderDecisionsAndPractice(analytics) {
    if (!decisionsLogBox) return;
    const prac = analytics.practice_summary || {};
    const comps = analytics.same_difficulty_comparisons || [];
    const decisions = analytics.decisions || [];
    const mistakes = analytics.recurring_mistakes || [];
    const trends = analytics.skill_trends || {};
    const trendHtml = Object.entries(trends)
      .filter(([, pts]) => pts.length >= 2)
      .slice(0, 4)
      .map(
        ([sid, pts]) =>
          `<div class="trend-row"><span>${esc(sid)} (${pts[0].score.toFixed(2)} → ${pts[pts.length - 1].score.toFixed(2)})</span>${buildTrendSparklineSvg(pts)}</div>`,
      )
      .join("");
    const mistakesHtml = mistakes.length
      ? `<div class="list-item"><strong>טעויות חוזרות שזוהו (${mistakes.length}):</strong>${mistakes
          .slice(0, 3)
          .map((m) => `<div>• <strong>${esc(m.skill_id)}</strong> (${m.occurrences}×): ${esc(m.fix_he)}</div>`)
          .join("")}</div>`
      : "";
    decisionsLogBox.className = "";
    decisionsLogBox.innerHTML = `
      <div class="list-item">
        <strong>זמן תרגול מצטבר: ${prac.total_practice_minutes ?? 0} דקות (${prac.sessions_logged ?? 0} סשנים)</strong>
        ${
          comps.length
            ? `<div>השוואות באותם קריטריונים: ${comps
                .map((c) => `${esc(c.skill_id)} (${c.score_delta >= 0 ? "+" : ""}${c.score_delta.toFixed(2)}, ${esc(c.trend)})`)
                .join(" · ")}</div>`
            : "<div>השלם לפחות 2 ציורים באותה מיומנות להשוואה מדידה.</div>"
        }
        ${trendHtml ? `<div class="trend-list">${trendHtml}</div>` : ""}
      </div>
      ${mistakesHtml}
      ${
        decisions.length
          ? decisions
              .slice(0, 5)
              .map(
                (d) => `
              <div class="list-item">
                <strong>${esc(d.rule_id)} → ${esc(d.action)} (${esc(d.target_skill_id)})</strong>
                <div>${esc(d.rationale_he)}</div>
              </div>
            `,
              )
              .join("")
          : '<div class="empty">אין עדיין החלטות רשומות ממנוע החוקים.</div>'
      }
    `;
  }

  async function searchKnowledge(q = "") {
    if (!kbResultsBox) return;
    try {
      const [kbRes, wikiRes] = await Promise.all([
        fetch(`/knowledge-base${q ? `?q=${encodeURIComponent(q)}` : ""}`),
        fetch(`/knowledge-base/wiki${q ? `?q=${encodeURIComponent(q)}` : ""}`),
      ]);
      const kb = await kbRes.json();
      const wiki = await wikiRes.json();
      const exercises = (kb.exercises || []).slice(0, 4);
      const mistakes = (kb.common_mistakes || []).slice(0, 3);
      kbResultsBox.innerHTML = `
        <div class="list-item">
          <strong>תרגילים במאגר (${(kb.exercises || []).length}):</strong>
          ${exercises.map((e) => `<div>• ${esc(e.title_he)} (קושי ${e.difficulty_level})</div>`).join("")}
        </div>
        <div class="list-item">
          <strong>שגיאות נפוצות ותיקונים:</strong>
          ${mistakes.map((m) => `<div>• ${esc(m.symptom_he)} → ${esc(m.fix_he)}</div>`).join("")}
        </div>
        <div class="list-item">
          <strong>גשר LLM Wiki (קריאה בלבד, מופרד):</strong>
          <div>${wiki.available ? `מחובר (${wiki.indexed_markdown_notes} פתקים זמינים)` : "לא מחובר / לא נמצאו פתקים"}</div>
          ${(wiki.matches || []).map((m) => `<div>• ${esc(m.title)} (${esc(m.relative_path)})</div>`).join("")}
        </div>
      `;
    } catch {
      kbResultsBox.textContent = "שגיאה בטעינת מאגר הידע.";
    }
  }

  if (savePlanPrefsBtn) {
    savePlanPrefsBtn.addEventListener("click", async () => {
      const sid = activeStudentId();
      await fetch(`/students/${encodeURIComponent(sid)}/plan/preferences`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          pace: paceSelect?.value || "standard",
          selected_focus_skill: focusSkillSelect?.value || "",
        }),
      });
      await refreshTutorPanels();
    });
  }

  if (consciousSkipBtn) {
    consciousSkipBtn.addEventListener("click", async () => {
      const target = currentPlanData?.current_focus?.skill_id;
      if (!target) return;
      const reason = window.prompt(`סיבת דילוג מודע על ${target}:`, "רוצה לעבור לנושא אחר כרגע");
      if (reason === null) return;
      await fetch(`/students/${encodeURIComponent(activeStudentId())}/plan/skip`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ skill_id: target, reason: reason || "דילוג מודע" }),
      });
      await refreshTutorPanels();
    });
  }

  if (refreshPlanBtn) refreshPlanBtn.addEventListener("click", refreshTutorPanels);
  if (kbSearchBtn) kbSearchBtn.addEventListener("click", () => searchKnowledge(kbSearchInput?.value || ""));
  if (startInitialDiagBtn) {
    startInitialDiagBtn.addEventListener("click", () => {
      if (typeof window.startGuidedInitialDiagnostic === "function") {
        window.startGuidedInitialDiagnostic();
      }
    });
  }
  if (kbAddSubmitBtn) {
    kbAddSubmitBtn.addEventListener("click", async () => {
      const section = kbAddSection?.value || "techniques";
      const skill = kbAddSkill?.value.trim() || "line_control";
      const title = kbAddTitle?.value.trim() || "";
      const body = kbAddBody?.value.trim() || "";
      if (!title || !body) return;
      const entry =
        section === "common_mistakes"
          ? { skill_id: skill, symptom_he: title, fix_he: body }
          : section === "teaching_rules"
            ? { condition_he: title, action_he: body }
            : section === "exercises"
              ? { skill_id: skill, title_he: title, difficulty_level: 2, duration_minutes: 10, steps_he: [body] }
              : { skill_id: skill, title_he: title, summary_he: body, difficulty_level: 1 };
      const res = await fetch("/knowledge-base/entries", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ section, entry }),
      });
      if (res.ok) {
        if (kbAddTitle) kbAddTitle.value = "";
        if (kbAddBody) kbAddBody.value = "";
        await searchKnowledge(kbSearchInput?.value || "");
      }
    });
  }
  if (rtPreflightBtn) {
    rtPreflightBtn.addEventListener("click", async () => {
      if (!rtPreflightReport) return;
      rtPreflightReport.classList.remove("hidden");
      rtPreflightReport.textContent = "בודק מצלמה, מיקרופון, STT ו-TTS...";
      const checks = [];
      const hasStt = Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
      checks.push(`זיהוי דיבור בדפדפן (Web Speech STT): ${hasStt ? "נתמך" : "לא נתמך (Server STT + טקסט זמינים)"}`);
      const voices = "speechSynthesis" in window ? window.speechSynthesis.getVoices() : [];
      const heVoices = voices.filter((v) => (v.lang || "").toLowerCase().startsWith("he"));
      checks.push(`קריינות (TTS): ${"speechSynthesis" in window ? `נתמך (${heVoices.length} קולות עברית)` : "לא נתמך"}`);
      if (navigator.mediaDevices?.getUserMedia) {
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
          const vTrack = stream.getVideoTracks()[0];
          const aTrack = stream.getAudioTracks()[0];
          const vSettings = vTrack?.getSettings ? vTrack.getSettings() : {};
          checks.push(`מצלמה: תקינה (${vTrack?.label || "Video"} · ${vSettings.width || "?"}x${vSettings.height || "?"})`);
          checks.push(`מיקרופון: תקין (${aTrack?.label || "Audio"})`);
          stream.getTracks().forEach((t) => t.stop());
        } catch (err) {
          checks.push(`גישה למצלמה/מיקרופון נכשלה או נדחתה: ${err.message}`);
        }
      } else {
        checks.push("getUserMedia אינו זמין (נדרש localhost או HTTPS).");
      }
      rtPreflightReport.innerHTML = `<strong>תוצאות בדיקת חומרה (Pre-Flight):</strong><ul class="steps">${checks
        .map((c) => `<li>${esc(c)}</li>`)
        .join("")}</ul>`;
    });
  }

  // --- REAL-TIME COACHING STUDIO (LEVELS 1, 2, 3) ---
  const levelDisclaimers = {
    1: "רמה 1: תרגול מודרך שלב-אחר-שלב עם צילום/העלאה לפי דרישה — כל שלב נשמר עם היסטוריית תיקונים.",
    2: "רמה 2: ניטור צילומים תקופתי אוטומטי מהמצלמה (אינו וידאו רציף בזמן אמת). נדרש אישור מצלמה; פריימים כפולים/מטושטשים/מוסתרים מדולגים אוטומטית.",
    3: "רמה 3: מורה חי אינטראקטיבי במצלמה + קול (STT/TTS עם Barge-in, השתקה, חזרה והתערבות רק כשיש ראיה מספקת). בעת תקלה מוצע מעבר לרמה 1 או 2.",
  };

  rtLevelTabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedRtLevel = Number(btn.dataset.rtLevel || 1);
      rtLevelTabs.forEach((b) => b.classList.toggle("active", b === btn));
      if (rtDisclaimer) rtDisclaimer.textContent = levelDisclaimers[selectedRtLevel];
    });
  });

  function speakHebrew(text) {
    if (!text || !("speechSynthesis" in window)) return;
    if (activeSession?.is_muted) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "he-IL";
    utter.rate = 1.02;
    window.speechSynthesis.speak(utter);
  }

  function stopSpeechBargeIn() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }

  function renderSessionUI(session) {
    activeSession = session;
    if (rtWorkspace) rtWorkspace.classList.remove("hidden");
    if (rtDemoSvg && session.demo?.svg) rtDemoSvg.innerHTML = session.demo.svg;
    if (rtTelemetryBadge && session.telemetry) {
      rtTelemetryBadge.textContent = `השהיה ממוצעת: ${session.telemetry.avg_latency_ms} ms (יעד ≤ ${session.telemetry.latency_target_ms} ms) · עלות: $${session.telemetry.estimated_cost_usd.toFixed(4)} · נותחו ${session.telemetry.total_frames_analyzed}/${session.telemetry.total_frames_received}`;
    }
    if (rtCameraStatus) {
      rtCameraStatus.textContent = `רמה ${session.level} · סטטוס: ${session.status} · מצלמה: ${session.state?.camera_active ? "פעילה" : "כבויה"}${session.is_muted ? " · מושתק" : ""}`;
    }
    if (rtStepsList) {
      rtStepsList.innerHTML = (session.steps || [])
        .map(
          (st) => `
          <div class="list-item ${st.step_index === session.current_step_index ? "active-step-card" : ""}">
            <strong>${esc(st.title_he)} (${esc(st.status)})</strong>
            <div>${esc(st.goal_he)}</div>
            <small>ניסיונות בשלב: ${(st.revisions || []).length}${st.skip_reason ? ` · דילוג: ${esc(st.skip_reason)}` : ""}</small>
          </div>
        `,
        )
        .join("");
    }
    rtLevel1Controls?.classList.toggle("hidden", session.level !== 1);
    rtCameraBox?.classList.toggle("hidden", session.level === 1);
    rtLevel3VoiceControls?.classList.toggle("hidden", session.level !== 3);
    rtPauseBtn?.classList.toggle("hidden", session.level === 1 || session.status !== "active");
    rtResumeBtn?.classList.toggle("hidden", session.level === 1 || session.status !== "paused");
    rtStopBtn?.classList.toggle("hidden", session.level === 1);
  }

  function showFallbackBanner(payload) {
    if (!rtFallbackBox) return;
    rtFallbackBox.classList.remove("hidden");
    rtFallbackBox.innerHTML = `
      <strong>שגיאת חיבור/מודל בזמן אמת</strong>
      <div>${esc(payload.provider_error || "הקריאה נכשלה.")}</div>
      <div class="row">
        <button type="button" id="rt-fb-l1">מעבר לרמה 1 (צילום לפי דרישה)</button>
        <button type="button" id="rt-fb-l2" class="secondary-button">מעבר לרמה 2 (צילום תקופתי)</button>
      </div>
    `;
    document.querySelector("#rt-fb-l1")?.addEventListener("click", () => {
      stopMediaStreams();
      selectedRtLevel = 1;
      rtStartBtn?.click();
    });
    document.querySelector("#rt-fb-l2")?.addEventListener("click", () => {
      stopMediaStreams();
      selectedRtLevel = 2;
      rtStartBtn?.click();
    });
  }

  function stopMediaStreams() {
    if (snapshotTimer) {
      clearInterval(snapshotTimer);
      snapshotTimer = null;
    }
    if (mediaStream) {
      mediaStream.getTracks().forEach((t) => t.stop());
      mediaStream = null;
    }
    if (wsConn) {
      try {
        wsConn.close();
      } catch {}
      wsConn = null;
    }
    if (speechRec) {
      try {
        speechRec.stop();
      } catch {}
      speechRec = null;
    }
    stopSpeechBargeIn();
  }

  function computeCanvasMetrics(ctx, w, h) {
    const data = ctx.getImageData(0, 0, w, h).data;
    let sum = 0;
    let grad = 0;
    let darkCenter = 0;
    let centerCount = 0;
    for (let y = 0; y < h; y += 2) {
      for (let x = 0; x < w; x += 2) {
        const idx = (y * w + x) * 4;
        const lum = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
        sum += lum;
        if (x + 2 < w) {
          const idx2 = (y * w + x + 2) * 4;
          const lum2 = 0.299 * data[idx2] + 0.587 * data[idx2 + 1] + 0.114 * data[idx2 + 2];
          grad += Math.abs(lum - lum2);
        }
        if (x > w * 0.25 && x < w * 0.75 && y > h * 0.25 && y < h * 0.75) {
          centerCount += 1;
          if (lum < 45) darkCenter += 1;
        }
      }
    }
    const samples = Math.max(1, (w / 2) * (h / 2));
    return {
      mean_brightness: Number((sum / samples).toFixed(2)),
      edge_energy: Number((grad / samples).toFixed(2)),
      center_dark_ratio: Number((darkCenter / Math.max(1, centerCount)).toFixed(3)),
    };
  }

  async function captureAndSendCameraFrame() {
    if (!activeSession || activeSession.status !== "active" || !rtVideo || !rtVideo.videoWidth) return;
    const w = 320;
    const h = Math.round((rtVideo.videoHeight / rtVideo.videoWidth) * w) || 240;
    rtCanvas.width = w;
    rtCanvas.height = h;
    const ctx = rtCanvas.getContext("2d");
    ctx.drawImage(rtVideo, 0, 0, w, h);
    const metrics = computeCanvasMetrics(ctx, w, h);

    if (activeSession.level === 3 && wsConn && wsConn.readyState === WebSocket.OPEN) {
      const dataUrl = rtCanvas.toDataURL("image/png");
      wsConn.send(
        JSON.stringify({
          type: "camera_frame",
          image_base64: dataUrl,
          mime_type: "image/png",
          client_metrics: metrics,
        }),
      );
      return;
    }

    const blob = await new Promise((resolve) => rtCanvas.toBlob(resolve, "image/png"));
    if (!blob) return;
    const fd = new FormData();
    fd.append("file", blob, "frame.png");
    fd.append("client_metrics_json", JSON.stringify(metrics));
    const res = await fetch(`/coaching/sessions/${encodeURIComponent(activeSession.session_id)}/frame`, {
      method: "POST",
      body: fd,
    });
    const payload = await res.json();
    handleFrameResponse(payload);
  }

  function handleFrameResponse(payload) {
    if (payload.status === "provider_failed") {
      showFallbackBanner(payload);
      return;
    }
    rtFallbackBox?.classList.add("hidden");
    if (payload.telemetry && rtTelemetryBadge) {
      rtTelemetryBadge.textContent = `השהיה: ${payload.latency_ms} ms · ממוצע: ${payload.telemetry.avg_latency_ms} ms · עלות: $${payload.telemetry.estimated_cost_usd.toFixed(4)} · נותחו ${payload.telemetry.total_frames_analyzed}/${payload.telemetry.total_frames_received}`;
    }
    if (payload.status === "suppressed") {
      if (payload.user_notice_he && rtLiveMessage) {
        rtLiveMessage.textContent = `[דילוג חכם: ${payload.suppression_reason}] ${payload.user_notice_he}`;
      }
      return;
    }
    if (payload.intervened && payload.intervention) {
      if (rtLiveMessage) rtLiveMessage.textContent = payload.intervention.short_message_he || "";
      if (payload.svg_demonstration?.svg && rtDemoSvg) rtDemoSvg.innerHTML = payload.svg_demonstration.svg;
      if (payload.speech_text_he) speakHebrew(payload.speech_text_he);
    } else if (rtLiveMessage) {
      rtLiveMessage.textContent = `הפריים נבדק (${payload.latency_ms} ms) — ממשיך לעבוד בלי להפריע (${payload.intervention?.reason || "אין התערבות"}).`;
    }
  }

  if (rtStartBtn) {
    rtStartBtn.addEventListener("click", async () => {
      stopMediaStreams();
      rtFallbackBox?.classList.add("hidden");
      const consent = Boolean(rtMediaConsent?.checked);
      if (selectedRtLevel >= 2 && !consent) {
        if (rtLiveMessage) rtLiveMessage.textContent = "נדרש אישור מפורש למצלמה/מיקרופון לפני הפעלת רמה 2 או 3.";
        return;
      }
      const sid = activeStudentId();
      const res = await fetch("/coaching/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: sid,
          level: selectedRtLevel,
          skill_id: rtSkillSelect?.value || "perspective.one_point",
          media_consent_granted: consent,
          interval_seconds: Number(rtIntervalSelect?.value || 5),
          feedback_frequency: rtFrequencySelect?.value || "medium",
          light_source_position: document.querySelector("#light-source")?.value || null,
        }),
      });
      if (!res.ok) {
        if (rtLiveMessage) rtLiveMessage.textContent = `שגיאה בפתיחת סשן: ${await res.text()}`;
        return;
      }
      const session = await res.json();
      renderSessionUI(session);
      if (rtLiveMessage) rtLiveMessage.textContent = session.state?.last_utterance_he || "הסשן פעיל.";

      if (selectedRtLevel >= 2 && navigator.mediaDevices?.getUserMedia) {
        try {
          mediaStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
          rtVideo.srcObject = mediaStream;
          const intervalMs = (session.interval_seconds || 5) * 1000;
          snapshotTimer = setInterval(captureAndSendCameraFrame, intervalMs);
        } catch (err) {
          if (rtLiveMessage) rtLiveMessage.textContent = `לא ניתן להפעיל מצלמה בדפדפן (${err.message}). ניתן להמשיך ברמה 1.`;
        }
      }

      if (selectedRtLevel === 3) {
        const proto = window.location.protocol === "https:" ? "wss" : "ws";
        const jwt = localStorage.getItem("drawmentor-jwt");
        const tokenQs = jwt ? `?token=${encodeURIComponent(jwt)}` : "";
        wsConn = new WebSocket(`${proto}://${window.location.host}/ws/coaching/${encodeURIComponent(session.session_id)}${tokenQs}`);
        wsConn.onmessage = (evt) => {
          const msg = JSON.parse(evt.data);
          if (msg.type === "frame_result") handleFrameResponse(msg);
          if (msg.type === "tutor_answer") {
            if (rtLiveMessage) rtLiveMessage.textContent = msg.answer_he;
            if (msg.svg_demonstration?.svg && rtDemoSvg) rtDemoSvg.innerHTML = msg.svg_demonstration.svg;
            if (msg.speech_text_he) speakHebrew(msg.speech_text_he);
          }
        };
        wsConn.onerror = () => {
          showFallbackBanner({ provider_error: "חיבור WebSocket בזמן אמת נכשל — ניתן לעבור לרמה 1 או 2." });
        };
      }
    });
  }

  if (rtSubmitStepBtn) {
    rtSubmitStepBtn.addEventListener("click", async () => {
      if (!activeSession || !rtStepFile?.files?.[0]) return;
      const fd = new FormData();
      fd.append("file", rtStepFile.files[0]);
      const res = await fetch(`/coaching/sessions/${encodeURIComponent(activeSession.session_id)}/step-capture`, {
        method: "POST",
        body: fd,
      });
      const payload = await res.json();
      if (payload.status === "provider_failed") {
        showFallbackBanner(payload);
        return;
      }
      if (payload.status === "clarification_required") {
        if (rtLiveMessage) rtLiveMessage.textContent = payload.clarification_question;
        return;
      }
      if (payload.session) renderSessionUI(payload.session);
      if (payload.svg_demonstration?.svg && rtDemoSvg) rtDemoSvg.innerHTML = payload.svg_demonstration.svg;
      if (rtLiveMessage) {
        rtLiveMessage.textContent = payload.teaching?.primary_improvement?.explanation || "השלב נבדק בהצלחה.";
      }
    });
  }

  async function sendControls(patch) {
    if (!activeSession) return;
    const res = await fetch(`/coaching/sessions/${encodeURIComponent(activeSession.session_id)}/controls`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    });
    if (res.ok) renderSessionUI(await res.json());
  }

  rtPauseBtn?.addEventListener("click", () => sendControls({ status: "paused" }));
  rtResumeBtn?.addEventListener("click", () => sendControls({ status: "active", camera_active: true }));
  rtStopBtn?.addEventListener("click", () => {
    stopMediaStreams();
    sendControls({ status: "completed", camera_active: false, mic_active: false });
  });
  rtMuteBtn?.addEventListener("click", () => {
    if (!activeSession) return;
    const nextMute = !activeSession.is_muted;
    if (nextMute) stopSpeechBargeIn();
    sendControls({ is_muted: nextMute });
  });
  rtBargeInBtn?.addEventListener("click", () => {
    stopSpeechBargeIn();
    sendControls({ barge_in: true });
    if (rtLiveMessage) rtLiveMessage.textContent = "הדיבור נקטע (Barge-in) — אני מקשיב לך.";
  });
  rtRepeatBtn?.addEventListener("click", async () => {
    if (!activeSession) return;
    const res = await fetch(`/coaching/sessions/${encodeURIComponent(activeSession.session_id)}/repeat`, { method: "POST" });
    if (!res.ok) return;
    const data = await res.json();
    if (rtLiveMessage) rtLiveMessage.textContent = data.utterance_he;
    if (data.speech_text_he) speakHebrew(data.speech_text_he);
  });
  rtSkipStepBtn?.addEventListener("click", async () => {
    if (!activeSession) return;
    const reason = window.prompt("סיבת דילוג על השלב הנוכחי:", "דילוג מודע");
    if (reason === null) return;
    const res = await fetch(`/coaching/sessions/${encodeURIComponent(activeSession.session_id)}/skip-step`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason }),
    });
    if (res.ok) renderSessionUI(await res.json());
  });

  async function askTutor(text, mode = "text") {
    if (!activeSession || !text.trim()) return;
    stopSpeechBargeIn();
    if (activeSession.level === 3 && wsConn && wsConn.readyState === WebSocket.OPEN) {
      wsConn.send(JSON.stringify({ type: "voice_question", text, input_mode: mode }));
      return;
    }
    const res = await fetch(`/coaching/sessions/${encodeURIComponent(activeSession.session_id)}/question`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_text: text, input_mode: mode }),
    });
    if (!res.ok) return;
    const data = await res.json();
    if (rtLiveMessage) rtLiveMessage.textContent = data.answer_he;
    if (data.svg_demonstration?.svg && rtDemoSvg) rtDemoSvg.innerHTML = data.svg_demonstration.svg;
    if (data.speech_text_he) speakHebrew(data.speech_text_he);
  }

  rtAskBtn?.addEventListener("click", () => {
    const q = rtQuestionInput?.value || "";
    if (!q.trim()) return;
    rtQuestionInput.value = "";
    askTutor(q, "text");
  });

  rtMicBtn?.addEventListener("click", () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      if (rtLiveMessage) rtLiveMessage.textContent = "זיהוי דיבור (Web Speech API) לא נתמך בדפדפן זה — השתמש בתיבת השאלה בטקסט.";
      return;
    }
    stopSpeechBargeIn();
    speechRec = new SpeechRecognition();
    speechRec.lang = "he-IL";
    speechRec.interimResults = false;
    speechRec.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) askTutor(transcript, "voice");
    };
    speechRec.start();
    if (rtLiveMessage) rtLiveMessage.textContent = "מקשיב לשאלה שלך בעברית...";
  });

  async function loadAuthAndMetrics() {
    try {
      const meRes = await fetch("/auth/me");
      if (meRes.ok) {
        const me = await meRes.json();
        if (me.authenticated) {
          if (authStatusLabel) authStatusLabel.textContent = `מחובר: ${me.email || me.student_id}`;
          authLogoutBtn?.classList.remove("hidden");
          if (me.student_id) {
            localStorage.setItem("drawmentor-student-id", me.student_id);
            const sidInput = document.querySelector("#student-id");
            if (sidInput) sidInput.value = me.student_id;
          }
        } else if (me.auth_mode === "token") {
          authPanel?.classList.remove("hidden");
          if (authStatusLabel) authStatusLabel.textContent = "מצב ייצור מאובטח — נדרשת התחברות";
        }
      }
      const mRes = await fetch("/metrics");
      if (mRes.ok && metricsSummaryBadge) {
        const m = await mRes.json();
        const u = m.usage || {};
        metricsSummaryBadge.textContent = `תקציב AI יומי: $${(u.daily_spend_usd || 0).toFixed(4)} / $${(u.daily_budget_usd || 2).toFixed(2)} · Auth: ${m.auth_mode}`;
      }
    } catch {}
  }

  toggleAuthPanelBtn?.addEventListener("click", () => authPanel?.classList.toggle("hidden"));

  async function doAuth(endpoint) {
    const email = authEmailInput?.value.trim() || "";
    const password = authPasswordInput?.value || "";
    if (!email || password.length < 8) {
      if (authFeedbackMsg) authFeedbackMsg.textContent = "הזן אימייל וסיסמה באורך 8 תווים לפחות.";
      return;
    }
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const data = await res.json();
    if (!res.ok) {
      if (authFeedbackMsg) authFeedbackMsg.textContent = `שגיאה: ${data.detail || res.status}`;
      return;
    }
    localStorage.setItem("drawmentor-jwt", data.access_token);
    localStorage.setItem("drawmentor-student-id", data.student_id);
    if (authFeedbackMsg) authFeedbackMsg.textContent = `התחברת בהצלחה בתור ${data.student_id}`;
    await loadAuthAndMetrics();
    await refreshTutorPanels();
  }

  authLoginBtn?.addEventListener("click", () => doAuth("/auth/login"));
  authRegisterBtn?.addEventListener("click", () => doAuth("/auth/register"));
  authLogoutBtn?.addEventListener("click", () => {
    localStorage.removeItem("drawmentor-jwt");
    authLogoutBtn.classList.add("hidden");
    if (authStatusLabel) authStatusLabel.textContent = "התנתקת מהמערכת.";
    loadAuthAndMetrics();
  });

  // Level 3 Server-Side STT Recorder (MediaRecorder -> POST /coaching/sessions/{id}/transcribe)
  rtServerSttBtn?.addEventListener("click", async () => {
    if (!activeSession) return;
    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
      rtServerSttBtn.textContent = "הקלטה לשרת (Server STT)";
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      if (rtLiveMessage) rtLiveMessage.textContent = "הקלטת מיקרופון אינה נתמכת בדפדפן זה — השתמש בשאלת טקסט.";
      return;
    }
    try {
      stopSpeechBargeIn();
      const audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioChunks = [];
      mediaRecorder = new MediaRecorder(audioStream);
      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunks.push(e.data);
      };
      mediaRecorder.onstop = async () => {
        audioStream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunks, { type: "audio/webm" });
        const fd = new FormData();
        fd.append("file", blob, "voice.webm");
        fd.append("language", "he");
        fd.append("ask_immediately", "true");
        const res = await fetch(`/coaching/sessions/${encodeURIComponent(activeSession.session_id)}/transcribe`, {
          method: "POST",
          body: fd,
        });
        const data = await res.json();
        if (data.tutor_response) {
          if (rtLiveMessage) rtLiveMessage.textContent = `[תמלול: "${data.stt.transcript}"] ${data.tutor_response.answer_he}`;
          if (data.tutor_response.svg_demonstration?.svg && rtDemoSvg) {
            rtDemoSvg.innerHTML = data.tutor_response.svg_demonstration.svg;
          }
          if (data.tutor_response.speech_text_he) speakHebrew(data.tutor_response.speech_text_he);
        } else if (rtLiveMessage) {
          rtLiveMessage.textContent = `Server STT (${data.stt?.status || "error"}): ${data.stt?.error || "לא התקבל תמלול."}`;
        }
      };
      mediaRecorder.start();
      rtServerSttBtn.textContent = "עצור ושלח הקלטה";
      if (rtLiveMessage) rtLiveMessage.textContent = "מקליט שאלה לשרת... לחץ שוב כדי לשלוח.";
    } catch (err) {
      if (rtLiveMessage) rtLiveMessage.textContent = `שגיאת מיקרופון: ${err.message}`;
    }
  });

  // Initial boot
  loadModelStatus();
  loadAuthAndMetrics();
  refreshTutorPanels();
  searchKnowledge("");
})();

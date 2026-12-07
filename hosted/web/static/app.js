/* kembar early-access shell: small, dependency-free, and honest about every state. */
"use strict";

const PAGE = document.body.dataset.page;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child === null || child === undefined) continue;
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

async function api(path, options) {
  const settings = { method: "GET", credentials: "same-origin", headers: {} };
  if (options && options.method) settings.method = options.method;
  if (options && options.body !== undefined) {
    settings.headers["Content-Type"] = "application/json";
    settings.body = JSON.stringify(options.body);
  }
  const response = await fetch(path, settings);
  let payload = null;
  try { payload = await response.json(); } catch (error) { payload = null; }
  if (!response.ok) {
    const failure = new Error((payload && payload.message) || "That request did not go through.");
    failure.status = response.status;
    failure.code = payload && payload.error;
    failure.payload = payload;
    throw failure;
  }
  return payload;
}

function setStatus(node, message, kind) {
  if (!node) return;
  node.hidden = false;
  node.textContent = message;
  if (kind) node.dataset.kind = kind;
  else delete node.dataset.kind;
}

function clearStatus(node) {
  if (!node) return;
  node.textContent = "";
  node.hidden = true;
  delete node.dataset.kind;
}

function formatDate(iso) {
  if (!iso) return "—";
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return "—";
  return when.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function formatSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes >= 1000 * 1000 * 1000) return (bytes / (1000 * 1000 * 1000)).toFixed(2) + " GB";
  if (bytes >= 1000 * 1000) return (bytes / (1000 * 1000)).toFixed(1) + " MB";
  if (bytes >= 1000) return Math.round(bytes / 1000) + " KB";
  return bytes + " bytes";
}

function stageLabel(stage) {
  if (stage === "setup") return "Setup";
  if (stage === "cut_review") return "Cut review";
  if (stage === "styling") return "Styling";
  if (stage === "edit_review") return "Edit preview review";
  return stage ? String(stage) : "—";
}

function showFailure(container, message, retry) {
  container.replaceChildren();
  const panel = el("div", { class: "panel" },
    el("h2", { text: "Something did not load" }),
    el("p", { class: "status", "data-kind": "error", role: "alert", text: message }));
  if (retry) {
    const button = el("button", { class: "secondary", type: "button", text: "Try again" });
    button.addEventListener("click", retry);
    panel.append(button);
  }
  container.append(panel);
  container.hidden = false;
}

function showInlineFailure(node, message, retry) {
  if (!node) return;
  node.hidden = false;
  node.replaceChildren(document.createTextNode(message));
  node.dataset.kind = "error";
  const button = el("button", { class: "secondary", type: "button", text: "Try again" });
  button.addEventListener("click", retry);
  node.append(" ", button);
}

function toSignIn() {
  window.location.replace("/access");
}

function wireSignOut() {
  const button = document.getElementById("sign-out");
  if (!button) return;
  button.addEventListener("click", async () => {
    button.disabled = true;
    try { await api("/api/access/signout", { method: "POST", body: {} }); } catch (error) { /* still leave */ }
    toSignIn();
  });
}

function allowanceCard(title, decision, note) {
  const figure = decision && decision.limit !== null && decision.limit !== undefined
    ? `${decision.used} of ${decision.limit}`
    : "—";
  const card = el("section", { class: "allowance" },
    el("h2", { text: title }),
    el("p", { class: "figure", text: figure }));
  const details = [];
  if (decision && decision.remaining !== null && decision.remaining !== undefined) {
    details.push(decision.remaining === 0
      ? "No room left on this allowance."
      : `${decision.remaining} still available.`);
  }
  if (note) details.push(note);
  if (decision && decision.guidance) details.push(decision.guidance);
  if (details.length) card.append(el("p", { text: details.join(" ") }));
  return card;
}

/* ------------------------------------------------------------------ access */
function startAccess() {
  const form = document.getElementById("request-form");
  const email = document.getElementById("email");
  const button = document.getElementById("request-button");
  const status = document.getElementById("access-status");
  const linkState = document.getElementById("link-state");
  const linkMessage = document.getElementById("link-message");
  const linkRetry = document.getElementById("link-retry");

  if (!form) return;

  linkRetry.addEventListener("click", () => {
    linkState.hidden = true;
    form.hidden = false;
    email.focus();
  });

  const hash = window.location.hash || "";
  const match = hash.match(/(?:^#|&)token=([^&]+)/);
  if (match) {
    history.replaceState(null, "", window.location.pathname);
    form.hidden = true;
    linkState.hidden = false;
    let token = null;
    try { token = decodeURIComponent(match[1]); } catch (error) { token = null; }
    if (!token) {
      setStatus(linkMessage, "That sign-in link is not valid.", "error");
      linkRetry.hidden = false;
      linkRetry.focus();
      return;
    }
    setStatus(linkMessage, "Checking this sign-in link…", "muted");
    api("/api/access/verify", { method: "POST", body: { token } })
      .then(() => window.location.replace("/work"))
      .catch((error) => {
        const message = error.payload
          ? error.payload.message
          : "We could not check that link. Try again.";
        setStatus(linkMessage, message, "error");
        if (error.payload && error.payload.guidance) {
          linkMessage.textContent += " " + error.payload.guidance;
        }
        linkRetry.hidden = false;
        linkRetry.focus();
      });
    return;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearStatus(status);
    if (!email.value.trim()) {
      email.setAttribute("aria-invalid", "true");
      setStatus(status, "Enter the email address you registered with.", "error");
      email.focus();
      return;
    }
    email.removeAttribute("aria-invalid");
    button.disabled = true;
    setStatus(status, "Checking that address…", "muted");
    try {
      const result = await api("/api/access/request", { method: "POST", body: { email: email.value } });
      if (result.outcome === "link_sent") {
        setStatus(status,
          `If that address is on the early-access list, a sign-in link is on its way. It expires ${formatDate(result.expires_at)}.`,
          "ok");
      } else {
        setStatus(status,
          "That address is not on the early-access list yet. Use the address you registered with.",
          "blocked");
      }
    } catch (error) {
      const message = (error.payload && error.payload.message) || "We could not check that address. Try again.";
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(status, message + guidance, "error");
    } finally {
      button.disabled = false;
    }
  });
}

/* -------------------------------------------------------------------- work */
function startWork() {
  const status = document.getElementById("work-status");
  const body = document.getElementById("work-body");
  const dialog = document.getElementById("delete-dialog");
  const dialogForm = dialog.querySelector("form");
  const dialogSubject = document.getElementById("delete-subject");
  const dialogConsequence = document.getElementById("delete-consequence");
  const dialogStatus = document.getElementById("delete-status");
  const confirmButton = document.getElementById("delete-confirm");
  let trigger = null;
  let pending = null;
  let admission = null;

  async function load(successMessage) {
    body.hidden = true;
    if (successMessage) setStatus(status, "Updating your saved work…", "muted");
    else setStatus(status, "Loading your saved work…", "muted");
    try {
      const session = await api("/api/session");
      if (!session.authenticated) { toSignIn(); return; }
      admission = session.admission;
      if (!admission.allowed) { renderBlocked(); return; }
      const work = await api("/api/work");
      renderWork(work);
      if (successMessage) setStatus(status, successMessage, "ok");
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      showFailure(body, (error.payload && error.payload.message) || "Your saved work could not be loaded.", () => load());
    } finally {
      if (!successMessage) clearStatus(status);
    }
  }

  function renderBlocked() {
    body.replaceChildren();
    const state = admission.state;
    const heading = state === "paid_access_pending" ? "Your access is pending" : "This address is not active yet";
    body.append(el("section", { class: "panel" },
      el("h2", { text: heading }),
      el("p", { class: "lede", text: admission.guidance || "Your access is not active yet." })));
    body.hidden = false;
  }

  function startButton(label) {
    const button = el("button", { class: "primary", type: "button", text: label });
    button.addEventListener("click", async () => {
      button.disabled = true;
      button.textContent = "Starting…";
      try {
        const result = await api("/api/work", { method: "POST", body: { command: crypto.randomUUID() } });
        if (result.project) {
          window.location.assign("/work/" + result.project.id);
          return;
        }
        setStatus(status, result.guidance || "The project could not be started.", "blocked");
      } catch (error) {
        const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
        setStatus(status, ((error.payload && error.payload.message) || "The project could not be started.") + guidance,
          "error");
      } finally {
        button.disabled = false;
        button.textContent = label;
      }
    });
    return button;
  }

  function projectCard(project) {
    const started = formatDate(project.created_at);
    const open = el("a", { class: "button-link", href: "/work/" + project.id, text: "Open project" });

    const remove = el("button", { class: "danger", type: "button", text: "Delete" });
    remove.addEventListener("click", () => beginDelete(project, remove));

    return el("li", {},
      el("article", { class: "project-card" },
        el("div", {},
          el("h2", { text: "Project started " + started }),
          el("p", { class: "meta", text: "Stage: " + stageLabel(project.stage) + " · Footage: " +
            (project.has_source ? "attached" : "not attached yet") })),
        el("div", { class: "actions" }, open, remove)));
  }

  function renderWork(work) {
    body.replaceChildren();
    const allowances = el("div", { class: "allowances" },
      allowanceCard("Saved projects", work.project_allowance,
        work.project_allowance.limit === 1 ? "One saved project is included in this early access." : ""),
      allowanceCard("Final renders", work.master_allowance,
        work.master_allowance.limit === 1
          ? "One successful final render for the whole early access. Deleting a project does not free it."
          : ""));
    body.append(allowances);

    const section = el("section", { "aria-labelledby": "projects-heading" },
      el("h2", { id: "projects-heading", text: work.projects.length ? "Your projects" : "No saved projects yet" }));

    if (!work.projects.length) {
      const empty = el("div", { class: "empty" },
        el("p", { text: "A project keeps your footage, references and results together." }));
      if (work.project_allowance.allowed) {
        empty.append(startButton("Start a project"));
      } else {
        empty.append(el("p", { text: work.project_allowance.guidance || "This allowance has no room for a project." }));
      }
      section.append(empty);
    } else {
      if (work.project_allowance.allowed) {
        section.append(el("p", { class: "meta", text: "You can start another project on this allowance." }));
        section.append(startButton("Start a project"));
      }
      const list = el("ul", { class: "project-list" });
      for (const project of work.projects) list.append(projectCard(project));
      section.append(list);
    }
    body.append(section);
    body.hidden = false;
  }

  async function beginDelete(project, button) {
    trigger = button;
    button.disabled = true;
    clearStatus(dialogStatus);
    try {
      const preview = await api("/api/work/" + project.id + "/delete-preview", { method: "POST", body: {} });
      pending = { project, preview };
      dialogSubject.textContent = "Project started " + formatDate(project.created_at);
      dialogConsequence.textContent = preview.message;
      dialog.showModal();
    } catch (error) {
      const message = (error.payload && error.payload.message) || "The deletion preview could not be prepared.";
      setStatus(status, message, "error");
      button.disabled = false;
    }
  }

  dialogForm.addEventListener("submit", async (event) => {
    if (!pending || !event.submitter || event.submitter.value !== "confirm") return;
    event.preventDefault();
    confirmButton.disabled = true;
    setStatus(dialogStatus, "Deleting…", "muted");
    try {
      await api("/api/work/" + pending.preview.project_id + "/delete", {
        method: "POST",
        body: { contents: pending.preview.contents, token: pending.preview.token }
      });
      dialog.close("deleted");
      pending = null;
      await load("Project deleted. Your account render usage is unchanged.");
    } catch (error) {
      const message = (error.payload && error.payload.message) || "The project could not be deleted.";
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(dialogStatus, message + guidance, "error");
    } finally {
      confirmButton.disabled = false;
    }
  });

  dialog.addEventListener("close", () => {
    pending = null;
    if (trigger) { trigger.disabled = false; trigger.focus(); trigger = null; }
  });

  load();
}

/* ----------------------------------------------------------------- project */
function notifyReview(source, pending = false) {
  document.dispatchEvent(new CustomEvent("project-review-change", { detail: { source, pending } }));
}

function startProject() {
  const status = document.getElementById("project-status");
  const body = document.getElementById("project-body");
  const parts = window.location.pathname.split("/").filter(Boolean);
  const projectId = parts[parts.length - 1];

  async function load() {
    body.hidden = true;
    setStatus(status, "Loading this project…", "muted");
    try {
      const project = await api("/api/work/" + encodeURIComponent(projectId));
      document.getElementById("project-summary").textContent = "Started " + formatDate(project.created_at);
      document.getElementById("project-started").textContent = formatDate(project.created_at);
      document.getElementById("project-stage").textContent = stageLabel(project.stage);
      document.getElementById("project-source").textContent = project.has_source ? "Attached" : "Not attached yet";
      body.hidden = false;
      clearStatus(status);
      startSetup(projectId, project);
      startCutReview("/api/work/" + encodeURIComponent(projectId) + "/cut");
      startEditReview("/api/work/" + encodeURIComponent(projectId) + "/edit");
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      showInlineFailure(status, (error.payload && error.payload.message) || "This project could not be loaded.", () => load());
    }
  }

  load();
}

function startSetup(projectId, project) {
  const panel = document.getElementById("setup-panel");
  const styleFact = document.getElementById("project-style");
  const startedFact = document.getElementById("project-started");
  const stageFact = document.getElementById("project-stage");
  const sourceFact = document.getElementById("project-source");
  const sourceForm = document.getElementById("source-form");
  const sourceFile = document.getElementById("source-file");
  const sourceUpload = document.getElementById("source-upload");
  const sourceProgress = document.getElementById("source-progress");
  const sourceStatus = document.getElementById("source-status");
  const styleForm = document.getElementById("style-form");
  const styleChoice = document.getElementById("style-choice");
  const styleInstructions = document.getElementById("style-instructions");
  const stylePin = document.getElementById("style-pin");
  const styleStatus = document.getElementById("style-status");
  const pageStatus = document.getElementById("project-status");
  const endpoint = "/api/work/" + encodeURIComponent(projectId);
  let styles = [];
  let uploading = false;
  let pinning = false;

  function drawStyle(style) {
    styleFact.textContent = style ? style.id + " · v" + style.version : "Not pinned";
  }

  function drawVisibility(view) {
    panel.hidden = !!view.has_source && !!view.style;
    sourceForm.hidden = !!view.has_source;
    styleForm.hidden = !!view.style;
  }

  function draw(view) {
    startedFact.textContent = formatDate(view.created_at);
    stageFact.textContent = stageLabel(view.stage);
    sourceFact.textContent = view.has_source ? "Attached" : "Not attached yet";
    drawStyle(view.style || null);
    drawVisibility(view);
  }

  async function reloadFacts() {
    const view = await api(endpoint);
    draw(view);
    return view;
  }

  async function loadStyles() {
    styleChoice.disabled = true;
    stylePin.disabled = true;
    styleChoice.replaceChildren(el("option", { value: "", text: "Loading approved styles…" }));
    try {
      const catalog = await api("/api/styles");
      styles = (catalog && catalog.styles) || [];
      styleChoice.replaceChildren();
      if (!styles.length) {
        styleChoice.append(el("option", { value: "", text: "No approved styles available" }));
        setStatus(styleStatus, "No approved styles are available on this account yet. A style must be reviewed and approved before it can be pinned.", "muted");
        return;
      }
      for (const style of styles) {
        styleChoice.append(el("option", { value: style.id, text: style.name + " (v" + style.version + ")" }));
      }
      styleChoice.disabled = false;
      stylePin.disabled = false;
      clearStatus(styleStatus);
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      styles = [];
      styleChoice.replaceChildren(el("option", { value: "", text: "Styles could not be loaded" }));
      setStatus(styleStatus, (error.payload && error.payload.message) || "The style list could not be loaded. Reload this page to try again.", "error");
    }
  }

  sourceForm.addEventListener("submit", (event) => {
    event.preventDefault();
    if (uploading) return;
    const file = sourceFile.files && sourceFile.files[0];
    if (!file) {
      setStatus(sourceStatus, "Choose one footage file first.", "error");
      sourceFile.focus();
      return;
    }
    uploading = true;
    sourceUpload.disabled = true;
    sourceProgress.hidden = false;
    sourceProgress.value = 0;
    setStatus(sourceStatus, "Uploading " + (file.name || "footage") + " (" + formatSize(file.size) + ")…", "muted");
    const xhr = new XMLHttpRequest();
    xhr.open("POST", endpoint + "/source");
    xhr.upload.onprogress = (progress) => {
      if (!progress.lengthComputable) return;
      sourceProgress.value = Math.round((progress.loaded / progress.total) * 100);
    };
    xhr.onload = async () => {
      uploading = false;
      sourceUpload.disabled = false;
      sourceProgress.hidden = true;
      let payload = null;
      try { payload = JSON.parse(xhr.responseText); } catch (error) { payload = null; }
      if (xhr.status >= 200 && xhr.status < 300) {
        sourceForm.hidden = true;
        notifyReview("setup");
        try {
          const view = await reloadFacts();
          setStatus(pageStatus, view.style
            ? "Footage attached. Generate the initial cut when you are ready."
            : "Footage attached. Pin a style to start the cut.", "ok");
        } catch (error) {
          if (error.status === 401) { toSignIn(); return; }
          setStatus(pageStatus, "Footage attached. Reload this page to see the current state.", "muted");
        }
        return;
      }
      if (xhr.status === 401) { toSignIn(); return; }
      const message = (payload && payload.message) || "The footage could not be uploaded.";
      const guidance = payload && payload.guidance ? " " + payload.guidance : "";
      setStatus(sourceStatus, message + guidance, "error");
    };
    xhr.onerror = () => {
      uploading = false;
      sourceUpload.disabled = false;
      sourceProgress.hidden = true;
      setStatus(sourceStatus, "The footage could not be uploaded. Check your connection and try again.", "error");
    };
    xhr.send(file);
  });

  styleForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (pinning) return;
    const chosen = styles.find((style) => style.id === styleChoice.value);
    if (!chosen) {
      setStatus(styleStatus, "Choose an approved style first.", "error");
      styleChoice.focus();
      return;
    }
    pinning = true;
    stylePin.disabled = true;
    setStatus(styleStatus, "Pinning " + chosen.name + "…", "muted");
    const body = { style_id: chosen.id, version: chosen.version };
    const instructions = styleInstructions.value.trim();
    if (instructions) body.instructions = instructions;
    try {
      const result = await api(endpoint + "/style", { method: "POST", body });
      if (result.project) draw(result.project);
      else styleForm.hidden = true;
      notifyReview("setup");
      setStatus(pageStatus, "Style pinned: " + chosen.name + " (v" + chosen.version + ").", "ok");
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || "The style could not be pinned.";
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(styleStatus, message + guidance, "error");
    } finally {
      pinning = false;
      stylePin.disabled = false;
    }
  });

  drawStyle(project.style || null);
  drawVisibility(project);
  loadStyles();
}

function startCutReview(endpoint) {
  const panel = document.getElementById("cut-panel");
  const status = document.getElementById("cut-status");
  const start = document.getElementById("cut-start");
  const review = document.getElementById("cut-review");
  const version = document.getElementById("cut-version");
  const replacement = document.getElementById("cut-replacement");
  const video = document.getElementById("cut-video");
  const playbackError = document.getElementById("cut-playback-error");
  const refreshPlayback = document.getElementById("cut-refresh-playback");
  const transcript = document.getElementById("cut-transcript");
  const form = document.getElementById("cut-correction");
  const note = document.getElementById("cut-note");
  const send = document.getElementById("cut-send");
  const approve = document.getElementById("cut-approve");
  const approvalStatus = document.getElementById("cut-approval-status");
  let visibleRevision = null;
  let submittedCorrection = null;
  let timer;
  let generation = 0;
  let submitting = false;
  let lastFailure = null;

  let lastState = null;

  function timecode(seconds) {
    const whole = Math.floor(seconds);
    return String(Math.floor(whole / 60)).padStart(2, "0") + ":" + String(whole % 60).padStart(2, "0");
  }

  // Announce a live-region change only when the visible text actually changes.
  function live(node, message, kind) {
    if (!node) return;
    node.hidden = false;
    if (node.textContent !== message) node.textContent = message;
    if (kind) node.dataset.kind = kind;
    else delete node.dataset.kind;
  }

  function failure(message, retry) {
    if (lastFailure === message) return;
    lastFailure = message;
    showInlineFailure(status, message, retry);
  }

  function lockCorrections(locked) {
    send.disabled = locked;
    note.readOnly = locked;
    for (const button of transcript.querySelectorAll("[data-cut-restore]")) button.disabled = locked;
  }

  function draw(draft, reloadPlayback) {
    const changed = visibleRevision !== draft.id;
    if (!changed && !reloadPlayback) return;
    playbackError.hidden = true;
    refreshPlayback.hidden = true;
    const resource = endpoint + "/" + encodeURIComponent(draft.id);
    const grant = "?playback=" + encodeURIComponent(draft.playback);
    const track = el("track", { kind: "captions", srclang: "mul",
      label: "Original speech (English / Indonesian)", src: resource + "/captions" + grant });
    track.addEventListener("error", () => {
      if (video.contains(track)) showPlaybackError();
    });
    video.replaceChildren(track);
    video.src = resource + "/video" + grant;
    if (!changed) return;
    // Only clear text the creator actually submitted and that was applied.
    if (submittedCorrection && submittedCorrection.revision === visibleRevision
        && submittedCorrection.text === note.value) note.value = "";
    submittedCorrection = null;
    if (visibleRevision) live(replacement, "This draft replaces " + visibleRevision.slice(0, 8)
      + ". Review the new cut; approval does not carry over.", "muted");
    else { replacement.hidden = true; replacement.textContent = ""; }
    visibleRevision = draft.id;
    const lines = document.createDocumentFragment();
    function restore(label) {
      const button = el("button", { type: "button", class: "secondary", text: label,
        "data-cut-restore": "" });
      button.addEventListener("click", () => {
        if (!button.disabled && visibleRevision === draft.id && !submitting) {
          submit("corrections", { revision: draft.id, text: label });
        }
      });
      return button;
    }
    let line = el("p");
    let hasTime = false;
    let removal = null;
    for (const [i, token] of draft.tokens.entries()) {
      if (token.kind === "removed") {
        if (removal !== token.removal) {
          line.append(el("span", { text: "Removal " + token.removal + " · source " + timecode(token.source_time) + " " }));
          if (token.removal) line.append(restore("Restore removal " + token.removal), " ");
          removal = token.removal;
        }
        line.append(el("span", {}, "[Removed: ", el("del", { text: token.text }), "] "));
      }
      else if (token.kind === "pause") {
        line.append(el("span", { text: "[Pause " + token.pause + " · trimmed: " + token.seconds + " s] " }),
          restore("Restore pause " + token.pause), " ");
      }
      else {
        if (!hasTime) {
          const at = timecode(token.time);
          const seek = el("button", { type: "button", class: "secondary", text: at,
            "aria-label": "Seek draft to " + at });
          seek.addEventListener("click", () => { video.currentTime = token.time; });
          line.append(seek, " ");
          hasTime = true;
        }
        line.append(document.createTextNode(token.text + " "));
      }
      if (i % 32 === 31) {
        lines.append(line);
        line = el("p");
        hasTime = false;
        removal = null;
      }
    }
    if (line.hasChildNodes()) lines.append(line);
    transcript.replaceChildren(lines);
    review.hidden = false;
  }

  async function refresh(requestError, reloadPlayback = false, notice = null) {
    clearTimeout(timer);
    const request = ++generation;
    approve.disabled = true;
    lockCorrections(true);
    try {
      const result = await api(endpoint);
      if (request !== generation) return;
      const busy = result.state === "queued" || result.state === "running";
      document.getElementById("project-stage").textContent = stageLabel(result.stage);
      start.hidden = !result.can_start || busy;
      start.disabled = false;
      start.textContent = result.state === "failed" ? "Retry initial cut" : "Generate cut";
      if (result.review) draw(result.review, reloadPlayback);
      if (result.state === "failed" || result.state === "no_change") submittedCorrection = null;
      const reviewable = result.stage === "cut_review" && !!result.review && !busy;
      const approved = reviewable && !!result.review.approval;
      lockCorrections(busy || !result.can_correct);
      approve.disabled = busy || result.edit_in_progress || !reviewable || approved;
      live(version, (busy ? "Previous draft" : result.state === "failed" ? "Last confirmed draft"
        : reviewable ? "Current draft" : "Saved draft") + " · " + (result.review
        ? result.review.id.slice(0, 8) : "—"));
      live(approvalStatus, !result.review ? "" : result.can_correct && result.stage !== "cut_review"
        ? "Corrections remain available. A changed cut needs regenerated styling."
        : busy ? "Previous draft · approval and styling are paused while the correction is pending."
        : result.edit_in_progress ? "Corrections are paused while styling replacement is pending."
        : !reviewable ? "Cut review is no longer active."
        : approved ? "Approved cut · " + result.review.id.slice(0, 8)
          + ". Approval does not start styling."
        : "This draft is not approved.");
      lastFailure = null;
      if (requestError) live(status, requestError, "error");
      else if (busy) {
        live(status, notice || (result.review
          ? "Correction queued or processing. The previous preview is still available."
          : "Preparing your draft. You can leave and return to this project."), "muted");
      } else if (result.state === "no_change") {
        live(status, "The request did not change the cut. Your current draft is unchanged.", "muted");
      } else if (result.error) {
        live(status, result.error + (result.review
          ? " The draft is unchanged. Review it or retry the correction." : ""), "error");
      } else if (result.review) {
        live(status, approved ? "Approval saved for this draft." : "Draft ready to review.", "muted");
      } else {
        live(status, result.can_start ? "Ready to generate the first draft."
          : "Attach one source video and pin a style to start.", "muted");
      }
      if (busy) timer = setTimeout(() => refresh(), 2000);
      const state = JSON.stringify([result.stage, result.state, result.review && result.review.id,
        result.review && result.review.approval, result.edit_in_progress]);
      const changed = lastState !== null && lastState !== state;
      lastState = state;
      if (changed) notifyReview("cut");
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      start.disabled = true;
      approve.disabled = true;
      lockCorrections(true);
      if (error.status === 404) {
        review.hidden = true;
        video.removeAttribute("src");
        video.replaceChildren();
        video.load();
        transcript.replaceChildren();
        replacement.hidden = true;
        start.hidden = true;
        approvalStatus.textContent = "";
        live(status, "This cut is not available.", "error");
        return;
      }
      if (visibleRevision) {
        live(version, "Last loaded draft · " + visibleRevision.slice(0, 8));
        live(approvalStatus, "Current draft and approval status are unconfirmed. Retry to check.");
      }
      failure("The cut status could not be loaded.", () => refresh());
    }
  }

  async function submit(action, body, typed = false) {
    if (submitting) return;
    submitting = true;
    clearTimeout(timer);
    const request = ++generation;
    start.disabled = true;
    approve.disabled = true;
    lockCorrections(true);
    notifyReview("cut", true);
    try {
      const result = await api(endpoint + "/" + action, { method: "POST", body });
      if (request !== generation) return;
      if (typed) submittedCorrection = body;
      await refresh(null, false, result.outcome === "replayed" ? "This request is already queued or processing." : null);
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      await refresh(error.code === "stale_revision"
        ? "The draft changed before your request could be saved. Review the current draft before trying again."
        : error.message);
    } finally {
      submitting = false;
      notifyReview("cut");
    }
  }

  function showPlaybackError() {
    playbackError.hidden = false;
    refreshPlayback.hidden = false;
  }
  video.addEventListener("error", () => { if (video.error && video.hasAttribute("src")) showPlaybackError(); });
  refreshPlayback.addEventListener("click", () => { if (!submitting) refresh(null, true); });
  start.addEventListener("click", () => submit("start", {}));
  approve.addEventListener("click", () => {
    if (!approve.disabled && visibleRevision) submit("approve", { revision: visibleRevision });
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (!send.disabled && visibleRevision) {
      submit("corrections", { revision: visibleRevision, text: note.value }, true);
    }
  });
  document.addEventListener("project-review-change", event => {
    if (event.detail.source === "cut" || submitting) return;
    if (event.detail.pending) {
      ++generation;
      clearTimeout(timer);
      start.disabled = true;
      approve.disabled = true;
      lockCorrections(true);
      live(approvalStatus, "Checking current cut and edit status…");
    } else refresh();
  });
  window.addEventListener("focus", () => { if (!submitting) refresh(); });
  panel.hidden = false;
  refresh();
}

/* ------------------------------------------------------------ edit preview */
function startEditReview(endpoint) {
  const learning = startLearningReview(endpoint.replace(/\/edit$/, "/learning"));
  const panel = document.getElementById("edit-panel");
  const status = document.getElementById("edit-status");
  const header = document.getElementById("edit-stage-header");
  const start = document.getElementById("edit-start");
  const review = document.getElementById("edit-review");
  const version = document.getElementById("edit-version");
  const replacement = document.getElementById("edit-replacement");
  const video = document.getElementById("edit-video");
  const playbackError = document.getElementById("edit-playback-error");
  const refreshPlayback = document.getElementById("edit-refresh-playback");
  const result = document.getElementById("edit-result");
  const cutRevision = document.getElementById("edit-cut-revision");
  const styleVersion = document.getElementById("edit-style-version");
  const styleId = document.getElementById("edit-style-id");
  const approve = document.getElementById("edit-approve");
  const approvalStatus = document.getElementById("edit-approval-status");
  const behavior = document.getElementById("edit-behavior");
  const provenance = document.getElementById("edit-provenance");
  const turns = document.getElementById("edit-turns");
  const form = document.getElementById("edit-revision");
  const note = document.getElementById("edit-note");
  const consent = document.getElementById("edit-consent");
  const clarification = document.getElementById("edit-clarification");
  const send = document.getElementById("edit-send");
  const interpreter = document.getElementById("edit-interpreter-detail");
  let visibleRevision = null;
  let timer;
  let generation = 0;
  let submitting = false;
  let revisionSubmitting = false;
  let interpreterAvailable = false;
  let renderedTurns = "";
  let lastFailure = null;
  let statusConfirmed = false;
  let lastState = null;

  function lockRevision(locked) {
    send.disabled = locked || !statusConfirmed || !form.dataset.ready || !interpreterAvailable
      || !visibleRevision || !consent.checked;
    note.readOnly = locked;
    consent.disabled = locked;
  }

  // Turns are the creator's own words and the named reply. Build nodes from text, never markup.
  function drawTurns(list) {
    const key = JSON.stringify(list || []);
    if (key === renderedTurns) return;
    renderedTurns = key;
    turns.replaceChildren();
    for (const turn of list || []) {
      const item = document.createElement("li");
      const asked = document.createElement("p");
      asked.className = "turn-request";
      asked.textContent = "You: " + turn.request;
      const answered = document.createElement("p");
      answered.className = "turn-reply";
      const label = { revision: "Accepted", clarification: "Question", decline: "Declined",
        no_change: "No change" }[turn.kind] || turn.kind;
      answered.textContent = label + " · " + turn.message + " · " + short(turn.parent);
      item.append(asked, answered);
      turns.appendChild(item);
    }
    turns.hidden = !(list && list.length);
  }

  function short(id) { return id ? id.slice(0, 8) : "—"; }

  // Announce a live-region change only when the text really changes: no repeated chatter on poll.
  function live(node, message, kind) {
    if (!node) return;
    node.hidden = false;
    if (node.textContent !== message) node.textContent = message;
    if (kind) node.dataset.kind = kind;
    else delete node.dataset.kind;
  }

  function failure(message, retry) {
    if (lastFailure === message) return;
    lastFailure = message;
    showInlineFailure(status, message, retry);
  }

  function draw(preview, reloadPlayback) {
    const changed = visibleRevision !== preview.id;
    if (!changed && !reloadPlayback) return;
    playbackError.hidden = true;
    refreshPlayback.hidden = true;
    const resource = endpoint + "/" + encodeURIComponent(preview.id) + "/video";
    const grant = "?playback=" + encodeURIComponent(preview.playback);
    video.src = resource + grant;
    if (!changed) return;
    if (visibleRevision) {
      live(replacement, "This edit preview replaces " + short(visibleRevision)
        + ". Review the new version; approval does not carry over.", "muted");
    } else {
      replacement.hidden = true;
      replacement.textContent = "";
    }
    visibleRevision = preview.id;
    result.textContent = preview.id;
    cutRevision.textContent = preview.cut_revision;
    styleId.textContent = preview.style_id;
    styleVersion.textContent = preview.style_version;
    const p = preview.provenance || {};
    behavior.textContent = (preview.captions || "Captions from the selected style.")
      + " " + (preview.cards || "") + " " + (preview.zooms || "")
      + " Sound effects: " + (preview.sfx || "—") + ". Music: " + (preview.music || "—")
      + ". Framing: " + (preview.aspect || "9:16") + ".";
    provenance.textContent = [p.engine_commit, p.style_id, p.style_version, p.cut_revision,
      p.guidance_digest, p.instructions_digest].filter(Boolean)
      .map((value, i) => (i % 2 === 0 ? "" : " ") + String(value).slice(0, 12)).join(" · ");
    review.hidden = false;
  }

  async function refresh(requestError, reloadPlayback = false, notice = null) {
    clearTimeout(timer);
    const request = ++generation;
    learning.invalidate();
    start.disabled = true;
    approve.disabled = true;
    statusConfirmed = false;
    lockRevision(true);
    try {
      const data = await api(endpoint);
      if (request !== generation) return;
      const busy = data.state === "queued" || data.state === "running";
      statusConfirmed = true;
      document.getElementById("project-stage").textContent = stageLabel(data.stage);
      start.hidden = !data.can_start || busy;
      start.disabled = false;
      start.textContent = data.state === "failed" ? "Retry styling" : "Start styling";
      if (data.review) draw(data.review, reloadPlayback);
      approve.disabled = !data.can_approve || !data.review || data.review.id !== visibleRevision;
       live(approvalStatus, !data.review ? "" : data.approval_blocker
        ? data.approval_message || "Reload the current preview before approving."
        : data.approval_usable ? "Approved edit · " + data.review.id
          + ". Learning reviews the applied changes; your saved style is unchanged."
        : "This edit is not approved. Review this exact revision before approving.");
      drawTurns(data.conversation);
      form.dataset.ready = data.can_revise ? "1" : "";
      interpreterAvailable = !!(data.interpreter && data.interpreter.available);
      if (interpreter) {
        interpreter.textContent = data.interpreter && data.interpreter.available
          ? "Change requests are interpreted by the configured " + data.interpreter.name
            + " service, and only after you consent to send your words. The service can ask a "
            + "question or decline instead of changing the preview."
          : "No interpreter is configured for this workspace. Your words are never sent anywhere "
            + "and change requests are not available.";
      }
      lockRevision(revisionSubmitting);
      learning.confirm(data);
      const identity = data.review
        ? " · result " + data.review.id + " · cut " + data.review.cut_revision
          + " · style " + data.review.style_id + " · version " + data.review.style_version
        : "";
      const label = busy ? "Previous preview" : data.review && data.review.stale
        ? "Stale edit preview" : data.review ? "Edit preview" : "No preview yet";
      live(header, stageLabel(data.stage) + " · " + label + identity);
      live(version, (busy ? "Previous preview" : data.state === "failed" ? "Last confirmed preview"
        : data.review && data.review.stale ? "Stale edit preview"
          : data.review ? "Edit preview" : "No preview")
        + " · " + (data.review ? short(data.review.id) : "—"));
      lastFailure = null;
      if (requestError) live(status, requestError, "error");
      else if (busy) {
        live(status, notice || (data.review
          ? "Styling is processing. The previous preview is still available."
          : "Preparing your edit preview. You can leave and return to this project."), "muted");
      } else if (data.error) {
        live(status, data.error + (data.review
          ? " The previous preview is unchanged. You can retry." : ""), "error");
       } else if (data.review && data.review.stale && data.stale_reason === "style") {
         live(status, "This preview uses an older style input. Reload saved styles and select the current style before styling again.",
           "error");
       } else if (data.review && data.review.stale) {
         live(status, "This preview was made from an older cut. Review the current cut and start styling again.",
          "error");
      } else if (data.review) {
        live(status, "Edit preview ready for review. It is not an approved master.", "muted");
      } else {
        live(status, data.can_start ? "Ready to style the approved cut."
          : "Approve the current cut and select a named style before styling.", "muted");
      }
      if (busy) timer = setTimeout(() => refresh(), 2000);
      const state = JSON.stringify([data.stage, data.state, data.review && data.review.id,
        data.approval_blocker, data.approval_usable]);
      const changed = lastState !== null && lastState !== state;
      lastState = state;
      if (changed) notifyReview("edit");
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      start.disabled = true;
      approve.disabled = true;
      statusConfirmed = false;
      lockRevision(true);
      live(approvalStatus, "Current preview and approval status are unconfirmed. Retry to check.");
      if (error.status === 404) {
        learning.hide();
        review.hidden = true;
        video.removeAttribute("src");
        video.replaceChildren();
        video.load();
        replacement.hidden = true;
        start.hidden = true;
        form.dataset.ready = "";
        interpreterAvailable = false;
        lockRevision(false);
        clarification.hidden = true;
        clarification.textContent = "";
        turns.replaceChildren();
        turns.hidden = true;
        renderedTurns = "";
        live(status, "This edit preview is not available.", "error");
        return;
      }
      if (visibleRevision) live(version, "Last loaded preview · " + short(visibleRevision));
      failure("The edit preview status could not be loaded.", () => refresh());
    }
  }

  async function submit() {
    if (submitting) return;
    submitting = true;
    clearTimeout(timer);
    const request = ++generation;
    start.disabled = true;
    approve.disabled = true;
    statusConfirmed = false;
    learning.invalidate();
    lockRevision(true);
    notifyReview("edit", true);
    try {
      const cut = await api(endpoint.replace(/\/edit$/, "/cut"));
      const revision = cut.review && cut.review.id;
      if (!revision) throw new Error("The approved cut is not available.");
      const result = await api(endpoint + "/start", { method: "POST", body: { revision } });
      if (request !== generation) return;
      await refresh(null, false, result.outcome === "replayed"
        ? "This styling request is already queued or processing." : null);
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      await refresh((error.payload && error.payload.message)
        ? error.payload.message + ((error.payload.guidance && " " + error.payload.guidance) || "")
        : error.message);
    } finally {
      submitting = false;
      notifyReview("edit");
    }
  }

  async function submitRevision() {
    if (revisionSubmitting || !visibleRevision || send.disabled) return;
    if (!consent.checked) {
      live(clarification, "Turn on consent before sending your words for interpretation. Nothing was sent.", "error");
      note.setAttribute("aria-invalid", "true");
      return;
    }
    revisionSubmitting = true;
    learning.invalidate();
    approve.disabled = true;
    notifyReview("edit", true);
    const typed = note.value;
    lockRevision(true);
    clearTimeout(timer);
    const request = ++generation;
    let accepted = false;
    try {
      const answer = await api(endpoint + "/revise", {
        method: "POST", body: { revision: visibleRevision, text: typed, consent: true } });
      if (request !== generation) return;
      accepted = true;
      note.value = "";
      note.removeAttribute("aria-invalid");
      live(clarification, "Change request accepted. The current preview stays available until the new one is ready.", "muted");
      await refresh(null, false, answer.outcome === "replayed"
        ? "This change request is already queued or processing." : null);
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      if (error.payload) {
        live(clarification, (error.payload.message || "That change could not be applied.")
          + ((error.payload.guidance && " " + error.payload.guidance) || ""), "error");
      } else {
        live(clarification, "The change could not be submitted. Your unsent request is still here; try again.", "error");
      }
      note.setAttribute("aria-invalid", "true");
      await refresh();
    } finally {
      revisionSubmitting = false;
      if (!accepted) note.value = typed;
      lockRevision(false);
      notifyReview("edit");
    }
  }

  async function approveEdit() {
    if (submitting || revisionSubmitting || approve.disabled || !statusConfirmed || !visibleRevision) return;
    submitting = true;
    learning.invalidate();
    const revision = visibleRevision;
    const request = ++generation;
    clearTimeout(timer);
    approve.disabled = true;
    lockRevision(true);
    notifyReview("edit", true);
    try {
      await api(endpoint + "/approve", { method: "POST", body: { revision } });
      if (request !== generation) return;
      await refresh();
    } catch (error) {
      if (request !== generation) return;
      if (error.status === 401) { toSignIn(); return; }
      await refresh(error.message);
    } finally {
      submitting = false;
      notifyReview("edit");
    }
  }

  function showPlaybackError() {
    playbackError.hidden = false;
    refreshPlayback.hidden = false;
  }
  video.addEventListener("error", () => { if (video.error && video.hasAttribute("src")) showPlaybackError(); });
  refreshPlayback.addEventListener("click", () => {
    if (!submitting && !revisionSubmitting) refresh(null, true);
  });
  start.addEventListener("click", submit);
  approve.addEventListener("click", approveEdit);
  form.addEventListener("submit", event => { event.preventDefault(); submitRevision(); });
  consent.addEventListener("change", () => lockRevision(revisionSubmitting));
  note.addEventListener("input", () => note.removeAttribute("aria-invalid"));
  document.addEventListener("project-review-change", event => {
    if (event.detail.source === "edit" || submitting || revisionSubmitting) return;
    if (event.detail.pending) {
      ++generation;
      clearTimeout(timer);
      statusConfirmed = false;
      learning.invalidate();
      start.disabled = true;
      approve.disabled = true;
      lockRevision(true);
      live(approvalStatus, "Checking current cut and edit status…");
    } else refresh();
  });
  window.addEventListener("focus", () => { if (!submitting && !revisionSubmitting) refresh(); });
  panel.hidden = false;
  refresh();
}

function startLearningReview(endpoint) {
  const panel = document.getElementById("learning-panel");
  const status = document.getElementById("learning-status");
  const identity = document.getElementById("learning-identity");
  const conflict = document.getElementById("learning-conflict");
  const details = document.getElementById("learning-details");
  const candidates = document.getElementById("learning-candidates");
  const exclusions = document.getElementById("learning-exclusions");
  const changes = document.getElementById("learning-changes");
  const retry = document.getElementById("learning-retry");
  const refresh = document.getElementById("learning-refresh");
  const proceed = document.getElementById("learning-continue");
  let generation = 0, source = null, current = null, submitting = false, confirmed = false, timer;
  let pendingContinue = null;
  const dismissed = new Set();

  function key(data) { return endpoint + ":" + data.analysis_id; }
  function continued(data) {
    try { return dismissed.has(key(data)) || sessionStorage.getItem(key(data)) === "continued"; }
    catch (_) { return dismissed.has(key(data)); }
  }
  function announce(text) {
    if (status.textContent !== text) status.textContent = text;
  }
  function clearResult() {
    details.hidden = true;
    candidates.replaceChildren(); exclusions.replaceChildren(); changes.replaceChildren();
    identity.replaceChildren();
    conflict.hidden = true; conflict.textContent = "";
    panel.removeAttribute("data-analysis");
    panel.removeAttribute("data-proposal");
    panel.removeAttribute("data-state");
  }
  function controls() {
    const canStart = current && current.state === "idle" && current.approval_id;
    retry.disabled = submitting || !confirmed || !source || !current || !(current.can_retry || canStart)
      || current.revision !== source.revision || current.approval_id !== source.approval
      || ["queued", "running"].includes(current.state) || continued(current);
    retry.textContent = canStart ? "Start learning" : "Retry learning";
    refresh.disabled = submitting || !source;
  }
  function invalidate() {
    ++generation; clearTimeout(timer); source = null; confirmed = false; current = null;
    clearResult(); controls();
    panel.dataset.state = "unconfirmed";
    panel.dataset.proposal = "";
    if (!panel.hidden) announce("Current edit approval is unconfirmed. Refresh the edit to check.");
  }
  function list(node, rows, empty) {
    node.replaceChildren();
    if (!rows.length) node.append(el("li", { text: empty }));
    for (const row of rows) {
      node.append(el("li", {}, el("p", { text: row.summary }),
        el("p", { class: "meta", text: "Applied in edit: " + row.evidence.map(id => id.slice(0, 8)).join(", ") })));
    }
  }
  function draw(data) {
    clearResult();
    const style = data.style || {};
    const facts = [["Edit revision", data.revision], ["Cut revision", data.cut_revision],
      ["Named style", style.name || "Name unavailable"], ["Base version", style.base_version],
      ["Current version", style.current_version || "Unavailable"]];
    for (const [label, value] of facts) identity.append(el("div", {}, el("dt", { text: label }), el("dd", { text: value || "—" })));
    panel.dataset.analysis = data.analysis_id || "";
    panel.dataset.proposal = data.proposal_id || "";
    panel.dataset.state = data.state;
    refresh.hidden = true;
    if (continued(data)) {
      announce("Continued without saving. Your saved style is unchanged.");
      return;
    }
    if (data.state === "queued" || data.state === "running") {
      announce("Checking the applied changes for reusable preferences… Nothing has been saved.");
    } else if (data.state === "ready" && data.result) {
      announce(data.result.summary);
      details.hidden = false;
      list(candidates, data.result.candidates, "No reusable changes.");
      list(exclusions, data.result.exclusions, "No video-specific exclusions.");
      changes.replaceChildren();
      for (const change of data.result.changes) changes.append(el("li", {
        text: ({captions: "Captions", visuals: "Visuals", music: "Music", sound: "Sound effects"}[change.target]
          || "Change") + " · " + change.action.replaceAll("_", " ") + " · " + change.revision.slice(0, 8) }));
      if (!data.result.changes.length) changes.append(el("li", { text: "No applied corrections." }));
      if (data.conflict) {
        conflict.hidden = false;
        conflict.textContent = "This style has a newer approved version. These suggestions use the displayed base version. A new review is required; nothing was saved.";
      }
    } else {
      announce(data.message || (data.state === "idle" ? "This edit was approved before learning was available. Approve it again to start learning."
        : "This learning review is no longer current. Review the current edit before retrying."));
    }
  }
  async function load() {
    if (!source) return;
    const expected = { ...source }, request = ++generation;
    clearTimeout(timer); confirmed = false; controls();
    try {
      const data = await api(endpoint);
      if (request !== generation || !source || source.revision !== expected.revision
        || source.approval !== expected.approval) return;
      current = data;
      confirmed = data.revision === expected.revision && data.approval_id === expected.approval;
      if (!confirmed) {
        clearResult();
        announce(data.state === "idle" && data.revision === expected.revision && !data.approval_id
          ? "This edit is not approved yet. Approve it to start learning."
          : "This learning review does not match the approved edit. Refresh the edit to check.");
        return;
      }
      if (pendingContinue === JSON.stringify(source) && data.analysis_id) {
        dismissed.add(key(data));
        try { sessionStorage.setItem(key(data), "continued"); } catch (_) { /* Optional browser memory. */ }
        pendingContinue = null;
      }
      draw(data);
      if (["queued", "running"].includes(data.state)) timer = setTimeout(load, 1000);
    } catch (error) {
      if (request !== generation) return;
      confirmed = false; current = null; clearResult();
      if (error.status === 401) { toSignIn(); return; }
      if (error.status === 404) { hide(); return; }
      announce("Learning could not be confirmed. Refresh to check, or continue without saving.");
      refresh.hidden = false;
    } finally { controls(); }
  }
  function confirm(data) {
    if (!data.review || !data.approval_usable || data.approval_blocker || data.review.stale) {
      invalidate(); panel.hidden = true; return;
    }
    source = { revision: data.review.id, approval: data.review.approval.id };
    panel.hidden = false;
    load();
  }
  retry.addEventListener("click", async () => {
    if (retry.disabled || !source || !current) return;
    const expected = { ...source }, analysis = current.analysis_id, request = ++generation;
    submitting = true; confirmed = false; clearTimeout(timer); clearResult(); controls();
    announce("Checking the applied changes again…");
    try {
      if (current.state === "idle") {
        await api(endpoint + "/request", { method: "POST", body: { revision: expected.revision } });
      } else {
        await api(endpoint + "/retry", { method: "POST", body: { revision: expected.revision, analysis_id: analysis } });
      }
      if (request !== generation || !source || source.revision !== expected.revision) return;
      await load();
    } catch (error) {
      if (request !== generation) return;
      announce(error.message || "Learning could not be restarted. Refresh to check.");
      refresh.hidden = false;
    } finally { submitting = false; controls(); }
  });
  refresh.addEventListener("click", load);
  proceed.addEventListener("click", () => {
    if (current && current.analysis_id) {
      dismissed.add(key(current));
      try { sessionStorage.setItem(key(current), "continued"); } catch (_) { /* Optional browser memory. */ }
    } else if (source) pendingContinue = JSON.stringify(source);
    clearResult(); controls();
    announce("Continued without saving. Your saved style is unchanged.");
    document.getElementById("learning-title").focus();
  });
  function hide() {
    invalidate();
    panel.hidden = true;
    status.textContent = "";
  }
  return { invalidate, confirm, hide };
}

/* -------------------------------------------------------------- references */
function startReferences() {
  const status = document.getElementById("references-status");
  const grid = document.getElementById("reference-grid");
  const coveragePanel = document.getElementById("coverage-panel");
  const coverageRows = document.getElementById("coverage-rows");
  const coverageNote = document.getElementById("coverage-note");
  const fileInput = document.getElementById("reference-files");
  const selectionStatus = document.getElementById("selection-status");
  const selectionList = document.getElementById("selection-list");
  const traits = document.getElementById("trait-instructions");
  const traitsStatus = document.getElementById("traits-status");
  const captionsTrait = document.getElementById("reference-captions");
  const pacingTrait = document.getElementById("reference-pacing");
  const analyze = document.getElementById("reference-analyze");
  const progress = document.getElementById("reference-progress");
  const draftStatus = document.getElementById("draft-status");
  const review = document.getElementById("draft-review");
  const captionsOut = document.getElementById("draft-captions");
  const pacingOut = document.getElementById("draft-pacing");
  const coverageOut = document.getElementById("draft-coverage");
  const approve = document.getElementById("draft-approve");
  const styleName = document.getElementById("style-name");
  const save = document.getElementById("draft-save");
  const savedStatus = document.getElementById("draft-saved");
  const POLL_MS = 3000;
  const POLL_LIMIT_MS = 10 * 60 * 1000; // 600000 ms: stop checking after ten minutes.
  let limits = { minimum: 3, maximum: 6 };
  let chosen = [];
  let draftId = null;
  let draft = null;
  let analyzingCount = 0;
  let pollTimer = null;
  let pollStarted = 0;
  let generation = 0;
  let analyzing = false;
  let approving = false;
  let saving = false;
  let savedStyle = null;

  function selectedTraits() {
    const list = [];
    if (captionsTrait.checked) list.push("captions");
    if (pacingTrait.checked) list.push("pacing");
    return list;
  }

  function withinLimits() {
    return chosen.length >= limits.minimum && chosen.length <= limits.maximum;
  }

  function updateAnalyze() {
    analyze.disabled = analyzing || !withinLimits() || selectedTraits().length === 0;
  }

  function renderCoverage() {
    const count = chosen.length;
    const within = withinLimits();
    const checked = selectedTraits();
    const traitsWritten = traits.value.trim().length > 0;
    const ready = within && checked.length > 0 && traitsWritten;
    const outcome = draft ? draft.outcome : null;
    const analysis = analyzing ? ["Running", "In progress"]
      : outcome === "complete" ? ["Complete", "Done"]
        : outcome === "partial" ? ["Partial", "Review"]
          : outcome === "failed" || outcome === "denied" ? ["Failed", "Blocked"]
            : ready ? ["Ready", "Ready"] : ["Not started", "Not started"];
    const proposal = savedStyle ? ["Saved as " + savedStyle.name, "Done"]
      : draft && draft.approved ? ["Approved, not saved", "Ready to save"]
        : outcome === "complete" || outcome === "partial" ? ["Awaiting review", "Review"]
          : outcome === "failed" || outcome === "denied" ? ["No proposal", "Blocked"]
            : ["Not started", "Not started"];
    const rows = [
      ["Reference videos chosen", count ? `${count} of ${limits.minimum}–${limits.maximum}` : "None yet",
        count ? (within ? "Ready" : "Not within the limit") : "Not started"],
      ["Traits checked", checked.length ? checked.join(" and ") : "None",
        checked.length ? "Ready" : "Not started"],
      ["Trait instructions", traitsWritten ? "Written" : "Empty",
        traitsWritten ? "Ready" : "Not started"],
      ["Analysis", analysis[0], analysis[1]],
      ["Style proposal", proposal[0], proposal[1]]
    ];
    coverageRows.replaceChildren();
    for (const [step, actual, state] of rows) {
      coverageRows.append(el("tr", {},
        el("th", { scope: "row", text: step }),
        el("td", { text: actual }),
        el("td", { text: state })));
    }
    coverageNote.textContent = savedStyle
      ? "The style is saved and ready to use when you set up a project."
      : draft && draft.approved
        ? "The proposal is approved. Name the style and save it to reuse it."
        : outcome === "complete" || outcome === "partial"
          ? "Review the proposal below. Approving is separate from saving."
          : analyzing
            ? "Uploads finish first; analysis can take a few minutes."
            : ready
              ? "Ready to analyze. Uploaded references are stored privately on this server."
              : "Choose 3–6 references, at least one trait, and describe what the style should take from them.";
  }

  fileInput.addEventListener("change", () => {
    chosen = Array.from(fileInput.files || []);
    updateAnalyze();
    selectionList.replaceChildren();
    if (!chosen.length) {
      setStatus(selectionStatus, "No files chosen.", "muted");
      renderCoverage();
      return;
    }
    let empty = 0;
    let total = 0;
    for (const file of chosen) {
      total += file.size;
      if (file.size === 0) empty += 1;
      selectionList.append(el("li", {},
        el("span", { class: "name", text: file.name || "Unnamed file" }),
        el("span", { class: "size", text: formatSize(file.size) })));
    }
    if (chosen.length < limits.minimum) {
      setStatus(selectionStatus, `Choose at least ${limits.minimum} reference videos. You chose ${chosen.length}.`, "error");
    } else if (chosen.length > limits.maximum) {
      setStatus(selectionStatus, `Choose at most ${limits.maximum} reference videos. You chose ${chosen.length}.`, "error");
    } else if (empty) {
      setStatus(selectionStatus, `${empty} of those files ${empty === 1 ? "is" : "are"} empty. Choose playable videos.`, "error");
    } else {
      setStatus(selectionStatus, `${chosen.length} of ${limits.minimum}–${limits.maximum} chosen, ${formatSize(total)} in total. Files upload only when you choose Analyze references.`, "ok");
    }
    renderCoverage();
  });

  traits.addEventListener("input", () => {
    if (traits.value.trim()) {
      setStatus(traitsStatus, "Sent with the references when you analyze.", "muted");
    } else {
      clearStatus(traitsStatus);
    }
    renderCoverage();
  });

  for (const box of [captionsTrait, pacingTrait]) {
    box.addEventListener("change", () => {
      updateAnalyze();
      renderCoverage();
    });
  }

  function uploadReference(file, index, count) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/references");
      xhr.upload.onprogress = (event) => {
        if (!event.lengthComputable) return;
        progress.value = Math.round(((index + event.loaded / event.total) / count) * 100);
      };
      xhr.onload = () => {
        let payload = null;
        try { payload = JSON.parse(xhr.responseText); } catch (error) { payload = null; }
        if (xhr.status === 401) {
          const failure = new Error("Your sign-in expired.");
          failure.status = 401;
          reject(failure);
          return;
        }
        if (xhr.status >= 200 && xhr.status < 300 && payload && payload.reference_id) {
          resolve(payload.reference_id);
          return;
        }
        const failure = new Error((payload && payload.message) || "A reference video could not be uploaded.");
        failure.payload = payload;
        reject(failure);
      };
      xhr.onerror = () => reject(new Error("A reference video could not be uploaded. Check your connection and try again."));
      xhr.send(file);
    });
  }

  function captionSummary(captions) {
    if (!captions || !captions.present) return "not measured";
    const parts = [];
    if (Number.isFinite(captions.words_per_caption)) {
      parts.push(captions.words_per_caption + (captions.words_per_caption === 1 ? " word" : " words"));
    }
    if (captions.case) parts.push(captions.case + " case");
    if (Number.isFinite(captions.y_pct)) parts.push(Math.round(captions.y_pct) + "% down");
    if (Number.isFinite(captions.size_pct)) parts.push(captions.size_pct.toFixed(1) + "% size");
    return parts.length ? parts.join(", ") : "not measured";
  }

  function pacingSummary(pacing) {
    if (!pacing || !Number.isFinite(pacing.cuts_per_min)) return "not measured";
    return (Math.round(pacing.cuts_per_min * 10) / 10) + " cuts a minute";
  }

  function coverageSummary(coverage) {
    if (!coverage) return "";
    const total = Number.isFinite(coverage.selected) ? coverage.selected : coverage.target;
    if (!Number.isFinite(total)) return "";
    const parts = [];
    if (Number.isFinite(coverage.captions_analyzed)) {
      parts.push(coverage.captions_analyzed + " of " + total + " references measured captions");
    }
    if (Number.isFinite(coverage.pacing_analyzed)) {
      parts.push(coverage.pacing_analyzed + " of " + total + " pacing");
    }
    return parts.length ? parts.join(", ") + "." : "";
  }

  function drawDraft(state) {
    const outcome = state.outcome;
    if (outcome === "pending" || outcome === "running") {
      review.hidden = true;
      setStatus(draftStatus, "Analyzing " + analyzingCount + " references... This can take a few minutes.", "muted");
      return;
    }
    if (outcome === "complete" || outcome === "partial") {
      const measured = state.draft || {};
      captionsOut.textContent = captionSummary(measured.captions);
      pacingOut.textContent = pacingSummary(measured.pacing);
      coverageOut.textContent = coverageSummary(state.coverage);
      review.hidden = false;
      if (state.approved) {
        approve.disabled = true;
        save.disabled = false;
        setStatus(draftStatus, "Proposal approved. Name the style and save it.", "ok");
      } else {
        approve.disabled = false;
        save.disabled = true;
        if (outcome === "partial") {
          setStatus(draftStatus, "Some references could not be fully measured."
            + (state.guidance ? " " + state.guidance : ""), "muted");
        } else {
          setStatus(draftStatus, "Proposal ready. Review it, then approve it to save a style.", "ok");
        }
      }
      return;
    }
    review.hidden = true;
    setStatus(draftStatus, (outcome === "denied" ? "The analysis was declined." : "The analysis did not finish.")
      + (state.guidance ? " " + state.guidance : ""), "error");
  }

  async function pollDraft() {
    if (!draftId || !analyzing) return;
    const request = generation;
    if (Date.now() - pollStarted > POLL_LIMIT_MS) {
      analyzing = false;
      updateAnalyze();
      setStatus(draftStatus, "Analysis is still running after 10 minutes, so this page stopped checking. It can take a few minutes more; analyze again to keep waiting.", "muted");
      renderCoverage();
      return;
    }
    try {
      const state = await api("/api/styles/drafts/" + encodeURIComponent(draftId));
      if (request !== generation) return;
      draft = state;
      drawDraft(state);
      if (state.outcome === "pending" || state.outcome === "running") {
        pollTimer = setTimeout(pollDraft, POLL_MS);
      } else {
        analyzing = false;
        updateAnalyze();
        renderCoverage();
      }
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || "The analysis status could not be checked.";
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      if (error.status === 404) {
        analyzing = false;
        updateAnalyze();
        setStatus(draftStatus, message + guidance, "error");
        renderCoverage();
        return;
      }
      setStatus(draftStatus, message + guidance + " Retrying…", "error");
      pollTimer = setTimeout(pollDraft, POLL_MS);
    }
  }

  analyze.addEventListener("click", async () => {
    if (analyzing) return;
    if (!withinLimits()) {
      setStatus(draftStatus, `Choose ${limits.minimum}–${limits.maximum} reference videos first.`, "error");
      return;
    }
    const selected = selectedTraits();
    if (!selected.length) {
      setStatus(draftStatus, "Choose at least one trait: captions or pacing.", "error");
      return;
    }
    const instructions = traits.value.trim();
    if (!instructions) {
      setStatus(draftStatus, "Describe what the style should take from these references.", "error");
      traits.focus();
      return;
    }
    const files = chosen.slice();
    generation += 1;
    analyzing = true;
    analyzingCount = files.length;
    updateAnalyze();
    clearTimeout(pollTimer);
    draft = null;
    draftId = null;
    savedStyle = null;
    review.hidden = true;
    clearStatus(savedStatus);
    approve.disabled = false;
    save.disabled = true;
    progress.hidden = false;
    progress.value = 0;
    renderCoverage();
    try {
      const referenceIds = [];
      for (const [index, file] of files.entries()) {
        setStatus(draftStatus, `Uploading ${index + 1} of ${files.length}: ${file.name || "reference video"}…`, "muted");
        referenceIds.push(await uploadReference(file, index, files.length));
      }
      progress.value = 100;
      setStatus(draftStatus, "Uploads complete. Starting analysis…", "muted");
      const created = await api("/api/styles/drafts", {
        method: "POST",
        body: { traits: selected, instructions, reference_ids: referenceIds }
      });
      draftId = created.draft_id;
      progress.hidden = true;
      setStatus(draftStatus, "Analyzing " + referenceIds.length + " references... This can take a few minutes.", "muted");
      pollStarted = Date.now();
      pollDraft();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      analyzing = false;
      updateAnalyze();
      progress.hidden = true;
      const message = (error.payload && error.payload.message) || error.message || "The references could not be analyzed.";
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(draftStatus, message + guidance, "error");
      renderCoverage();
    }
  });

  approve.addEventListener("click", async () => {
    if (approving || !draft || draft.approved || !draftId) return;
    const request = generation;
    approving = true;
    approve.disabled = true;
    setStatus(draftStatus, "Approving the proposal…", "muted");
    try {
      const state = await api("/api/styles/drafts/" + encodeURIComponent(draftId) + "/approve", {
        method: "POST",
        body: { version: draft.version }
      });
      if (request !== generation) return;
      draft = state;
      drawDraft(state);
      renderCoverage();
      styleName.focus();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      const message = (error.payload && error.payload.message) || "The proposal could not be approved.";
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(draftStatus, message + guidance, "error");
    } finally {
      approving = false;
      if (!draft || !draft.approved) approve.disabled = false;
    }
  });

  save.addEventListener("click", async () => {
    if (saving || !draft || !draft.approved || !draftId) return;
    const request = generation;
    const name = styleName.value.trim();
    if (!name) {
      setStatus(savedStatus, "Name the style before saving.", "error");
      styleName.focus();
      return;
    }
    saving = true;
    save.disabled = true;
    clearStatus(savedStatus);
    try {
      const result = await api("/api/styles/drafts/" + encodeURIComponent(draftId) + "/save", {
        method: "POST",
        body: { version: draft.version, name }
      });
      if (request !== generation) return;
      savedStyle = (result && result.style) || { name };
      save.disabled = true;
      setStatus(savedStatus, "Saved: " + savedStyle.name + ". It is now available when you set up a project.", "ok");
      renderCoverage();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      save.disabled = false;
      const message = (error.payload && error.payload.message) || "The style could not be saved.";
      const guidance = error.payload && error.payload.guidance ? " " + error.payload.guidance : "";
      setStatus(savedStatus, message + guidance, "error");
    } finally {
      saving = false;
    }
  });

  async function load() {
    setStatus(status, "Loading the reference limits…", "muted");
    try {
      const capabilities = await api("/api/references");
      for (const route of capabilities.routes) {
        if (route.id === "instagram") {
          document.getElementById("instagram-requested").textContent = route.requested;
          document.getElementById("instagram-note").textContent = route.note;
        }
        if (route.id === "upload") {
          limits = { minimum: route.minimum, maximum: route.maximum };
          document.getElementById("upload-requested").textContent = `${route.minimum}–${route.maximum} videos`;
          document.getElementById("reference-files").setAttribute("aria-describedby", "reference-note");
        }
      }
      document.getElementById("trait-instructions").placeholder = capabilities.traits.example;
      grid.hidden = false;
      coveragePanel.hidden = false;
      updateAnalyze();
      clearStatus(status);
      renderCoverage();
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      showInlineFailure(status, (error.payload && error.payload.message) || "The reference limits could not be loaded.", () => load());
    }
  }

  load();
}

if (PAGE === "access") startAccess();
if (PAGE === "work") startWork();
if (PAGE === "project") startProject();
if (PAGE === "references") startReferences();
if (PAGE !== "access") wireSignOut();

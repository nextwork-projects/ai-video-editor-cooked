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
    } catch (error) {
      if (error.status === 401) { toSignIn(); return; }
      showInlineFailure(status, (error.payload && error.payload.message) || "This project could not be loaded.", () => load());
    }
  }

  load();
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
  let limits = { minimum: 3, maximum: 6 };
  let chosen = [];

  function renderCoverage() {
    const count = chosen.length;
    const within = count >= limits.minimum && count <= limits.maximum;
    const traitsWritten = traits.value.trim().length > 0;
    const rows = [
      ["Reference videos chosen", count ? `${count} of ${limits.minimum}–${limits.maximum}` : "None yet",
        count ? (within ? "Ready" : "Not within the limit") : "Not started"],
      ["Trait instructions", traitsWritten ? "Written" : "Empty",
        traitsWritten ? "Ready" : "Not started"],
      ["Analysis", "Not connected", "Blocked"],
      ["Style proposal", "Not connected", "Blocked"]
    ];
    coverageRows.replaceChildren();
    for (const [step, actual, state] of rows) {
      coverageRows.append(el("tr", {},
        el("th", { scope: "row", text: step }),
        el("td", { text: actual }),
        el("td", { text: state })));
    }
    coverageNote.textContent = count && within && traitsWritten
      ? "Your selection and instructions are complete. Analysis cannot run in this build, so no style is produced."
      : "Choose the references and describe the traits to see what is ready; analysis stays unavailable in this build.";
  }

  fileInput.addEventListener("change", () => {
    chosen = Array.from(fileInput.files || []);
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
      setStatus(selectionStatus, `${chosen.length} of ${limits.minimum}–${limits.maximum} chosen, ${formatSize(total)} in total. Nothing was uploaded.`, "ok");
    }
    renderCoverage();
  });

  traits.addEventListener("input", () => {
    if (traits.value.trim()) {
      setStatus(traitsStatus, "Instructions stay in this browser; they are not saved in this build.", "muted");
    } else {
      clearStatus(traitsStatus);
    }
    renderCoverage();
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
      if (!capabilities.analysis.connected) {
        document.getElementById("analysis-message").textContent =
          capabilities.analysis.message + " " + capabilities.disclosure;
      }
      document.getElementById("trait-instructions").placeholder = capabilities.traits.example;
      grid.hidden = false;
      coveragePanel.hidden = false;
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

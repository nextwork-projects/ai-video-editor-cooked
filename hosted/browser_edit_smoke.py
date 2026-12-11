"""Executable edit approval/recut smoke. Uses the cut smoke's real Chrome/CDP runner.

Run: CHROME_BINARY=/path/to/chrome python3 -m hosted.browser_edit_smoke
Fixture ASR/interpreter and an FFmpeg renderer; real HTTP, UI, jobs, media and SQLite.
"""
from .browser_cut_smoke import BROWSER as CUT_BROWSER, main as run_browser
from .cut_worker import Worker as CutWorker
from .edit_worker import Engine, Worker as EditWorker
from .test_cuts import FixtureEditorial, fixture_engine
import json
from .test_edits import FixtureInterpreter, GUIDANCE, ffmpeg_renderer
from .learning import LearningError, LocalAnalyzer
from .learning_worker import Worker as LearningWorker
from .master_worker import Worker as MasterWorker


BROWSER = CUT_BROWSER.split('await send("Network.enable");', 1)[0] + r'''
const editEndpoint = `/api/work/${project}/edit`;
const editApprove = id("edit-approve"), editApproval = id("edit-approval-status");
const editVideo = id("edit-video"), editResult = id("edit-result"), editNote = id("edit-note"), editStyle = id("edit-style-id");
const editStatus = id("edit-status"), editSend = id("edit-send");
const learningEndpoint = `/api/work/${project}/learning`;
const learning = id("learning-panel"), learningStatus = id("learning-status"), learningRetry = id("learning-retry");
const learningCandidates = id("learning-candidates"), learningExclusions = id("learning-exclusions");
const learningDetails = id("learning-details");
await send("Network.enable");
await send("Network.setCookie", {url: origin, name: "kembar_session", value: cookie, httpOnly: true});
await send("Emulation.setDeviceMetricsOverride", {width: 1440, height: 900, deviceScaleFactor: 1, mobile: false});
await send("Page.navigate", {url: `${origin}/work/${project}`});
await waitFor(`${editApprove} && !${editApprove}.disabled && ${editVideo}.readyState >= 2`);
const first = await evaluate(`${editResult}.textContent`);
if (first.length !== 32 || !(await evaluate(`${id("edit-stage-header")}.textContent.includes(${JSON.stringify(first)})
  && ${editStyle}.textContent === "creator-documentary-captions-v2026"
  && ${id("edit-style-version")}.textContent === "1"`))) {
  throw Error("Full displayed edit and style identity is missing");
}
const mode = name => `document.querySelector('[data-workspace-mode="${name}"]')`;
const tool = name => `document.querySelector('[data-workspace-tool="${name}"]')`;
const properties = 'document.querySelector(\'[data-workspace-asset="properties"]\')';
const path = await evaluate("location.pathname");
await evaluate(`${mode("setup")}.click()`);
await waitFor(`!${id("workspace-setup")}.hidden && !${id("workspace-source-ready")}.hidden
  && !${id("workspace-style-ready")}.hidden && ${mode("setup")}.classList.contains("is-complete")`);
await waitFor(`${properties}.getClientRects().length > 0 && !${properties}.disabled`);
await evaluate(`${properties}.click()`);
await waitFor(`document.querySelector("#workspace").dataset.mode === "edit"
  && ${properties}.getAttribute("aria-expanded") === "true"
  && !${id("workspace-properties")}.hidden
  && ${id("workspace-assets")}.getBoundingClientRect().right <= document.querySelector(".workspace-main").getBoundingClientRect().left
  && !${id("notes-panel")}.closest("[data-context]").hidden`);
await evaluate(`${id("workspace-assets-close")}.click()`);
await waitFor(`${id("workspace-assets")}.hidden && document.activeElement === ${properties}`);
await evaluate(`${mode("cut")}.click()`);
await waitFor(`!document.querySelector("#workspace-cut").hidden && ${video}.readyState >= 2`);
await waitFor(`${properties}.getClientRects().length > 0`);
await evaluate(`${tool("notes")}.click(); ${video}.currentTime = 0.5;`);
await waitFor(`!${id("note-pin-cut")}.disabled && ${video}.currentTime === 0.5`);
await evaluate(`${id("note-pin-cut")}.click();
  const field = document.querySelector("#notes-list .note-text");
  field.value = "Bring back this phrase";
  field.dispatchEvent(new Event("input", {bubbles: true}));`);
await evaluate(`${mode("edit")}.click(); document.querySelector("#notes-list .note-time").click()`);
await waitFor(`document.querySelector("#workspace").dataset.mode === "cut" && ${video}.currentTime === 0.5`);
await evaluate(`${mode("edit")}.click()`);
if ((await evaluate("location.pathname")) !== path) throw Error("Switching stages left the workspace");
await send("Page.navigate", {url: `${origin}${path}/editor`});
await waitFor(`document.body.dataset.page === "editor" && ${editVideo}?.readyState >= 2
  && ${id("edit-timeline")}.querySelectorAll(".timeline-segment").length > 0`);
await evaluate('document.querySelector(\'[data-workspace-asset="media"]\').click()');
await waitFor(`!${id("workspace-assets")}.hidden && ${id("workspace-assets-body")}.querySelectorAll("button").length > 1`);
await evaluate(`${id("workspace-assets-body")}.querySelectorAll("button")[1].click()`);
await waitFor(`${editVideo}.currentTime > 0`);
await evaluate(`${id("workspace-assets-close")}.click()`);
if (!(await evaluate(`(() => {
  const canvas = document.querySelector(".studio-stage").getBoundingClientRect();
  const timeline = ${id("edit-timeline")}.getBoundingClientRect();
  const clips = [...document.querySelectorAll('[data-lane="video"] .timeline-segment')];
  return Math.abs(canvas.width - timeline.width) < 2 && clips.length > 1 &&
    clips.every(clip => clip.getBoundingClientRect().bottom <= innerHeight);
})()`))) throw Error("Cut segments and canvas do not fit the desktop workspace");
await evaluate(`${tool("notes")}.click()`);
if (!(await evaluate(`document.querySelector("#notes-list .note-text")?.value === "Bring back this phrase"`))) {
  throw Error("Notes are not shared between workspace URLs");
}

// The rest of the approval and export flow runs through the same workspace.
// Failed refresh must disable a previously enabled approval, retaining an unsent request.
const unsent = "Keep this unsent change request";
await evaluate(`${editNote}.value = ${JSON.stringify(unsent)}`);
await send("Network.setBlockedURLs", {urls: [origin + editEndpoint]});
await evaluate(`${id("edit-refresh-playback")}.click()`);
await waitFor(`${editApproval}.textContent.includes("unconfirmed") && ${editApprove}.disabled && ${editSend}.disabled`);
if (!(await evaluate(`${editNote}.value === ${JSON.stringify(unsent)}`))) throw Error("Lost unsent request");
await send("Network.setBlockedURLs", {urls: []});
await evaluate(`${editStatus}.querySelector("button").click()`);
await waitFor(`!${editApprove}.disabled`);

// Native keyboard activation, stable replay and durable approval on reload.
await send("Page.bringToFront");
await waitFor(`!${editApprove}.disabled`);
await evaluate(`${editApprove}.focus()`);
await waitFor(`document.activeElement === ${editApprove} && !${editApprove}.disabled`);
await send("Input.dispatchKeyEvent", {type: "rawKeyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13});
await send("Input.dispatchKeyEvent", {type: "char", key: "Enter", code: "Enter", text: "\r", windowsVirtualKeyCode: 13});
await send("Input.dispatchKeyEvent", {type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13});
await waitFor(`${editApproval}.textContent === "This draft is approved." && ${editApprove}.disabled`);
await waitFor(`${learning}.dataset.state === "queued" || ${learning}.dataset.state === "ready"`);
await waitFor(`${learning}.dataset.state === "ready" && ${learningStatus}.textContent.includes("No reusable preference")`);
if (!(await evaluate(`${learningCandidates}.textContent.includes("No reusable changes") && !${learningDetails}.hidden`))) {
  throw Error("Empty learning outcome missing");
}
const saved = await evaluate(`api(${JSON.stringify(editEndpoint + "/approve")}, {method: "POST", body: {revision: ${JSON.stringify(first)}}})`);
const replay = await evaluate(`api(${JSON.stringify(editEndpoint + "/approve")}, {method: "POST", body: {revision: ${JSON.stringify(first)}}})`);
if (saved.approval.id !== replay.approval.id) throw Error("Approval replay changed identity");
await evaluate('document.documentElement.dataset.editBeforeReload = "yes"');
await send("Page.reload");
await waitFor(`!document.documentElement?.dataset.editBeforeReload && ${editApproval}?.textContent === "This draft is approved."
  && ${editResult}.textContent === ${JSON.stringify(first)} && ${editVideo}.readyState >= 2`);
await waitFor(`${learning}.dataset.state === "ready" && ${learningStatus}.textContent.includes("No reusable preference")`);
await evaluate(`${editNote}.value = ${JSON.stringify(unsent)}`);

// Publish a new child through this page's API, then exercise its focus-event refresh.
await evaluate(`api(${JSON.stringify(editEndpoint + "/revise")}, {method: "POST",
  body: {revision: ${JSON.stringify(first)}, text: "no sound", consent: true}})`);
await waitFor(`api(${JSON.stringify(editEndpoint)}).then(s => s.review.id !== ${JSON.stringify(first)})`);
await evaluate('window.dispatchEvent(new Event("focus"))');
await waitFor(`${editResult}.textContent !== ${JSON.stringify(first)} && !${editApprove}.disabled`);
const second = await evaluate(`${editResult}.textContent`);
await waitFor(`${id("edit-timeline")}.querySelectorAll(".timeline-segment").length > 0`);
await evaluate(`${tool("drafts")}.click()`);
await waitFor(`${id("edit-compare-stage")}.querySelectorAll("video[src]").length === 2`);
await evaluate(`${id("edit-history")}.querySelector('[aria-controls="edit-compare-stage"]').click()`);
await waitFor(`!${id("edit-compare-stage")}.hidden && ${id("edit-compare-stage")}.querySelectorAll("video[src]").length === 2`);
await evaluate(`${tool("notes")}.click()`);
await waitFor(`${id("edit-compare-stage")}.hidden`);
// A second same-page publication races the visible unapproved revision: clicking cannot approve the child.
await evaluate(`api(${JSON.stringify(editEndpoint + "/revise")}, {method: "POST",
  body: {revision: ${JSON.stringify(second)}, text: "bigger captions", consent: true}})`);
await waitFor(`api(${JSON.stringify(editEndpoint)}).then(s => s.review.id !== ${JSON.stringify(second)})`);
await evaluate(`${editApprove}.click()`);
await waitFor(`${editResult}.textContent !== ${JSON.stringify(second)} && !${editApprove}.disabled
  && ${editApproval}.textContent.startsWith("Review this draft")`);
if (!(await evaluate(`${editNote}.value === ${JSON.stringify(unsent)}`))) throw Error("Stale recovery lost note");
const beforeScopedChange = await evaluate(`${editResult}.textContent`);
await evaluate(`api(${JSON.stringify(editEndpoint + "/revise")}, {method: "POST", body: {
  revision: ${JSON.stringify(beforeScopedChange)}, text: "fewer words only this video", consent: true}})`);
await waitFor(`api(${JSON.stringify(editEndpoint)}).then(s => s.review.id !== ${JSON.stringify(beforeScopedChange)})`);
await evaluate('window.dispatchEvent(new Event("focus"))');
await waitFor(`${editResult}.textContent !== ${JSON.stringify(beforeScopedChange)} && !${editApprove}.disabled`);
await evaluate(`${editApprove}.click()`);
await waitFor(`${editApproval}.textContent === "This draft is approved."`);
await waitFor(`${learning}.dataset.state === "ready" && ${learningCandidates}.textContent.includes("caption size")
  && ${learningExclusions}.textContent.includes("limits its scope")`);
const proposal = await evaluate(`${learning}.dataset.proposal`);
if (proposal.length !== 32) throw Error("Missing proposal review identity");

// Outer edit status failure must clear formerly ready suggestions while preserving playback.
await send("Network.setBlockedURLs", {urls: [origin + editEndpoint]});
await evaluate(`${id("edit-refresh-playback")}.click()`);
await waitFor(`${editApproval}.textContent.includes("unconfirmed") && ${learningRetry}.disabled
  && ${learningCandidates}.children.length === 0 && ${learningDetails}.hidden`);
await send("Network.setBlockedURLs", {urls: []});
await evaluate(`${editStatus}.querySelector("button").click()`);
await waitFor(`${learning}.dataset.proposal === ${JSON.stringify(proposal)} && !${learningRetry}.disabled`);

// A learning-only refresh failure also removes ready claims and has a working status refresh.
await send("Network.setBlockedURLs", {urls: [origin + learningEndpoint]});
await evaluate(`${id("edit-refresh-playback")}.click()`);
await waitFor(`${learningStatus}.textContent.includes("could not be confirmed") && ${learningDetails}.hidden
  && ${learningCandidates}.children.length === 0 && ${learningRetry}.disabled && !${id("learning-refresh")}.hidden`);
await send("Network.setBlockedURLs", {urls: []});
await evaluate(`${id("learning-refresh")}.click()`);
await waitFor(`${learning}.dataset.proposal === ${JSON.stringify(proposal)} && !${learningRetry}.disabled`);

// A real fresh generation fails, and retry recovers to a conflict with the preserved base.
await evaluate(`${learningRetry}.click()`);
await waitFor(`${learning}.dataset.state === "queued" && ${learningRetry}.disabled`);
await waitFor(`${learning}.dataset.state === "failed" && !${learningRetry}.disabled`);
await evaluate(`${tool("details")}.click(); ${learningRetry}.focus()`);
await send("Input.dispatchKeyEvent", {type: "rawKeyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13});
await send("Input.dispatchKeyEvent", {type: "char", key: "Enter", code: "Enter", text: "\r", windowsVirtualKeyCode: 13});
await send("Input.dispatchKeyEvent", {type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13});
await waitFor(`${learning}.dataset.state === "ready" && !${id("learning-conflict")}.hidden
  && ${id("learning-identity")}.textContent.includes("Current version2")`);
if ((await evaluate(`${learning}.dataset.proposal`)) === proposal) throw Error("Retry reused old proposal identity");

// Delay a real learning reply, publish a replacement through the composer, then release the old
// response. It must not repaint candidates beneath the newly unapproved revision.
await evaluate(`window.smokeNativeFetch = window.fetch; window.smokeHeld = false;
  window.fetch = (url, settings) => {
    if (url === ${JSON.stringify(learningEndpoint)} && !window.smokeHeld) {
      window.smokeHeld = true;
      return window.smokeNativeFetch(url, settings).then(response => new Promise(resolve => {
        window.smokeRelease = () => resolve(response);
      }));
    }
    return window.smokeNativeFetch(url, settings);
  }`);
await evaluate(`${id("edit-refresh-playback")}.click()`);
await waitFor(`!!window.smokeRelease && !${editSend}.disabled || !!window.smokeRelease && !${id("edit-consent")}.disabled`);
const heldRevision = await evaluate(`${editResult}.textContent`);
await evaluate(`${editNote}.value = "no zoom only this video";
  ${id("edit-consent")}.checked = true; ${id("edit-consent")}.dispatchEvent(new Event("change")); ${editSend}.click()`);
await waitFor(`${editResult}.textContent !== ${JSON.stringify(heldRevision)} && !${editApprove}.disabled`);
await evaluate(`window.fetch = window.smokeNativeFetch; window.smokeRelease()`);
if (!(await evaluate(`${learningCandidates}.children.length === 0 && ${learningDetails}.hidden`))) {
  throw Error("An old learning reply repainted the replacement's candidates");
}
await evaluate(`${editApprove}.click()`);
await waitFor(`${learning}.dataset.state === "ready" && !${learningDetails}.hidden`);
await evaluate(`${id("learning-continue")}.focus()`);
await send("Input.dispatchKeyEvent", {type: "rawKeyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13});
await send("Input.dispatchKeyEvent", {type: "char", key: "Enter", code: "Enter", text: "\r", windowsVirtualKeyCode: 13});
await send("Input.dispatchKeyEvent", {type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13});
await waitFor(`${learningStatus}.textContent.startsWith("Continued without saving") && ${learningDetails}.hidden`);
await send("Page.reload");
await waitFor(`${learningStatus}?.textContent.startsWith("Continued without saving") && ${editVideo}.readyState >= 2`);
await evaluate(`${editNote}.value = ${JSON.stringify(unsent)}`);

// The actual cross-panel recut -> approve cut -> regenerate style journey.
await evaluate(`${mode("cut")}.click()`);
await waitFor(`!${id("cut-send")}.disabled`);
await evaluate(`Array.from(${transcript}.querySelectorAll("button")).find(b => b.textContent === "Restore removal 1").click()`);
await waitFor(`${editApproval}.textContent.includes("cut request") && ${editApprove}.disabled`);
await waitFor(`${id("edit-stage-header")}.textContent.includes("Stale edit preview") && !${approve}.disabled`);
if (!(await evaluate(`${editNote}.value === ${JSON.stringify(unsent)}`))) throw Error("Recut lost unsent note");
await evaluate(`${approve}.click()`);
await waitFor(`!${id("edit-start")}.hidden && !${id("edit-start")}.disabled`);
await evaluate(`${id("cut-continue")}.click()`);
await waitFor(`!${id("workspace-styling")}.hidden && ${id("workspace-edit")}.hidden`);
const beforeRegeneration = await evaluate(`${editResult}.textContent`);
await evaluate(`${id("edit-start")}.click()`);
await waitFor(`${editResult}.textContent !== ${JSON.stringify(beforeRegeneration)} && !${editApprove}.disabled
  && ${editVideo}.readyState >= 2 && !${id("workspace-edit")}.hidden`);
await evaluate(`${editApprove}.click()`);
await waitFor(`${editApproval}.textContent === "This draft is approved."`);

const masterStart = id("master-start"), masterReady = id("master-ready");
await evaluate(`${tool("export")}.click()`);
await waitFor(`!${masterStart}.hidden && !${masterStart}.disabled`);
await evaluate(`${masterStart}.click()`);
await waitFor(`${masterReady}.querySelectorAll("a").length === 2 && ${masterStart}.hidden`);
const masterFiles = await evaluate(`Promise.all([... ${masterReady}.querySelectorAll("a")].map(
  async link => (await fetch(link.href, {method: "HEAD"})).status))`);
if (masterFiles.some(status => status !== 200)) throw Error("Master files are not downloadable");
await send("Emulation.setDeviceMetricsOverride", {width: 390, height: 844, deviceScaleFactor: 1, mobile: true});
if (!(await evaluate(`document.documentElement.scrollWidth <= window.innerWidth + 1
  && ${editApprove}.getBoundingClientRect().width <= window.innerWidth`))) throw Error("Mobile overflow");
await waitFor(`${learning}.dataset.state === "ready"`);
await evaluate(`(async () => {
  const preview = await api('/api/work/${project}/delete-preview', {method: "POST", body: {}});
  await api('/api/work/${project}/delete', {method: "POST", body: {contents: preview.contents, token: preview.token}});
  window.dispatchEvent(new Event("focus"));
})()`);
await waitFor(`${id("edit-review")}.hidden && ${learningCandidates}.children.length === 0 && ${learningRetry}.disabled`);
console.log("Browser edit/learning smoke passed: queued, empty, candidates, exclusions, failure, retry, conflict, reload, continue, stale-reply/status-failure/deletion locks, keyboard, recut, mobile.");
socket.close();
'''


def prepare(parts, principal, project, root):
    cuts = CutWorker(parts.cuts, FixtureEditorial(), fixture_engine(root))
    parts.cuts.request(principal, project.id)
    assert cuts.run_once()
    revision = parts.cuts.status(principal, project.id)["review"]["id"]
    parts.cuts.approve(principal, project.id, revision)
    style_id = "creator-documentary-captions-v2026"
    with parts.database.transaction() as connection:
        connection.execute("UPDATE projects SET style_pin = ? WHERE id = ?",
                           (json.dumps({"style_id": style_id, "version": "1", "instructions": None}),
                            project.id))
    parts.style_catalog.add(project.account, project.program, style_id, "1", GUIDANCE, approved=True,
                            name="Documentary captions")
    parts.edits._interpreter = FixtureInterpreter({"no sound": {"action": "sfx_off"},
                                                   "bigger captions": {"action": "caption_size_up"},
                                                   "fewer words only this video": {"action": "caption_words_down"},
                                                   "no zoom only this video": {"action": "zoom_off"}})
    edits = EditWorker(parts.edits, Engine(renderer=ffmpeg_renderer))
    parts.edits.request(principal, project.id, revision)
    assert edits.run_once()

    class FixtureLearning(LocalAnalyzer):
        def analyze(self, request):
            generation = request["binding"]["generation"]
            if generation == 3:
                raise LearningError("analysis_failed")
            if generation == 4:
                parts.style_catalog.add(project.account, project.program, style_id, "2", GUIDANCE,
                                        name="Documentary captions")
            return super().analyze(request)

    learning = LearningWorker(parts.learning, FixtureLearning())
    master = MasterWorker(parts.masters)

    class Workers:
        ticks = 0
        def run_once(self):
            cuts.run_once()
            edits.run_once()
            master.run_once()
            self.ticks += 1
            if self.ticks % 4 == 0:
                learning.run_once()

    return Workers()


if __name__ == "__main__":
    run_browser(browser_script=BROWSER, prepare=prepare)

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


BROWSER = CUT_BROWSER.split('await send("Network.enable");', 1)[0] + r'''
const editEndpoint = `/api/work/${project}/edit`;
const editApprove = id("edit-approve"), editApproval = id("edit-approval-status");
const editVideo = id("edit-video"), editResult = id("edit-result"), editNote = id("edit-note"), editStyle = id("edit-style-id");
const editStatus = id("edit-status"), editSend = id("edit-send");
await send("Network.enable");
await send("Network.setCookie", {url: origin, name: "kembar_session", value: cookie, httpOnly: true});
await send("Page.navigate", {url: `${origin}/work/${project}`});
await waitFor(`${editApprove} && !${editApprove}.disabled && ${editVideo}.readyState >= 2`);
const first = await evaluate(`${editResult}.textContent`);
if (first.length !== 32 || !(await evaluate(`${id("edit-stage-header")}.textContent.includes(${JSON.stringify(first)})
  && ${editStyle}.textContent === "creator-documentary-captions-v2026"
  && ${id("edit-style-version")}.textContent === "1"`))) {
  throw Error("Full displayed edit and style identity is missing");
}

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
await waitFor(`${editApproval}.textContent.startsWith("Approved edit") && ${editApprove}.disabled`);
const saved = await evaluate(`api(${JSON.stringify(editEndpoint + "/approve")}, {method: "POST", body: {revision: ${JSON.stringify(first)}}})`);
const replay = await evaluate(`api(${JSON.stringify(editEndpoint + "/approve")}, {method: "POST", body: {revision: ${JSON.stringify(first)}}})`);
if (saved.approval.id !== replay.approval.id) throw Error("Approval replay changed identity");
await evaluate('document.documentElement.dataset.editBeforeReload = "yes"');
await send("Page.reload");
await waitFor(`!document.documentElement?.dataset.editBeforeReload && ${editApproval}?.textContent.startsWith("Approved edit")
  && ${editResult}.textContent === ${JSON.stringify(first)} && ${editVideo}.readyState >= 2`);
await evaluate(`${editNote}.value = ${JSON.stringify(unsent)}`);

// Publish a new child through this page's API, then exercise its focus-event refresh.
await evaluate(`api(${JSON.stringify(editEndpoint + "/revise")}, {method: "POST",
  body: {revision: ${JSON.stringify(first)}, text: "no sound", consent: true}})`);
await waitFor(`api(${JSON.stringify(editEndpoint)}).then(s => s.review.id !== ${JSON.stringify(first)})`);
await evaluate('window.dispatchEvent(new Event("focus"))');
await waitFor(`${editResult}.textContent !== ${JSON.stringify(first)} && !${editApprove}.disabled`);
const second = await evaluate(`${editResult}.textContent`);
// A second same-page publication races the visible unapproved revision: clicking cannot approve the child.
await evaluate(`api(${JSON.stringify(editEndpoint + "/revise")}, {method: "POST",
  body: {revision: ${JSON.stringify(second)}, text: "bigger captions", consent: true}})`);
await waitFor(`api(${JSON.stringify(editEndpoint)}).then(s => s.review.id !== ${JSON.stringify(second)})`);
await evaluate(`${editApprove}.click()`);
await waitFor(`${editResult}.textContent !== ${JSON.stringify(second)} && !${editApprove}.disabled
  && ${editApproval}.textContent.startsWith("This edit is not approved")`);
if (!(await evaluate(`${editNote}.value === ${JSON.stringify(unsent)}`))) throw Error("Stale recovery lost note");
await evaluate(`${editApprove}.click()`);
await waitFor(`${editApproval}.textContent.startsWith("Approved edit")`);

// The actual cross-panel recut -> approve cut -> regenerate style journey.
await waitFor(`!${id("cut-send")}.disabled`);
await evaluate(`Array.from(${transcript}.querySelectorAll("button")).find(b => b.textContent === "Restore removal 1").click()`);
await waitFor(`${editApproval}.textContent.includes("cut request") && ${editApprove}.disabled`);
await waitFor(`${id("edit-stage-header")}.textContent.includes("Stale edit preview") && !${approve}.disabled`);
if (!(await evaluate(`${editNote}.value === ${JSON.stringify(unsent)}`))) throw Error("Recut lost unsent note");
await evaluate(`${approve}.click()`);
await waitFor(`!${id("edit-start")}.hidden && !${id("edit-start")}.disabled`);
const beforeRegeneration = await evaluate(`${editResult}.textContent`);
await evaluate(`${id("edit-start")}.click()`);
await waitFor(`${editResult}.textContent !== ${JSON.stringify(beforeRegeneration)} && !${editApprove}.disabled
  && ${editVideo}.readyState >= 2`);
await evaluate(`${editApprove}.click()`);
await waitFor(`${editApproval}.textContent.startsWith("Approved edit")`);

await send("Emulation.setDeviceMetricsOverride", {width: 390, height: 844, deviceScaleFactor: 1, mobile: true});
if (!(await evaluate(`document.documentElement.scrollWidth <= window.innerWidth + 1
  && ${editApprove}.getBoundingClientRect().width <= window.innerWidth`))) throw Error("Mobile overflow");
console.log("Browser edit smoke passed: keyboard approval, replay, reload, refresh failure, stale revision, recut and regeneration, mobile layout.");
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
    parts.style_catalog.add(project.account, project.program, style_id, "1", GUIDANCE, approved=True)
    parts.edits._interpreter = FixtureInterpreter({"no sound": {"action": "sfx_off"},
                                                   "bigger captions": {"action": "caption_size_up"}})
    edits = EditWorker(parts.edits, Engine(renderer=ffmpeg_renderer))
    parts.edits.request(principal, project.id, revision)
    assert edits.run_once()

    class Workers:
        def run_once(self):
            cuts.run_once()
            edits.run_once()

    return Workers()


if __name__ == "__main__":
    run_browser(browser_script=BROWSER, prepare=prepare)

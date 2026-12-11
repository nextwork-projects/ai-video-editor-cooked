"""Repeatable local cut review in headless Chrome. Run with CHROME_BINARY and Node 22+."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
from urllib.request import Request, urlopen

from .cut_worker import Worker
from .test_api import ServerFixture
from .test_cuts import FixtureEditorial, attach_fixture, fixture_engine, fixture_video

# Use the browser's own CDP endpoint: no package install and no test-only server routes.
BROWSER = r"""
const {ws, origin, cookie, project} = JSON.parse(process.argv[2]);
const endpoint = `/api/work/${project}/cut`;
const socket = new WebSocket(ws);
await new Promise((ok, fail) => { socket.onopen = ok; socket.onerror = fail; });
let sequence = 0;
const pending = new Map();
socket.onmessage = ({data}) => {
  const reply = JSON.parse(data);
  if (pending.has(reply.id)) {
    pending.get(reply.id)(reply);
    pending.delete(reply.id);
  }
};
async function send(method, params = {}) {
  const id = ++sequence;
  return new Promise((ok, fail) => {
    pending.set(id, value => value.error ? fail(Error(value.error.message)) : ok(value.result));
    socket.send(JSON.stringify({id, method, params}));
  });
}
async function evaluate(expression) {
  const value = await send("Runtime.evaluate", {expression, awaitPromise: true, returnByValue: true});
  if (value.exceptionDetails) throw Error(JSON.stringify(value.exceptionDetails));
  return value.result.value;
}
async function waitFor(expression) {
  for (let tries = 0; tries < 100; tries++) {
    try {
      if (await evaluate(expression)) return;
    } catch (error) {
      // Navigation can briefly destroy the evaluation context.
      if (!/Cannot find (?:default )?(?:execution )?context|Execution context was destroyed|target navigated/i.test(error.message)) throw error;
    }
    await new Promise(ok => setTimeout(ok, 150));
  }
  throw Error("Timeout: " + expression);
}
const id = name => `document.getElementById('${name}')`;
const video = id("cut-video"), transcript = id("cut-transcript"), version = id("cut-version");
const approval = id("cut-approval-status"), approve = id("cut-approve");
const note = id("cut-note"), replacement = id("cut-replacement"), status = id("cut-status");
async function reloadApproved(expectedVersion) {
  await evaluate('document.documentElement.dataset.cutSmokeBeforeReload = "yes"');
  await send("Page.reload");
  await waitFor(`!document.documentElement?.dataset.cutSmokeBeforeReload
    && ${approval}?.textContent.startsWith("Approved cut") && ${approve}.disabled
    && ${version}.textContent === ${JSON.stringify(expectedVersion)} && ${video}.readyState >= 2`);
}
await send("Network.enable");
await send("Network.setCookie", {url: origin, name: "kembar_session", value: cookie, httpOnly: true});
await send("Page.navigate", {url: `${origin}/work/${project}`});
await waitFor(`${id("cut-start")} && !${id("cut-start")}.hidden`);
await evaluate(`${id("cut-start")}.click()`);
await waitFor(`${transcript}.textContent.includes("[Removed: Wait,]")`);
await waitFor(`${video}.readyState >= 2`);
const selection = id("cut-selection");
await evaluate(`${transcript}.querySelector('[data-word="0"]').click()`);
await evaluate(`${transcript}.querySelector('[data-word="2"]').dispatchEvent(
  new MouseEvent("click", {bubbles: true, shiftKey: true}))`);
await waitFor(`${selection}.textContent.includes("3 to cut") && !${id("cut-batch")}.disabled`);
await evaluate(`${id("cut-unselect")}.click()`);
await waitFor(`${id("cut-batch")}.disabled && ${transcript}.querySelectorAll('[aria-pressed="true"]').length === 0`);
await waitFor(`${id("cut-timeline")}.querySelectorAll(".timeline-segment").length > 1`);
await send("Page.bringToFront");
await waitFor(`document.hasFocus() && ${id("cut-timeline")}.dataset.selectable === "true"`);
const cutTrack = `${id("cut-timeline")}.querySelector(".timeline-track")`;
const dragBox = await evaluate(`(() => {
  ${cutTrack}.scrollIntoView({block: "center"});
  const box = ${cutTrack}.getBoundingClientRect();
  return {from: box.left + box.width * 0.04, to: box.left + box.width * 0.8, y: box.top + box.height / 2};
})()`);
await send("Input.dispatchMouseEvent", {type: "mouseMoved", x: dragBox.from, y: dragBox.y});
await waitFor(`${id("cut-timeline")}.dataset.selectable === "true"`);
await send("Input.dispatchMouseEvent", {type: "mousePressed", x: dragBox.from, y: dragBox.y, button: "left", buttons: 1, clickCount: 1});
await send("Input.dispatchMouseEvent", {type: "mouseMoved", x: dragBox.to, y: dragBox.y, button: "left", buttons: 1});
await send("Input.dispatchMouseEvent", {type: "mouseReleased", x: dragBox.to, y: dragBox.y, button: "left", clickCount: 1});
await waitFor(`${transcript}.querySelectorAll('[data-selection-kind="cut"][aria-pressed="true"]').length > 0
  && !${id("cut-batch")}.disabled`);
await evaluate(`${id("cut-unselect")}.click()`);
const firstVersion = await evaluate(`${version}.textContent`);
await waitFor(`!${approve}.disabled && ${approval}.textContent === "This draft is not approved."`);
await evaluate(`${video}.textTracks[0].mode = "hidden"`);
await waitFor(`${video}.textTracks[0].cues?.length > 0`);
const cues = await evaluate(`Array.from(${video}.textTracks[0].cues, cue => cue.text).join(" ")`);
if (!cues.includes("Today we begin.") || !cues.includes("Terima kasih.") || cues.includes("Wait")) {
  throw Error("Unexpected initial captions");
}
await evaluate(`(async () => { const video = ${video}; video.muted = true; await video.play(); })()`);
await waitFor(`${video}.currentTime > 0.1`);
await evaluate(`${transcript}.querySelector('button[aria-label^="Seek draft to"]').click()`);
if (!(await evaluate(`${transcript}.textContent.includes("Pause")`))) throw Error("Missing pause");

// Exact approval, idempotency, reload durability and recovery from a failed refresh.
await evaluate(`${approve}.click()`);
await waitFor(`${approval}.textContent.startsWith("Approved cut") && ${approve}.disabled`);
await reloadApproved(firstVersion);
await send("Network.setBlockedURLs", {urls: [origin + endpoint]});
await evaluate(`${id("cut-refresh-playback")}.click()`);
await waitFor(`${approval}.textContent.includes("unconfirmed") && ${version}.textContent.startsWith("Last loaded draft")
  && ${approve}.disabled && ${id("cut-send")}.disabled`);
await send("Network.setBlockedURLs", {urls: []});
await evaluate(`${status}.querySelector("button").click()`);
await waitFor(`${approval}.textContent.startsWith("Approved cut") && ${version}.textContent === ${JSON.stringify(firstVersion)}`);

// A restore button on the approved draft queues a replacement without clearing
// a different, unsent note; approval is disabled while the old preview stays visible.
const first = await evaluate(`${video}.src`);
const unsent = 'Remove "Terima kasih."';
await evaluate(`${note}.value = ${JSON.stringify(unsent)}`);
const pendingState = await evaluate(`(() => {
  Array.from(${transcript}.querySelectorAll("button")).find(b => b.textContent === "Restore removal 1").click();
  return {src: ${video}.src, version: ${version}.textContent,
    disabled: ${approve}.disabled, note: ${note}.value};
})()`);
if (!pendingState.disabled || pendingState.src !== first
    || pendingState.version !== firstVersion || pendingState.note !== unsent) {
  throw Error("Approval was not disabled or the prior review was displaced while queuing");
}
await waitFor(`!${transcript}.textContent.includes("[Removed: Wait,]")`);
await evaluate(`${id("cut-history")}.open = true`);
await waitFor(`${id("cut-compare-stage")}.querySelectorAll("video[src]").length === 2`);
await evaluate(`${id("cut-history")}.open = false`);
await waitFor(`${video}.readyState >= 2`);
await evaluate(`${video}.textTracks[0].mode = "hidden"`);
await waitFor(`${video}.textTracks[0].cues?.length > 0`);
const revised = await evaluate(`${video}.src`);
const captionURL = await evaluate(`${video}.querySelector("track").src`);
if (first === revised || (await evaluate(`${version}.textContent`)) === firstVersion
    || revised.replace("/video?", "/captions?") !== captionURL
    || !(await evaluate(`Array.from(${video}.textTracks[0].cues).some(c => c.text.includes("Wait,"))`))) {
  throw Error("Revision, video, captions and transcript are not in sync");
}
await waitFor(`${approval}.textContent === "This draft is not approved." && !${approve}.disabled`);
if (!(await evaluate(`${note}.value === ${JSON.stringify(unsent)}
    && ${replacement}.textContent.includes(${JSON.stringify(firstVersion.split(" · ")[1])})
    && ${replacement}.textContent.includes("approval does not carry over")`))) {
  throw Error("Replacing a draft lost an unsent correction or did not announce the replacement");
}
const shortened = await evaluate(`${video}.duration`);
await evaluate(`Array.from(${transcript}.querySelectorAll("button")).find(b => b.textContent === "Restore pause 2").click()`);
await waitFor(`${video}.src !== ${JSON.stringify(revised)} && ${video}.readyState >= 2`);
if (!(await evaluate(`${video}.duration > ${shortened}
    && ${transcript}.textContent.includes("Today we begin.")
    && ${note}.value === ${JSON.stringify(unsent)}
    && ${approval}.textContent === "This draft is not approved."`))) {
  throw Error("Restored pause not reflected in matched review");
}
// A concurrent correction from another tab must not inherit this draft's approval.
const restoredURL = await evaluate(`${video}.src`);
const restoredRevision = new URL(restoredURL).pathname.split("/").at(-2);
const queued = await evaluate(`api(${JSON.stringify(endpoint + "/corrections")}, {method: "POST",
  body: {revision: ${JSON.stringify(restoredRevision)}, text: 'Remove "Terima kasih."'}})`);
if (queued.outcome !== "queued") throw Error("Concurrent correction was not queued");
await waitFor(`api(${JSON.stringify(endpoint)}).then(value => value.review.id !== ${JSON.stringify(restoredRevision)})`);
await evaluate(`${approve}.click()`);
await waitFor(`${id("cut-status")}.textContent.includes("draft changed")
  && ${video}.src !== ${JSON.stringify(restoredURL)} && ${video}.readyState >= 2
  && ${approval}.textContent === "This draft is not approved." && !${approve}.disabled`);
if (!(await evaluate(`${transcript}.textContent.includes("[Removed: Terima]")
    && !${transcript}.textContent.includes("[Removed: Wait,]")`))) {
  throw Error("Quoted removal or prior word restoration missing after stale review recovery");
}
const finalVersion = await evaluate(`${version}.textContent`);
await evaluate(`${approve}.click()`);
await waitFor(`${approval}.textContent.startsWith("Approved cut")`);
await reloadApproved(finalVersion);
console.log("Browser cut smoke passed.");
socket.close();
"""


def main(*, browser_script=BROWSER, prepare=None):
    chrome = os.environ.get("CHROME_BINARY")
    if not chrome:
        raise SystemExit("Set CHROME_BINARY to a Chrome or Chromium executable.")
    fixture = ServerFixture()
    stop = threading.Event()
    thread = None
    try:
        cookie = fixture.sign_in("creator@example.invalid")
        fixture.grant("creator@example.invalid", "browser-smoke-grant")
        principal = fixture.application.principal_for(cookie)
        parts = fixture.composition
        project = parts.projects.claim(principal, "cut-browser-smoke").project
        attach_fixture(parts, principal, project, fixture_video(fixture.root))
        worker = (prepare(parts, principal, project, fixture.root) if prepare else
                  Worker(parts.cuts, FixtureEditorial(), fixture_engine(fixture.root)))

        def process():
            while not stop.wait(0.5):
                worker.run_once()

        thread = threading.Thread(target=process)
        thread.start()
        with tempfile.TemporaryDirectory(dir=fixture.root) as profile:
            with subprocess.Popen([str(Path(chrome)), "--headless=new", "--disable-gpu", "--no-first-run",
                                   "--disable-background-networking", "--remote-debugging-port=0",
                                   "--user-data-dir=" + profile, "about:blank"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) as browser:
                # Drain stderr for Chrome's whole lifetime. Reading only until the DevTools line
                # leaves the pipe unread while the smoke runs, so a chatty browser could fill it
                # and deadlock both processes.
                started = threading.Event()
                endpoint = {}

                def drain():
                    for line in browser.stderr:
                        if line.startswith("DevTools listening on ws://"):
                            address = line.strip().removeprefix("DevTools listening on ").split("/devtools/")[0]
                            endpoint["debug"] = address.replace("ws://", "http://", 1)
                            started.set()

                reader = threading.Thread(target=drain, daemon=True)
                reader.start()
                try:
                    if not started.wait(30):
                        raise RuntimeError("Chrome did not start")
                    with urlopen(Request(endpoint["debug"] + "/json/new?about:blank", method="PUT"),
                                 timeout=5) as response:
                        ws = json.load(response)["webSocketDebuggerUrl"]
                    config = json.dumps({"ws": ws, "origin": fixture.server.url, "cookie": cookie, "project": project.id})
                    subprocess.run(["node", "--input-type=module", "-", config], input=browser_script,
                                   text=True, check=True, timeout=90)
                finally:
                    browser.terminate()
                    browser.wait(timeout=8)
                    reader.join(timeout=5)
    finally:
        stop.set()
        if thread:
            thread.join()
        fixture.close()


if __name__ == "__main__":
    main()

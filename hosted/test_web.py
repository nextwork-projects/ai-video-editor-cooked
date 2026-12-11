"""The shell's source inventory: Kembar identity and no inherited creator-facing controls.

These are source assertions, not rendered acceptance. `evidence/launch-02` records the browser check;
this suite prevents a future change from quietly reintroducing the removed surfaces.
"""
if __name__ == "__main__":
    raise SystemExit("run this suite with: python3 -m unittest -v hosted.test_web")

import re
import unittest

from .web import PAGE_TITLES, ROOT, STATIC, render

BANNED = {
    "upstream brand": ("cooked",),
    "donation": ("donate", "donation", "stripe", "support us", "buy me"),
    "install or update": ("install", "self-update", "check for updates", "upgrade"),
    "terminal or agent": ("terminal", "claude", "nextwork", "command line"),
    "provider keys": ("api key", "api-key", "apikey", "provider key", "two free keys"),
    "local setup": ("setup guide", "local machine", "desktop app", "download the app"),
    "social and extras": ("zernio", "trial reel", "trial-reel", "auto-post", "product video"),
    "upstream waitlist": ("buttondown",),
}


def sources():
    for path in sorted(ROOT.rglob("*")):
        if path.suffix in (".html", ".css", ".js") and path.is_file():
            yield path


class SourceInventoryTests(unittest.TestCase):
    def test_learning_review_has_real_retry_continue_and_uncertainty_cleanup(self):
        page = render("project", signed_in=True)
        for identifier in ("learning-panel", "learning-identity", "learning-details", "learning-candidates",
                           "learning-exclusions", "learning-changes", "learning-retry", "learning-continue"):
            self.assertIn(f'id="{identifier}"', page)
        self.assertRegex(page, r'id="learning-status"[^>]*role="status"[^>]*aria-live="polite"')
        self.assertIn('id="learning-save"', page)
        self.assertIn('id="taste-list"', page)
        for label in ("Learning from this edit", "Retry learning", "Continue without saving"):
            self.assertIn(label, page)
        self.assertIn('id="learning-conflict"', page)
        self.assertIn('id="learning-refresh"', page)

    def test_no_inherited_creator_facing_controls(self):
        for path in sources():
            text = path.read_text(encoding="utf-8").lower()
            for category, words in BANNED.items():
                for word in words:
                    self.assertNotIn(word, text, f"{category}: {word!r} in {path.name}")

    def test_titles_never_rewrite_the_brand(self):
        script = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("document.title", script)
        self.assertNotIn("cooked", script.lower())
        for title in PAGE_TITLES.values():
            self.assertTrue(title.endswith("· kembar."), title)

    def test_no_inline_script_or_style(self):
        for name in ("layout.html",):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("<script>", text)
            self.assertNotIn("<style", text)
        for path in (ROOT / "pages").glob("*.html"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("<script", text)
            self.assertNotIn("<style", text)

    def test_no_external_urls_in_served_pages(self):
        for page in PAGE_TITLES:
            text = render(page, signed_in=True)
            self.assertIsNone(re.search(r"(?:src|href)=\"https?://", text), page)

    def test_every_rendered_page_has_the_identity_and_a_single_h1(self):
        for page in PAGE_TITLES:
            for signed_in in (False, True):
                text = render(page, signed_in=signed_in)
                self.assertIn('<html lang="en">', text)
                self.assertEqual(text.count("<h1"), 1, page)
                self.assertIn('href="/brand/favicon.svg"', text)
                if page in ("project", "editor"):
                    self.assertIn('src="/brand/mark.svg"', text)
                    self.assertIn('aria-label="kembar home"', text)
                else:
                    self.assertIn('src="/brand/lockup-light.svg"', text)
                    self.assertIn('alt="kembar"', text)
                self.assertEqual(text.count('id="sign-out"'), 1 if signed_in and page not in ("project", "editor") else 0)

    def test_form_controls_are_labelled_and_announced(self):
        for name in ("access.html", "work.html", "project.html", "references.html"):
            text = render(name.removesuffix(".html"), signed_in=True)
            for field in re.finditer(r"<(input|textarea)[^>]*id=\"([^\"]+)\"", text):
                identifier = field.group(2)
                self.assertIn(f'for="{identifier}"', text, f"{name}: {identifier}")
            for live in ("access-status", "selection-status", "traits-status"):
                match = re.search(rf'<[^>]*id="{live}"[^>]*>', text)
                if match:
                    self.assertIn("aria-live", match.group(0), f"{name}: {live}")
            self.assertIn("aria-live", text, name)

    def test_brand_assets_are_the_supplied_files(self):
        brand = ROOT.parents[1] / "brand"
        for name in ("lockup-dark.svg", "lockup-light.svg", "favicon.svg"):
            path = brand / name
            self.assertTrue(path.is_file(), name)
            self.assertIn("<svg", path.read_text(encoding="utf-8").lower())

    def test_reference_page_connects_local_analysis_and_keeps_instagram_honest(self):
        page = render("references", signed_in=True)
        script = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("Your files are private", page)
        self.assertIn('type="file" accept="video/*" multiple', page)
        self.assertLess(page.index('id="saved-styles"'), page.index('id="reference-grid"'))
        self.assertLess(page.index('id="builtin-styles"'), page.index('id="saved-styles"'))
        for identifier in ("builtin-styles-grid", "builtin-status"):
            self.assertIn(f'id="{identifier}"', page, identifier)
        self.assertIn('data-i18n="ref.builtin.title"', page)
        self.assertIn('data-i18n="ref.builtin.note"', page)
        self.assertIn("/api/styles/builtins/", script)
        self.assertNotIn("Nothing is uploaded", page + script)
        self.assertNotIn('id="reference-captions"', page)
        self.assertNotIn('id="reference-pacing"', page)
        for identifier in ("reference-analyze",
                           "reference-progress", "draft-status", "draft-review", "draft-captions",
                           "draft-pacing", "draft-coverage", "draft-approve", "style-name",
                           "draft-save", "draft-saved"):
            self.assertIn(f'id="{identifier}"', page, identifier)
        self.assertIn("XMLHttpRequest", script)
        self.assertIn("/api/styles/drafts", script)
        self.assertIn("toSignIn", script)
        self.assertNotIn("innerHTML", script)

    def test_work_page_has_real_loading_and_dialog_states(self):
        page = (ROOT / "pages" / "work.html").read_text(encoding="utf-8")
        self.assertIn("Checking your access", page)
        self.assertIn('aria-live="polite"', page)
        self.assertIn("<dialog", page)
        self.assertIn("Delete project", page)

    def test_cut_review_has_accessible_controls_and_plain_text_removals(self):
        page = render("project", signed_in=True)
        self.assertRegex(page, r'<video[^>]*id="cut-video"[^>]*controls')
        self.assertRegex(page, r'<p[^>]*id="cut-status"[^>]*role="status"[^>]*aria-live="polite"')
        self.assertIn('label for="cut-note"', page)
        self.assertIn('aria-describedby="cut-note-help"', page)
        self.assertIn('id="cut-version"', page)
        self.assertRegex(page, r'<p[^>]*id="cut-approval-status"[^>]*role="status"[^>]*aria-live="polite"')
        self.assertRegex(page, r'<button[^>]*id="cut-approve"[^>]*type="button"[^>]*disabled>Approve cut')
        self.assertIn('id="cut-replacement"', page)
        self.assertIn("including removed words", page)
        self.assertIn("Restore pause 2", page)
        script = (STATIC / "app.js").read_text(encoding="utf-8").split("function startCutReview", 1)[1]
        script = script.split("/*", 1)[0]
        for snippet in ("[Removed: ", '"Restore pause "', "document.createTextNode(token.text",
                        '"data-cut-restore": ""', 'submit("approve", { revision: visibleRevision })',
                        "submittedCorrection.text === note.value", '"This draft replaces "',
                        '"Previous draft"', '"This draft is not approved."',
                        'kind: "captions"', "Seek draft to", "request !== generation",
                        'result.state === "no_change"', "node.textContent !== message"):
            self.assertIn(snippet, script)
        self.assertNotIn("innerHTML", script)

    def test_cut_playback_recovers_from_an_expired_grant_on_a_dark_player(self):
        # Regression: the cut preview froze once its ten-minute playback grant
        # expired, and its recovery words were --ink on --film (the same
        # #0c0a09 in the light theme), so the refresh button read as an
        # empty outline on the black player.
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        for selector in (r"\.workspace-main \.cut-player #cut-playback-error \{([^}]*)\}",
                         r"\.workspace-main \.cut-player #cut-refresh-playback \{([^}]*)\}"):
            block = re.search(selector, css)
            self.assertIsNotNone(block, selector)
            self.assertIn("color: #f2f0eb", block.group(1))
            self.assertNotIn("var(--ink)", block.group(1))
        script = (STATIC / "app.js").read_text(encoding="utf-8").split("function startCutReview", 1)[1]
        script = script.split("/*", 1)[0]
        for snippet in ("schedulePlaybackRenewal(draft)", "expires * 1000 - Date.now() - 30000",
                        "setTimeout(() => {", "playbackRecoveryAt", 'addEventListener("loadeddata"',
                        "lastKnownTime", "Math.min(resumeAt, video.duration)"):
            self.assertIn(snippet, script)
        recovery = script.split("function showPlaybackError()", 1)[1].split("video.addEventListener", 1)[0]
        self.assertIn("refresh(null, true)", recovery)

    def test_project_and_editor_share_a_single_workspace(self):
        for name in ("project", "editor"):
            page = render(name, signed_in=True)
            for identifier in ("workspace", "workspace-context", "workspace-assets", "setup-panel", "cut-panel", "styling-panel", "edit-panel",
                               "edit-live", "edit-timeline", "edit-overlay", "cut-history", "edit-history",
                               "notes-panel", "master-panel", "edit-conversation", "learning-panel"):
                self.assertEqual(page.count(f'id="{identifier}"'), 1, identifier)
            self.assertNotIn('id="rail-toggle"', page)
            self.assertEqual(re.findall(r'data-workspace-mode="([^"]+)"', page), ["setup", "cut", "styling", "edit"])

    def test_edit_preview_has_stage_header_labelled_player_and_no_autoplay(self):
        page = render("project", signed_in=True)
        self.assertIn('id="edit-panel"', page)
        self.assertRegex(page,
            r'<p[^>]*id="edit-stage-header"[^>]*role="status"[^>]*aria-live="polite"')
        self.assertRegex(page, r'<video[^>]*id="edit-video"[^>]*controls')
        video = re.search(r'<video[^>]*id="edit-video"[^>]*>', page).group(0)
        self.assertNotIn("autoplay", video)
        self.assertIn("aria-label", video)
        self.assertIn('playsinline', video)
        self.assertIn('aria-label="Styled edit preview video"', page)
        self.assertRegex(page, r'<p[^>]*id="edit-status"[^>]*role="status"[^>]*aria-live="polite"')
        self.assertRegex(page, r'<button[^>]*id="edit-start"[^>]*type="button"[^>]*\bhidden\b[^>]*>Start styling')
        self.assertIn("Cut revision", page)
        self.assertIn("Style version", page)
        self.assertIn("edit preview, not an approved master", page.lower())
        self.assertIn("final render allowance and your saved style are unchanged", page.lower())
        script = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("function startEditReview(endpoint, openProperties, confirmStage, showAssets, openStyling)", script)
        self.assertIn('startEditReview("/api/work/" + encodeURIComponent(projectId) + "/edit",', script)
        flow = script.split("function startEditReview", 1)[1]
        for snippet in ("request !== generation", "setTimeout(() => refresh(), 2000)",
                        '"Previous preview"', '"Last confirmed preview"', '"Edit preview"',
                        '"Stale edit preview"', 'data.review.stale', 'data.review.id',
                        'data.review.cut_revision', 'data.review.style_version', "older cut",
                        "node.textContent !== message", 'video.src = resource + grant',
                        '"Styling is processing. The previous preview is still available."',
                        '"This styling request is already queued or processing."'):
            self.assertIn(snippet, flow)
        self.assertNotIn("innerHTML", flow)
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        self.assertIn(".stage-header", css)
        self.assertIn(".preview-grid", css)
        self.assertIn("aspect-ratio: 9 / 16", css)
        self.assertIn("@media (min-width: 900px) { .preview-grid", css)

    def test_edit_revision_composer_is_labelled_consented_and_disclosed(self):
        page = render("project", signed_in=True)
        for identifier in ("edit-conversation", "edit-turns", "edit-revision", "edit-note",
                           "edit-note-help", "edit-consent", "edit-send", "edit-clarification",
                           "edit-interpreter"):
            self.assertIn(f'id="{identifier}"', page, identifier)
        self.assertIn('<label for="edit-note"', page)
        self.assertIn('<label for="edit-consent"', page)
        self.assertIn('aria-describedby="edit-note-help edit-clarification"', page)
        self.assertIn('maxlength="200"', page)
        self.assertIn('type="checkbox"', page)
        self.assertRegex(page,
            r'<p[^>]*id="edit-clarification"[^>]*role="status"[^>]*aria-live="polite"[^>]*hidden')
        self.assertIn("matikan efek suara", page)
        self.assertIn(">How change requests are interpreted</summary>", page)
        script = (STATIC / "app.js").read_text(encoding="utf-8")
        flow = script.split("function startEditReview", 1)[1]
        for snippet in ('endpoint + "/revise"', "revision: visibleRevision", "text: typed",
                        "consent: true", "revisionSubmitting", "lockRevision", "note.value = typed",
                        "note.setAttribute(\"aria-invalid\", \"true\")", "error.payload.guidance",
                        '"This change request is already queued or processing."', 'data.can_revise',
                        "drawTurns(data.conversation)", "data.interpreter.available",
                        "turn.request", "turn.message", 'form.addEventListener("submit"',
                        "consent.addEventListener(\"change\"", "note.readOnly"):
            self.assertIn(snippet, flow, snippet)
        self.assertNotIn("innerHTML", flow)
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        for selector in ("#edit-conversation", "#edit-turns", "#edit-revision",
                          "#edit-clarification", "#edit-interpreter"):
            self.assertIn(selector, css)

    def test_edit_approval_has_exact_identity_accessible_status_and_uncertainty_lock(self):
        page = render("project", signed_in=True)
        self.assertRegex(page,
            r'<p[^>]*id="edit-approval-status"[^>]*role="status"[^>]*aria-live="polite"')
        self.assertRegex(page,
            r'<button[^>]*id="edit-approve"[^>]*type="button"[^>]*aria-describedby="edit-approval-status"[^>]*disabled>Approve edit')
        self.assertIn('id="edit-style-id"', page)
        self.assertIn("regenerated styling", page)
        self.assertNotIn("Approving the edit comes later", page)
        script = (STATIC / "app.js").read_text(encoding="utf-8")
        flow = script.split("function startEditReview", 1)[1]
        for snippet in ('endpoint + "/approve"', 'body: { revision }', 'data.can_approve',
                        'data.approval_blocker', 'data.approval_usable', 'statusConfirmed = false',
                        'Current preview and approval status are unconfirmed', 'result.textContent = preview.id',
                        'styleId.textContent = preview.style_id', 'styleVersion.textContent = preview.style_version',
                        'project-review-change', 'approve.addEventListener("click", approveEdit)'):
            self.assertIn(snippet, flow)
        self.assertIn("overflow-wrap: anywhere", (STATIC / "app.css").read_text(encoding="utf-8"))

    def test_project_setup_has_real_upload_and_style_controls(self):
        page = render("project", signed_in=True)
        for identifier in ("setup-panel", "source-file", "source-upload", "source-progress",
                           "source-status", "style-choice", "style-instructions", "style-pin",
                           "style-status", "project-style"):
            self.assertIn(f'id="{identifier}"', page, identifier)
        self.assertRegex(page, r'id="source-file"[^>]*type="file"')
        self.assertRegex(page, r'id="source-file"[^>]*accept="video/\*"')
        self.assertNotRegex(page, r'id="source-file"[^>]*multiple')
        self.assertRegex(page, r'id="style-instructions"[^>]*maxlength="4000"')
        for live in ("source-status", "style-status"):
            self.assertRegex(page, rf'id="{live}"[^>]*aria-live="polite"')
        script = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("XMLHttpRequest", script)
        self.assertIn("/api/styles", script)
        self.assertIn("startSetup", script)


def _js_map_keys(name, script):
    match = re.search(r"const " + name + r" = \{(.*?)\n\};", script, re.S)
    if not match:
        return set()
    return set(re.findall(r'"((?:[^"\\]|\\.)*)"\s*:', match.group(1)))


class IndonesianCoverageTests(unittest.TestCase):
    """When the creator picks Indonesian, no displayed copy may fall back to English."""

    @classmethod
    def setUpClass(cls):
        cls.script = (STATIC / "app.js").read_text(encoding="utf-8")

    def test_reported_admission_guidance_has_indonesian(self):
        # The blocked-access sentence a creator sees on Saved work.
        self.assertIn("Early access is not recorded for this account yet, so hosted editing cannot "
                      "start; the terms are still being settled.", self.script)
        self.assertIn("Akses awal belum tercatat untuk akun ini", self.script)
        self.assertIn("Alamat akun ini tidak ada di daftar tunggu", self.script)
        # Restore labels are sent to the cut parser, which accepts both languages.
        self.assertIn('"Restore pause ": "Kembalikan jeda "', self.script)
        self.assertIn('"Restore removal ": "Kembalikan potongan "', self.script)

    def test_every_server_message_catalog_has_indonesian(self):
        from .admission import GUIDANCE as admission_guidance
        from .api.app import DRAFT_ERRORS, REFERENCE_ERRORS, STYLE_ERRORS, UPLOAD_ERRORS
        from .cuts import MESSAGES as cut_messages
        from .edits import MESSAGES as edit_messages, REVISION_GUIDANCE_BY_CODE, STYLE_GUIDANCE
        from .entitlements import GUIDANCE as entitlement_guidance, NO_PROJECT_ALLOWED
        from .learning import MESSAGES as learning_messages

        catalogs = [admission_guidance, entitlement_guidance, cut_messages, edit_messages,
                    REVISION_GUIDANCE_BY_CODE, STYLE_GUIDANCE, learning_messages]
        sentences = {sentence for catalog in catalogs for sentence in catalog.values()}
        sentences.add(NO_PROJECT_ALLOWED)
        for errors in (UPLOAD_ERRORS, STYLE_ERRORS, DRAFT_ERRORS, REFERENCE_ERRORS):
            sentences.update(message for _status, message in errors.values())
        for sentence in sorted(sentences):
            self.assertIn(sentence, self.script, f"no Indonesian entry for server copy: {sentence!r}")

    def test_every_static_key_has_indonesian(self):
        translated = _js_map_keys("ID_TEXT", self.script)
        for page in PAGE_TITLES:
            rendered = render(page, signed_in=True)
            for key in re.findall(r'data-i18n(?:-ph|-label|-title)?="([^"]+)"', rendered):
                self.assertIn(key, translated, f"{page}: {key}")

    def test_every_dynamic_string_has_indonesian(self):
        dynamic = _js_map_keys("ID_DYN", self.script)
        server = _js_map_keys("SERVER_ID", self.script)
        covered = dynamic | server
        for literal in re.findall(r'\bt\("((?:[^"\\]|\\.)*)"\)', self.script):
            self.assertIn(literal, covered, f"t() string without Indonesian: {literal!r}")
        # Sentence-shaped literals outside the maps (ternary t() arguments, fragments)
        # must be covered too; bi() lines carry their Indonesian branch inline.
        scrubbed = self.script
        for name in ("ID_TEXT", "ID_DYN", "SERVER_ID"):
            scrubbed = re.sub(r"const " + name + r" = \{.*?\n\};", "", scrubbed, flags=re.S)
        scrubbed = re.sub(r"const SERVER_PATTERNS = \[.*?\n\];", "", scrubbed, flags=re.S)
        in_bi_continuation = False
        for line in scrubbed.splitlines():
            if "bi(" in line:
                in_bi_continuation = True
                continue
            if in_bi_continuation:
                if line.strip().startswith(('"', "`", "+", ")")):
                    continue
                in_bi_continuation = False
            for literal in re.findall(r'"([^"\n]{2,})"', line):
                trimmed = literal.strip()
                if " " not in trimmed or not trimmed[:1].isupper():
                    continue
                if not any(token.isalpha() and len(token) >= 2 for token in trimmed.split()):
                    continue
                if literal in covered or any(key.startswith(literal) or literal.startswith(key)
                                              for key in covered):
                    continue
                self.fail(f"displayed string without Indonesian: {literal!r}")

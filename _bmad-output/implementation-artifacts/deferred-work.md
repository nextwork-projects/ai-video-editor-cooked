- source_spec: spec-1-4-claim-one-private-saved-project-slot.md
  summary: Existing repository-wide checks fail outside story 1.4.
  evidence: The plugin checker reports the same 216 findings before and after this change. The full demo suite fails the existing skills-list assertion in home.py at line 4125. All hosted checks pass.

### DW-1: Carry the callable style catalog into the creator-facing Styles and Project setup flow

origin: build of spec-2-3-save-and-select-an-approved-named-style.md, 2026-11-23
location: hosted/README.md
source_spec: spec-2-3-save-and-select-an-approved-named-style.md
severity: medium
reason: The story proves save, conflict and pin behavior on the callable surface only, and this branch has no hosted transport or UI, so browser recovery, suggested names and the Styles entry point remain unverified.
status: open

### DW-2: Give the approved-style catalog a durable adapter

origin: build of spec-2-3-save-and-select-an-approved-named-style.md, 2026-11-23
location: hosted/style_drafts.py
source_spec: spec-2-3-save-and-select-an-approved-named-style.md
severity: medium
reason: The project pin is durable, but the style catalog that supplies it is still in-memory only, so approvals and saved names do not survive a restart; the spec also asks for a follow-up review of pin-versus-delete behavior once a persistent catalog adapter exists.
status: open

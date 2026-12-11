# Release fixture ledger

Date: 2026-11-21. This ledger separates local diagnostic fixtures from the
representative, rights-cleared acceptance material required by LAUNCH-01 and
the release runbook. No customer media is implicitly authorized.

## Existing verified cases

These tests ran in LAUNCH-00. See
[results.json](evidence/launch-00/results.json) and the full logs for commands.

| Case | Executed evidence | Exact scope |
| --- | --- | --- |
| Inclusive raw boundary | `hosted.test_uploads.UploadTests.test_decimal_boundary_streams_use_server_read_bytes` | Counts actual streamed 2,000,000,000 bytes and rejects 2,000,000,001 through the callable service. Sparse sink and accepting validator are test fixtures; these are not valid boundary videos or browser uploads. |
| Interrupted/incomplete stream | `hosted.test_uploads.UploadTests.test_exact_completion_and_read_errors_never_attach` | Broken/short/long streams never attach and preserve existing work; no remote multipart or restart durability claim. |
| Invalid raw/count/purpose | `hosted.test_uploads.UploadTests.test_invalid_count_purpose_length_and_occupied_source` | Wrong count, purpose, length and occupied source are rejected by the callable boundary. |
| Valid real media | `hosted.test_uploads.RealMediaTests.test_configured_video_upload_decodes_and_reopens` | Locally generated MPEG-4/AAC bytes pass configured FFmpeg validation and reopen in the in-memory service. |
| No audio | `hosted.test_uploads.RealMediaTests.test_audio_optional_and_no_duration_policy` | No-audio source passes fixture configuration with optional audio; production audio rules remain D-05. |
| Invalid/audio-only and unsupported media | `hosted.test_uploads.RealMediaTests.test_invalid_audio_only_unsupported_codec_container_and_required_audio` | Rejects according to explicit per-test configuration; does not approve production codecs. |
| Corrupt media and false audio metadata | `hosted.test_uploads.RealMediaTests.test_late_corruption_requires_decoding_beyond_first_frame`, `test_required_audio_must_contain_decodable_samples` | Full decode catches late corruption and missing decoded audio samples. |

The existing real-media suite creates color/sine fixtures with FFmpeg inside
temporary test directories and removes them on completion. They contain no
third-party recording, face, voice clone, music track or platform content.

## New local diagnostic pack

`tests/launch_fixtures.py` provides standalone `generate` and `verify` commands;
`tests/test_launch_fixtures.py` covers destination safety, unavailable tools,
media properties, evidence/digest tampering and explicit optional-speech failures.
The generator refuses any existing output, including symlinks/empty directories,
and any destination inside a Git worktree. It has no network fallback.
The final hardened suite has **24 tests passing without skips**; see
[fixture-tests-final.txt](evidence/launch-00/fixture-tests-final.txt) and
[final-checks.json](evidence/launch-00/final-checks.json). The initial 13-test run
is retained separately as historical evidence. The suite is now registered in
tests/demos.sh, the existing CI self-check entry point; full remote CI was not run.

Verification checks the manifest itself and the complete file index before
reading media/references, rejects indirect demuxers and outside/symlink paths,
enforces language and diagnostic-only flags, and detects broadened POSIX modes.
If required generation fails, private failure.json records the incomplete run
and recovery instructions. Retain it for diagnostics and choose a fresh output
directory; do not overwrite the failed directory or existing work.

The generated private pack is at:

```text
/private/var/folders/8y/c5tr4l3x2ds7l25n67tfv7mw0000gn/T/opencode/launch-00-fixtures-verified-9ddpuk6r/pack
```

It contains 11 verified files: two original scripts, five required media/invalid
cases, and EN/ID AIFF speech sources plus MP4 synthetic-speech clips. The local
voices were Samantha (English US) and Damayanti (Indonesian Indonesia). Independent
verification reran FFprobe, full FFmpeg decode, silence/non-silence checks and all
SHA-256/size checks; **11 files passed**. Language selection reflects installed
voice metadata, not speech-recognition or editorial evaluation.

Evidence: [manifest copy](evidence/launch-00/fixture-manifest.json),
[independent verification record](evidence/launch-00/fixture-verification.json),
[verification log](evidence/launch-00/fixtures-parent-verify.txt),
[generation result](evidence/launch-00/fixtures-generate.txt), and
[boundary/interruption rerun](evidence/launch-00/fixtures-boundary-and-interruption.txt).
Manifest SHA-256:
`44810cd1db8e9b7719cc058ed9536c195af1c943a45b5cea0838700588999c5c`.
No generated media is stored in the repository.
The final verifier rechecked the same 11-file pack unchanged, and the final CLI
also generated/verified a fresh seven-file non-speech pack. Its private location,
actual commands, source fingerprints and outcomes are recorded in
[final-checks.json](evidence/launch-00/final-checks.json); its manifest copy is
[fixture-manifest-fresh.json](evidence/launch-00/fixture-manifest-fresh.json).
The successful-speech regression uses deterministic 3.5-second local tone
substitutes and actual encoding/decode for both language paths; it verifies
duration preservation, without claiming ASR or semantic speech quality.

From the repository root, use the installed editor interpreter (or another
supported interpreter) to generate into a **new** private directory outside Git:

```sh
python3 tests/launch_fixtures.py generate /new/private/directory --speech
python3 tests/launch_fixtures.py verify /new/private/directory
python3 -m unittest discover -s tests -p test_launch_fixtures.py -v
```

The directory above is an illustrative destination to choose, not a required
system path. Its parent must exist. Omit `--speech` for the portable seven-file
negative/script pack. Requested speech that cannot run is recorded as
`unavailable` or `failed`; it does not become fake speech or an ASR transcript.
The recorded private pack is temporary and may be removed by system cleanup;
the generator, manifest and source scripts preserve its recipe and provenance.

Required roles are distinct: ordinary synthetic media, video with no audio
stream, silent audio, invalid bytes, interrupted/truncated transfer, EN/ID
original speech scripts and optional locally synthesized speech. Optional speech
failure must remain visible; a written script is not actual transcription.

All generated files belong in a new private directory outside the repository.
Do not write over an existing directory or commit media. Use synthetic references
only for plumbing and abstract-trait tests, never as proof of human talking-head
editing quality, face safety or authentic reference alignment.
The recorded macOS pack uses POSIX directory/file permissions 0700/0600.
POSIX mode checks do not qualify Windows ACL isolation; that remains unverified.

## Rights and purpose

- Original test scripts and FFmpeg-generated patterns/audio are created solely
  for these local diagnostic tests. No private media is read or uploaded.
- Installed system speech is an optional local diagnostic source. Record the
  actual voice/tool and failure state; do not infer a commercial distribution
  grant or hosted TTS/model selection from its presence.
- `raw_footage`, `style_reference` and separately authorized output assets retain
  separate purpose. Synthetic reference examples do not authorize copying a
  real creator's footage, sound, voice, identity or branding.
- A metadata/decode success qualifies only the stated fixture property. It does
  not certify commercial dependency rights, editorial judgment, stage approvals,
  account isolation, durable worker execution or production media policy.

## Acceptance material still required

| Material | Intake and evaluation requirement | Current state |
| --- | --- | --- |
| Representative English raw take | Explicitly authorized recording with hook, deliberate repetition, abandoned start/retake, meaningful detail and restoreable word/pause; original content and review expectations recorded privately. | Not supplied/authorized in this session. |
| Representative Indonesian raw take | Same purpose, with Indonesian speech and corresponding caption/conversation checks. | Not supplied/authorized in this session. |
| Reference set for each journey | 3-6 rights-cleared uploads plus trait instructions; approximately 10-15 latest Instagram route separately exercises approved access and actual coverage. | No real creator references retrieved or accepted. |
| Genuine exact-boundary video | Valid supported media of exactly 2,000,000,000 bytes, measured through a real browser/private-store path; one-byte-over case and interrupted recovery. | Not produced or transferred; sparse tests are supplemental only. |
| Output review | Owner or explicitly nominated reviewer assesses meaning, restored content, captions, scoped style traits, visuals, music/SFX and correction effort. | Evaluator proposal and unapproved quality criteria recorded in LAUNCH-00-baseline.md. |

For real material, record an opaque fixture ID, private location, owner/consent
evidence, authorized processing/purpose, language, media metadata, SHA-256,
expected editorial observations and the applicable retention decision. Keep
private recordings/transcripts/prompts out of git and ordinary test logs.
Do not reuse historical landing-page media or local customer libraries merely
because a file exists on this machine.

# LAUNCH-01 local upload path

A local, throwaway transport candidate for raw footage intake. It exists to answer
one question with evidence: can a real browser send one private video through a
loopback service that enforces the inclusive 2,000,000,000-byte limit, survives an
interrupted transfer, and publishes only after the same server-side media
validation the callable core already owns?

It is **not** the hosted application, a provider choice, a production media policy,
or an authorization design. Nothing here is imported by the editor at runtime. It
binds IPv4 loopback only, uses no cloud service, spends nothing, and deploys
nowhere.

## What it proves, and what it does not

Proves, when the recorded run passes: a real browser can create one opaque upload
session, stream a valid file at exactly the inclusive cap, be refused one byte
over, resume after a forced interruption from the server's acknowledged offset,
and reach one published object that the server validated with
`hosted.uploads.FFmpegValidator`. Recorded evidence can show one object per
accepted upload, none for rejected ones, and the received byte counts and
SHA-256 digests.

Does not prove: a provider, durable sessions or a queue across restarts, TLS,
multi-tenant sign-in, production media policy, retention or physical erasure,
resource qualification of validation at scale, or that this service is
production ready. Those stay in LAUNCH-01/02 and later packages.

## Files

| File | Role |
|---|---|
| `upload_common.py` | The one fixture media policy and fixture project capacity, shared by the server and the boundary builder. |
| `server.py` | Stdlib loopback server, resumable transport, token model, bounded long poll. Reuses `hosted.uploads.MAX_BYTES`, `MediaConfig`, `FFmpegValidator`, `PrivateLocalObjects` and the real identity, admission and project services. |
| `page.html` | Vanilla page with progress, cancel, automatic resume and a visible final state. No framework, no external asset. |
| `make_boundary_media.py` | Builds valid 1080x1920 H.264/AAC MOV files at exactly the cap and one byte over, with FFmpeg only, outside Git. |
| `test_upload_path.py` | Stdlib contracts for cap, resume, expiry, replay, invalid media, atomic publish, the long poll and the page boundary. |

## Build the boundary media

Pick a new private directory outside every Git worktree. It must not exist yet.

```sh
mkdir -p /path/to/private && chmod 700 /path/to/private
python3 hosted/spikes/upload_path/make_boundary_media.py /path/to/private/boundary-media
```

The build produces a small real encode (`base.mp4`), then copies it into
`exact-2000000000.mp4` and `over-2000000001.mp4`, appending one ISO-BMFF `free`
box to each so every byte count is exact. Both files probe and fully decode as
1080x1920 H.264 with AAC audio, and both pass `FFmpegValidator` with the spike's
fixture policy; the only difference an upload sees is the byte count. The script
refuses an existing destination, refuses a path inside Git, writes owner-only
files, records sizes, SHA-256 digests, stream evidence, tool versions and the
exact FFmpeg commands in `manifest.json`, and leaves media out of Git.

Disk: about 4 GB for both boundary files plus the base encode. Pass
`--cap 1500000 --seconds 2` for a fast local smoke check; the default is the real
boundary.

## Run the server

```sh
python3 hosted/spikes/upload_path/server.py --private-root /path/to/private/upload
```

It prints one JSON line with the loopback URL, the cap, the fixture media policy
and the scope, then serves the page at that URL. Open it, choose the exact
boundary file, and press Start upload. `--port 0` (the default) chooses a free
loopback port; pass a fixed port when a browser test needs one. `--ttl-minutes`
sets the upload session lifetime (default 15).

`--fault-drop-at BYTES` is a test-only hook: the first transfer is aborted as a
dropped connection once that many bytes have arrived, so the page's automatic
resume is exercised against the server's acknowledged offset. It is inert unless
the flag is passed, refuses non-positive values, and the acceptance record names
the run that used it.

The private root must be owned by you, must not be a symlink and must be outside
Git: the server refuses a root owned by another user, tightens an existing root to
`0700`, and creates `objects/` and `transport/` below it with the same mode. Staged transfer bytes live in
`transport/` while a session is open and are removed on publish, cancel, expiry
or rejection. Published objects live in `objects/` as immutable files and stay
there after the upload session expires.

Each session claims one fixture project, because the core accepts one source per
project. The fixture capacity is 100, so one process serves at most 100 sessions and
then answers `503 upload_unavailable`; a restart resets it. A session stuck in
`validating` is exempt from expiry, which is safe only because the fixture validator
has bounded probe and decode timeouts. One interruption costs at most one chunk
(16 MiB) of re-sent bytes.

Peak disk during one accepted upload is about twice the file size: the transport
copy is read once by the callable core into its own private staging file,
validated, and that staged file becomes the published object. That duplication
is the transport boundary this spike qualifies; no domain module was changed.

## HTTP contract

All routes are on the loopback origin. Every upload call presents the token as a
query parameter, which keeps the request readable in a browser test; it never
appears in a log line. Host and Origin are checked, and a foreign name is refused.

| Route | Purpose |
|---|---|
| `POST /api/uploads` | Body `{"bytes": N}`. Creates one session. Returns `upload_id`, the only `token` copy, `total` and `expires_at`. |
| `HEAD /api/uploads/<id>?token=...` | The server's acknowledged prefix in `Upload-Offset`, with `Upload-Length` and `Upload-Status`. |
| `PUT /api/uploads/<id>?token=...` | One chunk with `Content-Range: bytes start-end/total`. Appends only at the server offset; the body length must match the range. |
| `POST /api/uploads/<id>/complete?token=...` | Validates the complete staged file and publishes once. A retry after publish returns the same object with `"replay": true`. |
| `POST /api/uploads/<id>/cancel?token=...` | Cancels an unfinished session and removes its staged bytes. Refused while validation is in flight. |
| `GET /api/uploads/<id>?token=...` | The opaque status projection: `status`, `received_bytes`, `object_id`, `validation`. Nothing else. |
| `GET /api/uploads/<id>?token=...&wait=1` | The same projection as a bounded long poll: returns as soon as the session is terminal, otherwise after at most 600 seconds. |
| `GET /api/objects/<object_id>?token=...` | The published bytes, only for the token that published them and only until the session expires. `HEAD` returns the size. |

`Content-Range` accepts a real total or `*`. A range end past the cap is refused
with `file_too_large` even when the client declared a smaller total, because the
cap is checked against bytes the server would actually write. Wrong offsets are
refused with `409 offset_mismatch` and the true `Upload-Offset`, so a client
resumes from the server's answer instead of its own guess. A request whose body
ends early, or stops arriving for 20 seconds, is truncated back to the last
accepted offset and answered with `incomplete_body`, so no half chunk is ever
counted and the client resumes from the server offset.

Status values are `uploading`, `validating`, `published`, `rejected` and
`cancelled`. Validation is `accepted`, `rejected` or `null`. A media rejection is
also a terminal `rejected` session with `validation: "rejected"`.

## Token model

The token travels in a query string, which is acceptable only because the server
pins the `Host` header to loopback (a DNS-rebinding page therefore cannot reach it),
refuses a foreign `Origin`, and answers with `no-referrer`. The token is not a
cookie, so a cross-site request cannot carry it.

`POST /api/uploads` mints one 64-hex session id and one 256-bit URL-safe token.
The token is returned once, in that create response only, held by the caller, and
stored only as a SHA-256 digest; the server never writes it to a log, the private
directory, Git or any later response body. The token is scoped to exactly one
session and one purpose.

Unknown id, wrong token and expired session are the same `404 {"error":
"not_found"}` with no distinguishing body. Expiry removes the staged bytes and
answers the same way; it is not a different status a caller can probe. A
published session answers an exact completion replay with the same object id and
never creates a second object. A chunk after the session leaves `uploading`, or a
completion after cancellation, is refused without publishing. The published
object remains on the host after expiry, but the expired token no longer reaches
it; retention and deletion are host decisions this spike does not make.

The long poll is read-only and token-scoped. It cannot create, append, complete
or cancel anything, and it returns the same four fields whether it waited or
returned at once. The 600-second bound is a constant; the test suite uses a much
shorter bound so it never waits a real ten minutes.

## Media policy is a fixture

`server.py` composes `SPIKE_MEDIA` from `upload_common.py`:
`MediaConfig(containers=("mov",), video_codecs=("h264",), audio_codecs=("aac",),
require_audio=True, ...)`. That matches what `make_boundary_media.py` builds and is
fixture configuration only. It is not the product's selected container, codec,
audio or duration policy, and it is not a claim about what creators will send.

The local fixture account is composed through the real `Access`, `Admission` and
`Projects` services with in-memory adapters and a development test grant. Each
upload session claims a fresh project through `Projects`, because the callable
core accepts one source per project. An account-scoped fixture policy raises
local project capacity to 100 so repeated runs do not hit the one-project
early-access default. These are fixture compositions, not sign-in, admission
policy, multi-tenant authorization or a product capacity decision.

## Check

Run this from the repository root. No browser, FFmpeg, model, key or network
beyond loopback is required for the contracts; the validator is a fixture.

```sh
python3 -m unittest discover -s hosted/spikes/upload_path -p 'test_*.py' -v
bash -n tests/demos.sh
```

## Evidence

The parent acceptance run records one real Playwright upload at both boundaries,
a forced interruption followed by an automatic resume, and one validated
published object, under
`_bmad-output/specs/spec-kembar-early-access-launch/evidence/launch-01/upload-path/`.
Evidence records sizes, SHA-256 digests, offsets, timings and status codes only.
No media, token or private path belongs in Git or in that record.

## Parked by design

- Choosing a cloud object store, CDN, queue or managed upload service (D-02).
- TLS, a public bind, CORS for another origin, or any deployment.
- Durable sessions, offsets or objects across a restart.
- Multi-tenant accounts, quotas, signed URLs, presigned multipart or resumable
  protocol compatibility with a provider SDK.
- Production media policy, retention generations or physical erasure.
- Treating this README, a passing unit test or a synthetic boundary file as
  release acceptance.

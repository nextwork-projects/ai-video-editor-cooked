# LAUNCH-01 upload path: measured evidence

Date: 2026-11-22. Every number comes from `report.json`, written from two real
Chromium sessions (Playwright) against the local server, plus one transport-level
refusal. Loopback only: no cloud, no provider, no deployment, no customer media.

## What ran

`hosted/spikes/upload_path/server.py`, bound to `127.0.0.1`, composing the real
identity, admission, project and upload services, with the spike's fixture media
policy (`mov`, H.264, AAC, audio required) and the core's inclusive `MAX_BYTES`.
Sessions lived 15 minutes; the dropped run used `--fault-drop-at 600000000` and a
second port, so the two runs cannot share state.

Media came from `make_boundary_media.py`: a real 6.0 s 1080x1920 H.264/AAC encode
padded with an ISO-BMFF `free` box, which the demuxer skips, so the padded file
still decodes. `FFmpegValidator` accepted both files when they were built; the
per-file evidence and acceptances are in `report.json` under `media`.

| Run | Requests | Fault | Resumed at | Published |
|---|---|---|---|---|
| Exact boundary, uninterrupted | 120 PUT | none | n/a | 1 object, 2,000,000,000 bytes, mode `0400`, source SHA-256 |
| Exact boundary, connection dropped | 121 PUT | dropped at 600,834,048 | 587,202,560 | 1 object, 2,000,000,000 bytes, same SHA-256 |

The interrupted run is the point. The server aborted the request covering
`587,202,560-603,979,775` after 600,834,048 bytes, truncated that partial chunk
back to its start, and kept the session resumable. The page noticed, waited, asked
the server for its offset, and re-sent **that same range**. It did not restart from
zero: a clean run is 120 chunks, and the drop happened inside chunk 36, so a restart
would have shown 156 requests against the 121 observed. One interruption therefore
costs at most one chunk (16 MiB; 13.6 MiB here), which is the retry budget an
operator would size.

Both accepted runs published exactly one object per upload with the source hash and
left no transport files. Each upload produced **two** completion requests with one
object; the page issues one, so the second is the browser resending it, and the
server answered it from the published session. That the replay returns the same
object instead of creating another is asserted by the stdlib tests rather than
inferred from this count.

## Refusals

- **One byte over, from the browser:** choosing `over-2000000001.mp4` is refused
  before any request: "That file is too large." and Start stays disabled.
- **One byte over, from a lying client:** a session declared at 2,000,000,000 that
  sends `Content-Range: bytes 0-2000000000/2000000000` gets `413 file_too_large`,
  the session becomes `rejected`, `object_id` is null, zero bytes are kept, and no
  object appears. The ceiling is checked against the bytes the server would write.

## What this does not prove

The provider choice (D-02), TLS, durable sessions across a restart, multi-tenant
authorization, production media policy, retention and erasure, validation at
production scale, and deployment. Session state is in memory, and the token lives
only in the page, so the resume guarantee is "an interrupted connection in the same
page session": a reload or tab crash loses it, and the page warns before unloading.
Each session claims one fixture project, so the fixture's capacity (100) bounds a
process to 100 sessions; restarting clears it. A session stuck in `validating` is
exempt from expiry, which is safe only because the fixture validator has bounded
probe/decode timeouts.

## Reproduction

```sh
python3 hosted/spikes/upload_path/make_boundary_media.py /new/private/media
# the browser may only read inside the workspace, so copy for the test if needed
python3 hosted/spikes/upload_path/server.py --private-root /new/private/run --port 18480
# open the printed URL, choose exact-2000000000.mp4, press Start upload
# for the resume case add --fault-drop-at 600000000
```

Keep the private root owner-only and outside Git; the server refuses a root owned by
another user and tightens its mode to `0700`. Delete the run directory and the media
afterwards.

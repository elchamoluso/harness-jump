# harness2 (third-party code)

A few small portions of harness-jump are derived from Google Research's
[harness2](https://github.com/google-research/harness2), at commit
[`6868817`](https://github.com/google-research/harness2/tree/6868817518876de8fd170c6a8354daca273b6191)
(2026-11-01). harness2 is Copyright 2026 Google LLC and licensed under the Apache License,
Version 2.0. A copy of that license is in [`LICENSE`](LICENSE), in this folder.

| harness-jump file | What is derived | From | What changed |
|---|---|---|---|
| `lib/agentes/runmark.py` | The completion mark (`MARK`, `VERSION`, `mark_complete`, `read_mark`, `is_complete`), its JSON payload and the fingerprint it records (`inputs_fingerprint`, `tree_fingerprint`) | `harness2/core/runmark.py` | sha256 instead of sha1; atomic writes with fsync; hashing that does not follow symlinks and skips sensitive files; a strict check of the recorded inputs |
| `lib/agentes/surface.py` | The `SurfaceSpec` dataclass (the fields `name` to `hook_events`, and `subagent_requires_mode`) and `normalize_rel` | `harness2/core/tree.py`, `harness2/substrate/codex.py` | More fields of its own; surfaces of its own for Claude Code, agy and Codex, with their own values |
| `lib/agentes/envguard.py` | The name `SCRUB_ENV`, and the signature, docstring and first line of `scrub_env` | `harness2/config.py` | Per-channel keep lists and suffix matching instead of a set difference |

Each of those files says the same in its header. The derived portions remain under the Apache
License 2.0. Everything else in harness-jump, including its changes to these files, is under the
MIT License ([`LICENSE`](../../LICENSE) at the root). harness2 has no `NOTICE` file.

harness-jump is not affiliated with Google.

# Portions of this file (the name SCRUB_ENV, and the signature, docstring and first line of
# scrub_env) are derived from harness2/config.py in google-research/harness2
# (https://github.com/google-research/harness2, commit 6868817), Copyright 2026 Google LLC, licensed
# under the Apache License, Version 2.0 (third_party/harness2/LICENSE). Changed in 2026 for
# harness-jump: per-channel keep lists and suffix matching instead of a set difference.
"""Subprocess environment scrubbing to keep host credentials isolated from agent bridges/evals.

Adapted from Google Research's Harness2 (`harness2/config.py:scrub_env`): child processes
(bridges, eval runners, subagents) receive only the environment variables explicitly kept or
associated with their declared channel, never ambient host API tokens.
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

SCRUB_ENV = frozenset(
    {
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "GOOGLE_API_KEY",
        "GOOGLE_GENERATIVE_AI_API_KEY",
        "GEMINI_API_KEY",
        "GITHUB_TOKEN",
        "GH_TOKEN",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_BEARER_TOKEN_BEDROCK",
        "CLOUDFLARE_API_TOKEN",
        "SUPABASE_ACCESS_TOKEN",
        "VERCEL_TOKEN",
        "FIGMA_ACCESS_TOKEN",
        "JIRA_API_TOKEN",
        "SLACK_TOKEN",
        "DISCORD_TOKEN",
        "NOTION_TOKEN",
        "STRIPE_API_KEY",
        "DATABASE_URL",
    }
)

_SENSITIVE_SUFFIXES = (
    "_API_KEY",
    "_SECRET",
    "_SECRET_KEY",
    "_PRIVATE_KEY",
    "_ACCESS_TOKEN",
    "_API_TOKEN",
    "_TOKEN",
    "_PASSWORD",
    "_PASSWD",
)

CHANNEL_KEYS: Dict[str, Tuple[str, ...]] = {
    "codex": ("OPENAI_API_KEY",),
    "claude": ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL"),
    "agy": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
}


def channel_keys(channel: Optional[str]) -> Tuple[str, ...]:
    """Return allowed credential keys for a known channel name, or () if none/unknown."""
    if not channel:
        return ()
    return CHANNEL_KEYS.get(channel.strip().lower(), ())


def _is_sensitive_key(name: str) -> bool:
    upper = name.upper()
    if upper in SCRUB_ENV:
        return True
    return any(upper.endswith(suffix) for suffix in _SENSITIVE_SUFFIXES)


def scrub_env(
    base_env: Optional[Mapping[str, str]] = None,
    *,
    keep: Iterable[str] = (),
    channel: Optional[str] = None,
    scrub_patterns: bool = True,
) -> Dict[str, str]:
    """Return a clean copy of `base_env` (default `os.environ`) with sensitive host keys removed."""
    src = os.environ if base_env is None else base_env
    allowed = set(keep) | set(channel_keys(channel))
    out: Dict[str, str] = {}
    for k, v in src.items():
        if k in allowed:
            out[k] = v
            continue
        if k in SCRUB_ENV:
            continue
        if scrub_patterns and _is_sensitive_key(k):
            continue
        out[k] = v
    return out


def exec_scrubbed(argv: List[str]) -> int:
    """CLI handler for `agentes env-exec [--channel CH] [--keep VAR] -- <cmd...>`."""
    channel: Optional[str] = None
    keep: List[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            i += 1
            break
        if arg == "--channel" and i + 1 < len(argv):
            channel = argv[i + 1]
            i += 2
            continue
        if arg.startswith("--channel="):
            channel = arg.split("=", 1)[1]
            i += 1
            continue
        if arg == "--keep" and i + 1 < len(argv):
            keep.append(argv[i + 1])
            i += 2
            continue
        if arg.startswith("--keep="):
            keep.append(arg.split("=", 1)[1])
            i += 1
            continue
        break
    cmd = argv[i:]
    if not cmd:
        print("usage: agentes env-exec [--channel codex|claude|agy] [--keep VAR] -- <command...>", file=sys.stderr)
        return 2
    env = scrub_env(keep=keep, channel=channel)
    proc = subprocess.run(cmd, env=env)
    return proc.returncode

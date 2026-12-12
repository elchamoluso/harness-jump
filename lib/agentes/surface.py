# Portions of this file (the SurfaceSpec fields name to hook_events and subagent_requires_mode, and
# normalize_rel) are derived from harness2/core/tree.py and harness2/substrate/codex.py in
# google-research/harness2 (https://github.com/google-research/harness2, commit 6868817),
# Copyright 2026 Google LLC, licensed under the Apache License, Version 2.0
# (third_party/harness2/LICENSE). Changed in 2026 for harness-jump: fields of its own, and its own
# surfaces and values for Claude Code, agy and Codex.
"""Declarative SurfaceSpec registry for supported agent CLIs.

Derived in part from Google Research's harness2 (see the header above): all per-CLI
differences (instruction paths, byte caps, skill directory rules, hook events, MCP limits) live
as immutable data so shared generation, hook injection, and validation logic runs once.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, List, Optional, Tuple


@dataclass(frozen=True)
class SurfaceSpec:
    """Declarative capability and limit profile for one agent CLI surface."""

    name: str
    always_on: Tuple[str, ...]
    always_on_max: Optional[int]
    always_on_cap_reason: str
    skill_dir: str
    skill_name_rule: str
    hooks_file: Optional[str]
    hook_events: FrozenSet[str] = frozenset()
    hook_max_chars: Optional[int] = None
    hook_multi_chunk: bool = False
    mcp_tool_name_max: Optional[int] = None
    supports_folder_mcp: bool = False
    supports_native_memory_symlink: bool = False
    project_root_markers: Tuple[str, ...] = ()
    subagent_dir: str = "sub_agents"
    subagent_requires_mode: bool = False
    global_rules_file: str = ""
    always_on_default_max: Optional[int] = None   # el tope si nadie lo sube (Codex: 32 KiB sin project_doc_max_bytes)
    always_on_cascade: bool = False               # True: el tope es de la suma de los AGENTS.md hasta la carpeta


CLAUDE_SURFACE = SurfaceSpec(
    name="claude",
    always_on=("CLAUDE.md", "AGENTS.md"),
    always_on_max=None,
    always_on_cap_reason="CLAUDE.md points to AGENTS.md via @AGENTS.md with claude-md-and-agents-md enabled.",
    skill_dir=".claude/skills",
    skill_name_rule="optional",
    hooks_file=".claude/settings.json",
    hook_events=frozenset({
        "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure",
        "PermissionRequest", "Notification", "SubagentStart", "SubagentStop", "Stop", "PreCompact", "SessionEnd",
    }),
    hook_max_chars=10_000,
    hook_multi_chunk=False,
    mcp_tool_name_max=None,
    supports_folder_mcp=True,
    supports_native_memory_symlink=True,
    project_root_markers=(".git",),
    subagent_dir=".claude/agents",
    subagent_requires_mode=False,
    global_rules_file="~/.claude/CLAUDE.md",
)

CODEX_SURFACE = SurfaceSpec(
    name="codex",
    always_on=("AGENTS.md",),
    always_on_max=256 * 1024,
    always_on_cap_reason="Codex truncates AGENTS.md silently at 32 KiB unless project_doc_max_bytes is raised to 256 KiB.",
    skill_dir=".codex/skills",
    skill_name_rule="optional",
    hooks_file=".codex/hooks.json",
    hook_events=frozenset({
        "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PermissionRequest", "PreCompact", "Stop",
    }),
    hook_max_chars=120_000,
    hook_multi_chunk=False,
    mcp_tool_name_max=None,
    supports_folder_mcp=False,
    supports_native_memory_symlink=False,
    project_root_markers=(".git", "memoria/MEMORY.md", ".claude/memory/MEMORY.md"),
    subagent_dir="sub_agents",
    subagent_requires_mode=False,
    global_rules_file="~/.codex/AGENTS.md",
    always_on_default_max=32 * 1024,
    always_on_cascade=True,
)

AGY_SURFACE = SurfaceSpec(
    name="agy",
    always_on=("AGENTS.md",),
    always_on_max=24_000,
    always_on_cap_reason="Antigravity CLI truncates per-file instruction files beyond 24,000 bytes and does not walk parent non-git folders.",
    skill_dir=".gemini/skills",
    skill_name_rule="must_match",
    hooks_file=".gemini/config/hooks.json",
    hook_events=frozenset({"SessionStart", "PreToolUse", "PostToolUse", "Stop"}),
    hook_max_chars=45_000,
    hook_multi_chunk=True,
    mcp_tool_name_max=64,
    supports_folder_mcp=False,
    supports_native_memory_symlink=False,
    project_root_markers=(".git",),
    subagent_dir="sub_agents",
    subagent_requires_mode=False,
    global_rules_file="~/.gemini/AGENTS.md",
)

SURFACES: Dict[str, SurfaceSpec] = {
    "claude": CLAUDE_SURFACE,
    "codex": CODEX_SURFACE,
    "agy": AGY_SURFACE,
}

ACTIVE_CLI_SURFACES: Tuple[str, ...] = ("claude", "agy", "codex")


def get_surface(name: str) -> SurfaceSpec:
    """Return the SurfaceSpec for a CLI name or raise KeyError if unknown."""
    key = (name or "").strip().lower()
    if key not in SURFACES:
        raise KeyError(f"Unknown CLI surface: {name!r} (available: {', '.join(sorted(SURFACES))})")
    return SURFACES[key]


def list_surfaces() -> List[SurfaceSpec]:
    """Return all registered SurfaceSpecs in deterministic order."""
    return [SURFACES[k] for k in ("claude", "agy", "codex")]


def normalize_rel(rel: str) -> str:
    """Normalize a relative harness path and reject path traversal or absolute paths."""
    cleaned = str(rel).strip().replace("\\", "/")
    if cleaned.startswith("/") or ".." in cleaned.split("/"):
        raise ValueError(f"path escapes the harness: {rel!r}")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.strip("/")


def format_surfaces_table() -> str:
    """Human-readable summary table of registered CLI SurfaceSpecs."""
    lines = ["SURFACE    ALWAYS-ON MAX   HOOK MAX    MULTI-CHUNK  FOLDER-MCP  MEM-LINK  SUBAGENT-MODE"]
    lines.append("-" * len(lines[0]))
    for spec in list_surfaces():
        ao = f"{spec.always_on_max:,} B" if spec.always_on_max else "unlimited"
        hm = f"{spec.hook_max_chars:,} ch" if spec.hook_max_chars else "—"
        lines.append(
            f"{spec.name:<10} {ao:<15} {hm:<11} "
            f"{'yes' if spec.hook_multi_chunk else 'no':<12} "
            f"{'yes' if spec.supports_folder_mcp else 'no':<11} "
            f"{'yes' if spec.supports_native_memory_symlink else 'no':<9} "
            f"{'required' if spec.subagent_requires_mode else 'optional'}"
        )
    return "\n".join(lines)

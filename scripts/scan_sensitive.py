#!/usr/bin/env python3
"""Scan the repository tree for private data that should not be public.

The scan looks for local home paths, internal hostnames, private or
Tailscale-style addresses, machine names, secrets, chat-log markers, and
unsanitized network-capture fields. Matches are reported by path, line, and
rule name. Secret values are never printed.

Usage:
    python3 scripts/scan_sensitive.py
    python3 scripts/scan_sensitive.py --root .
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP_DIR_NAMES = {".git", "__pycache__", ".venv", "node_modules"}
TEXT_SUFFIXES = {
    ".css",
    ".csv",
    ".html",
    ".har",
    ".js",
    ".json",
    ".md",
    ".py",
    ".svg",
    ".txt",
    ".yml",
    ".yaml",
    ".gitignore",
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}

# Built from pieces so this file does not match its own rules.
HOME_USERS = "/" + "Users" + "/"
HOME_HOME = "/" + "home" + "/"
HOME_VOLUMES = "/" + "Volumes" + "/"
WIN_USERS = "\\" + "Users" + "\\"
TS_NET = "." + "ts" + "." + "net"
TAILSCALE_IFACE = "tail" + "scale" + "0"
MACHINE = "mac" + "mini"
PRIVATE_KEY = "BEGIN " + "PRIVATE KEY"
OPENSSH_KEY = "BEGIN " + "OPENSSH PRIVATE KEY"
CHAT_LOG = "chat" + " log"
CONVERSATION_TRANSCRIPT = "conversation " + "transcript"
CLAUDE_TRANSCRIPT = "claude " + "transcript"

SAMPLE_EMAIL_DOMAINS = {"example.com", "example.org", "site.io", "b.co"}
ALLOW_TRANSCRIPT_PATHS = {
    "01-trace-a-real-website/screenshots/dns-a-record-transcript.png",
}
INTERNAL_NOTE = "internal " + "note"
DO_NOT_PUBLISH = "do not " + "publish"
INTERNAL_ONLY = "internal " + "only"
FLAG_WORD = "confi" + "dential"

RULES = [
    ("local_home_path", re.compile(re.escape(HOME_USERS) + r"[A-Za-z0-9._-]+")),
    ("local_home_path", re.compile(re.escape(HOME_HOME) + r"[A-Za-z0-9._-]+")),
    ("local_volume_path", re.compile(re.escape(HOME_VOLUMES) + r"[A-Za-z0-9._-]+")),
    ("local_windows_home", re.compile(r"[A-Za-z]:" + re.escape(WIN_USERS) + r"[^\\/:*?\"<>|\r\n]+")),
    ("tailscale_name", re.compile(re.escape(TAILSCALE_IFACE), re.I)),
    ("tailscale_name", re.compile(r"[A-Za-z0-9.-]+" + re.escape(TS_NET), re.I)),
    ("internal_machine_name", re.compile(re.escape(MACHINE), re.I)),
    (
        "cgnat_or_tailscale_ip",
        re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2}\b"),
    ),
    ("private_ip", re.compile(r"\b10(?:\.\d{1,3}){3}\b")),
    ("private_ip", re.compile(r"\b192\.168(?:\.\d{1,3}){2}\b")),
    ("private_ip", re.compile(r"\b172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}\b")),
    ("private_key", re.compile(re.escape(PRIVATE_KEY))),
    ("private_key", re.compile(re.escape(OPENSSH_KEY))),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("github_token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("internal_hostname", re.compile(r"\b[A-Za-z0-9-]+\.(?:internal|local|lan)\b", re.I)),
    (
        "personal_phone",
        re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    ),
    (
        "internal_note",
        re.compile(
            r"(?i)\b(?:"
            + re.escape(INTERNAL_NOTE)
            + r"|"
            + re.escape(DO_NOT_PUBLISH)
            + r"|"
            + re.escape(INTERNAL_ONLY)
            + r"|"
            + re.escape(FLAG_WORD)
            + r")\b"
        ),
    ),
    (
        "chat_log_marker",
        re.compile(
            r"(?i)\b(?:"
            + re.escape(CHAT_LOG)
            + r"|"
            + re.escape(CONVERSATION_TRANSCRIPT)
            + r"|"
            + re.escape(CLAUDE_TRANSCRIPT)
            + r")\b"
        ),
    ),
    (
        "chrome_extension_id",
        re.compile(r"chrome-extension://(?!<ad-blocker-extension>)[a-p]{32}"),
    ),
]

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.suffix.lower() in {".pyc", ".pyo"}:
            continue
        yield path


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def scan_text(path: Path, root: Path, text: str) -> list[str]:
    findings = []
    relative = rel(path, root)
    for line_no, line in enumerate(text.splitlines(), 1):
        for rule, pattern in RULES:
            if pattern.search(line):
                findings.append(f"{relative}:{line_no}:{rule}")
        for match in EMAIL_RE.finditer(line):
            domain = match.group(1).lower()
            if domain not in SAMPLE_EMAIL_DOMAINS:
                findings.append(f"{relative}:{line_no}:personal_email")
    return findings


def scan_har(path: Path, root: Path, text: str) -> list[str]:
    findings = []
    relative = rel(path, root)
    try:
        har = json.loads(text)
    except json.JSONDecodeError:
        findings.append(f"{relative}:0:har_invalid_json")
        return findings

    entries = har.get("log", {}).get("entries", [])
    for index, entry in enumerate(entries):
        request = entry.get("request") or {}
        response = entry.get("response") or {}
        if request.get("cookies"):
            findings.append(f"{relative}:entry{index}:har_request_cookies")
        if response.get("cookies"):
            findings.append(f"{relative}:entry{index}:har_response_cookies")
        content = response.get("content") or {}
        if content.get("text"):
            findings.append(f"{relative}:entry{index}:har_response_body")
        for header in list(request.get("headers") or []) + list(response.get("headers") or []):
            name = str(header.get("name") or "")
            value = str(header.get("value") or "")
            lowered = name.lower()
            if lowered in {"cookie", "set-cookie"} and value:
                findings.append(f"{relative}:entry{index}:har_cookie_header")
            if lowered == "authorization" and value:
                findings.append(f"{relative}:entry{index}:har_authorization_header")

    return findings


def scan_filename(path: Path, root: Path) -> list[str]:
    relative = rel(path, root)
    lowered = path.name.lower()
    if relative in ALLOW_TRANSCRIPT_PATHS:
        return []
    if "transcript" in lowered or "chat-log" in lowered or "chat_log" in lowered:
        return [f"{relative}:0:chat_or_transcript_file"]
    return []


def scan_file(path: Path, root: Path) -> list[str]:
    suffix = path.suffix.lower()
    name = path.name.lower()
    findings = scan_filename(path, root)
    if suffix in IMAGE_SUFFIXES:
        data = path.read_bytes()
        text = data.decode("latin-1", errors="replace")
        findings.extend(scan_text(path, root, text))
        return findings

    if suffix in TEXT_SUFFIXES or name in {".gitignore", "sha256sums", "license"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        findings.extend(scan_text(path, root, text))
        if suffix == ".har" or name.endswith(".har"):
            findings.extend(scan_har(path, root, text))
        return findings

    # Unknown files: scan decoded text so a stray log cannot slip through.
    data = path.read_bytes()
    if b"\x00" in data[:1024]:
        text = data.decode("latin-1", errors="replace")
    else:
        text = data.decode("utf-8", errors="replace")
    findings.extend(scan_text(path, root, text))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root to scan")
    args = parser.parse_args()
    root = Path(args.root).resolve()

    findings: list[str] = []
    for path in iter_files(root):
        findings.extend(scan_file(path, root))

    # Keep reports stable and free of matched values.
    unique = sorted(set(findings))
    if unique:
        print("Sensitive-pattern scan failed:")
        for item in unique:
            print(f"  {item}")
        print(f"{len(unique)} finding(s). Matched values are omitted.")
        return 1

    print("Sensitive-pattern scan passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

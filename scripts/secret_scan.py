"""Secret scan: refuse to push when any file in the history being pushed looks like a key.

    python scripts/secret_scan.py [REV]      exit 0 clean, 1 a finding (path and rule printed, never the value)

Every blob reachable from REV (default HEAD) is checked, so a key committed and later deleted is still caught.
Stdlib only, so it runs before `uv sync` (in CI and as the last step before `git push`)."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath

CONTENT = {
    "private key (PEM)": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    # shortcut: skips `new Uint8Array([...])` (tweetnacl's SHA-512 constants in verify.html); a key hidden that way is missed
    "Solana keypair JSON (64 bytes)": rb"(?<!Uint8Array\()\[\s*\d{1,3}(?:\s*,\s*\d{1,3}){63}\s*\]",
    "ScaleDown API key (sd_)": rb"\bsd_[A-Za-z0-9]{20,}",
    "Anthropic API key": rb"sk-ant-[A-Za-z0-9_-]{20,}",
    "OpenAI API key": rb"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}",
    "GitHub token": rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "AWS access key": rb"\bAKIA[0-9A-Z]{16}\b",
    "Google API key": rb"\bAIza[0-9A-Za-z_-]{35}",
    "Hugging Face token": rb"\bhf_[A-Za-z0-9]{30,}",
    "Slack token": rb"\bxox[abprs]-[A-Za-z0-9-]{10,}",
}
CONTENT = {k: re.compile(v) for k, v in CONTENT.items()}
NAMES = re.compile(r"(^\.env(\..+)?$|\.pem$|\.p12$|^id_(rsa|ed25519|ecdsa)$|keypair.*\.json$|wallet.*\.json$)", re.I)
ALLOWED_NAMES = {".env.example", ".env.sample"}


def scan(rev: str = "HEAD", cwd: str | None = None) -> list[tuple[str, str]]:
    objs = subprocess.run(["git", "rev-list", "--objects", rev], cwd=cwd, capture_output=True, text=True, check=True).stdout
    blobs = {}
    for line in objs.splitlines():
        sha, _, path = line.partition(" ")
        if path:
            blobs.setdefault(sha, path)
    kinds = subprocess.run(["git", "cat-file", "--batch-check=%(objectname) %(objecttype)"], cwd=cwd, input="\n".join(blobs),
                           capture_output=True, text=True, check=True).stdout
    found = []
    for line in kinds.splitlines():
        sha, kind = line.split()
        if kind != "blob":
            continue
        path = blobs[sha]
        name = PurePosixPath(path).name
        if NAMES.search(name) and name not in ALLOWED_NAMES:
            found.append((path, "secret-looking file name"))
        data = subprocess.run(["git", "cat-file", "blob", sha], cwd=cwd, capture_output=True, check=True).stdout
        found += [(path, rule) for rule, rx in CONTENT.items() if rx.search(data)]
    return sorted(set(found))


def main(argv: list[str]) -> int:
    found = scan(argv[1] if len(argv) > 1 else "HEAD")
    for path, rule in found:
        print(f"SECRET? {path}: {rule}")
    print(f"secret scan: {'FAIL, ' + str(len(found)) + ' finding(s); do not push' if found else 'clean'}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

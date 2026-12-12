"""The secret scan finds a Solana keypair, a .env and an sd_ key anywhere in history, and passes a clean repo."""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from secret_scan import SHA512_IV, scan  # noqa: E402


def git(repo, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True, capture_output=True)


def test_scan_catches_keys_even_after_deletion(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "ok.py").write_text("print('hello')  # sd_ prefix alone is fine\n")
    (tmp_path / "web" / "vendor").mkdir(parents=True)
    nacl = "var cr=new Uint8Array(" + str(SHA512_IV) + ");var k={secretKey:n};\n"   # tweetnacl's SHA-512 IV table
    (tmp_path / "web" / "vendor" / "nacl.min.js").write_text(nacl)
    git(tmp_path, "add", "."); git(tmp_path, "commit", "-qm", "clean")
    assert scan(cwd=str(tmp_path)) == []
    (tmp_path / "w.json").write_text(json.dumps(list(os.urandom(64))))
    (tmp_path / "k.js").write_text("var cr=new Uint8Array(" + str(list(os.urandom(64))) + ");\n")   # a key in the IV's shape is still a key
    (tmp_path / "other.js").write_text(nacl)   # the real IV outside tweetnacl's files is still flagged
    fake = SHA512_IV[:8] + list(os.urandom(56))   # the IV's first 8 bytes, then a key
    (tmp_path / "web" / "vendor" / "nacl.min.js").write_text(nacl + "var k2=new Uint8Array(" + str(fake) + ");\n")
    (tmp_path / "s.json").write_text('{"secret' + 'Key":"abc"}')   # split so this test file is not itself a finding
    (tmp_path / ".env").write_text("X=1\n")
    (tmp_path / "c.py").write_text("KEY = 'sd_" + "a1B2c3D4e5F6g7H8i9J0k1'\n")
    git(tmp_path, "add", "."); git(tmp_path, "commit", "-qm", "oops")
    git(tmp_path, "rm", "-q", "w.json", ".env", "c.py"); git(tmp_path, "commit", "-qm", "deleted")
    rules = {(p, r) for p, r in scan(cwd=str(tmp_path))}
    assert ("w.json", "Solana keypair JSON (64 bytes)") in rules
    assert (".env", "secret-looking file name") in rules
    assert ("c.py", "ScaleDown API key (sd_)") in rules
    assert ("k.js", "Solana keypair JSON (64 bytes)") in rules
    assert ("s.json", "secretKey field with a value") in rules
    assert ("other.js", "Solana keypair JSON (64 bytes)") in rules
    assert ("web/vendor/nacl.min.js", "Solana keypair JSON (64 bytes)") in rules
    assert scan("HEAD~2", cwd=str(tmp_path)) == []   # the IV alone in nacl.min.js stays clean

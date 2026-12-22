#!/usr/bin/env bash
# Keep the two os-medusa fork pins in sync with their `main` branches.
#
# Only packaging/cutefish-compositor/PKGBUILD (os-medusa/cutefish-compositor)
# and packaging/cutefish-settings/PKGBUILD (os-medusa/settings) are updated.
# Every other package stays on its official upstream pin.
#
# Both the full commit pin and pkgver change together: the build workflow
# reuses a cached package when pkgver/pkgrel are unchanged. pkgver gains an
# increasing numeric serial before the short hash (1.0.ref3b5b73 ->
# 1.0.1.r<new hash>), so it is always greater than the old version even when
# the new commit hash sorts lower. pkgrel is reset to 1.
#
# Interface:
#   ci/bump-pins.sh
# Environment:
#   DRY_RUN=1       print planned updates without writing files
#   GH_TOKEN=...    optional GitHub API token (raises rate limit)
#   GITHUB_OUTPUT   optional file; receives changed=true|false
# Output:
#   per-fork status lines and a final "changed=true|false"
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DRY_RUN="${DRY_RUN:-0}"
CHANGED=false

api_get() {
  local url="$1"
  local args=(-fsS --max-time 30 -H 'Accept: application/vnd.github+json'
    -H 'User-Agent: cutefish-arch-bump-pins')
  if [ -n "${GH_TOKEN:-}" ]; then
    args+=(-H "Authorization: Bearer ${GH_TOKEN}")
  fi
  curl "${args[@]}" "$url" 2>/dev/null || true
}

latest_main_sha() {
  local owner_repo="$1"
  api_get "https://api.github.com/repos/${owner_repo}/commits/main" \
    | python3 -c 'import json, sys
try:
    d = json.load(sys.stdin)
    sha = d.get("sha", "")
    if isinstance(sha, str) and len(sha) == 40 and all(c in "0123456789abcdef" for c in sha):
        print(sha)
except Exception:
    pass' 2>/dev/null || true
}

# Only these forks are ever touched.
TARGETS=(
  "cutefish-compositor|os-medusa/cutefish-compositor"
  "cutefish-settings|os-medusa/settings"
)

for entry in "${TARGETS[@]}"; do
  pkg="${entry%%|*}"
  owner_repo="${entry#*|}"
  pkgfile="$ROOT/packaging/$pkg/PKGBUILD"

  [ -f "$pkgfile" ] || { echo "$pkg: PKGBUILD missing, skipping"; continue; }

  printf '%-34s %s @ main\n' "$pkg" "$owner_repo"

  parsed=$(python3 - "$pkgfile" "$owner_repo" <<'PY'
import re, sys
path, expected = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8", errors="replace").read()
m = re.search(r'git\+https://github\.com/([^\s"\']+?)(?:\.git)?#commit=([0-9a-f]{40})', text)
if not m:
    sys.exit(0)
owner_repo, pin = m.group(1), m.group(2)
if owner_repo != expected:
    print("MISMATCH|" + owner_repo + "|" + pin)
else:
    print("OK|" + pin)
PY
  )

  case "$parsed" in
    OK\|*)
      pin="${parsed#OK|}"
      ;;
    MISMATCH\|*)
      actual="${parsed#MISMATCH|}"
      actual="${actual%%|*}"
      echo "  source points at ${actual} (expected ${owner_repo}), skipping"
      continue
      ;;
    *)
      echo "  no GitHub commit pin found, skipping"
      continue
      ;;
  esac

  latest=$(latest_main_sha "$owner_repo")
  if [ "${#latest}" -ne 40 ]; then
    echo "  could not resolve ${owner_repo} main, skipping"
    continue
  fi

  if [ "$latest" = "$pin" ]; then
    echo "  up to date (${pin:0:8})"
    continue
  fi

  echo "  NEW: ${latest:0:8} (was ${pin:0:8})"
  if [ "$DRY_RUN" = "1" ]; then
    continue
  fi

  newver=$(python3 - "$pkgfile" "$owner_repo" "$pin" "$latest" <<'PY'
import os, re, stat, sys, tempfile
path, expected, old, new = sys.argv[1:5]
text = open(path, encoding="utf-8", errors="replace").read()

m = re.search(r'git\+https://github\.com/([^\s"\']+?)(?:\.git)?#commit=([0-9a-f]{40})', text)
if not m or m.group(1) != expected or m.group(2) != old:
    sys.exit("commit pin changed while updating")

mver = re.search(r'^pkgver=([^\n]+)$', text, re.M)
if not mver:
    sys.exit("pkgver line not found")
oldver = mver.group(1).strip()

# 1.0.r<hex> or 1.0.<serial>.r<hex>: move the numeric serial forward so the
# new pkgver is always greater, regardless of how the new hash sorts.
mv = re.match(r'^(\d+\.\d+)(?:\.(\d+))?\.r[0-9a-f]{7,40}$', oldver)
if not mv:
    sys.exit("unexpected pkgver format: " + oldver)
base = mv.group(1)
serial = int(mv.group(2) or 0) + 1
newver = f"{base}.{serial}.r{new[:8]}"

updated = text.replace("#commit=" + old, "#commit=" + new, 1)
if updated == text:
    sys.exit("commit pin replacement failed")
updated, n = re.subn(r'^pkgver=[^\n]+$', 'pkgver=' + newver, updated, count=1, flags=re.M)
if n != 1:
    sys.exit("pkgver replacement failed")
updated = re.sub(r'^pkgrel=[0-9]+', 'pkgrel=1', updated, count=1, flags=re.M)
updated = updated.replace("\r\n", "\n")

directory = os.path.dirname(os.path.abspath(path))
mode = stat.S_IMODE(os.stat(path).st_mode)
fd, tmp = tempfile.mkstemp(prefix=".PKGBUILD.", dir=directory, text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(updated)
    os.chmod(tmp, mode)
    os.replace(tmp, path)
except Exception:
    try:
        os.unlink(tmp)
    except OSError:
        pass
    raise
print(newver)
PY
  )
  echo "  bumped to pkgver=${newver}"
  CHANGED=true
done

if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "changed=${CHANGED}" >> "$GITHUB_OUTPUT"
fi
echo "changed=${CHANGED}"
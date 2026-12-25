#!/usr/bin/env bash
set -euo pipefail
source ci/packages.sh
python3 ci/verify-display-release.py incoming/status.tsv
export GNUPGHOME
GNUPGHOME=$(mktemp -d /dev/shm/cutefish.XXXXXXXX)
trap 'gpgconf --kill all; rm -rf "$GNUPGHOME"' EXIT
gpg --dearmor <ci/cutefish-key.asc >"$GNUPGHOME/public.gpg"
mkdir -p site/x86_64
cp ci/cutefish-key.asc install.sh ci/index.html site/
revision=$(git rev-parse HEAD)
exec 3<incoming/status.tsv
for pkg in "${packages[@]}"; do
  IFS=$'\t' read -r name state file <&3
  [[ $name == "$pkg" ]]
  case $state in
    failed|fallback)
      echo "::warning::$pkg: $state"
      printf '* %s: %s\n' "$pkg" "$state" >>"${GITHUB_STEP_SUMMARY:-/dev/stdout}"
      revision=incomplete
      [[ $state != failed ]] || continue
      ;;
    built|cached) [[ $file == "$(filename "$pkg")" ]] ;;
    *) exit 1 ;;
  esac
  [[ $file == "$pkg-"*.pkg.tar.zst && $file != */* ]]
  cp "incoming/$file" site/x86_64/
  if [[ $state != built ]]; then
    gpgv --keyring "$GNUPGHOME/public.gpg" "incoming/$file.sig" "incoming/$file"
    cp "incoming/$file.sig" site/x86_64/
  fi
done
exec 3<&-
printf '%s\n' "$revision" >site/revision
cd site/x86_64
compgen -G '*.pkg.tar.zst' >/dev/null
docker run --rm --network none -v "$PWD:/repo" -w /repo archlinux:base \
  bash -ec 'repo-add -q cutefish.db.tar.gz ./*.pkg.tar.zst'
printf '%s' "$SIGNING_KEY" | gpg --batch --import
unset SIGNING_KEY
for file in ./*.pkg.tar.zst cutefish.db.tar.gz cutefish.files.tar.gz; do
  if [[ ! -f $file.sig ]]; then
    gpg --batch --local-user "$key_fingerprint!" --detach-sign "$file"
  fi
  gpgv --keyring "$GNUPGHOME/public.gpg" "$file.sig" "$file"
done
for name in cutefish.db cutefish.files; do
  cp --remove-destination "$name.tar.gz" "$name"
  cp "$name.tar.gz.sig" "$name.sig"
done

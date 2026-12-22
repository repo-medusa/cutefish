#!/usr/bin/env bash
set -euo pipefail
source ci/packages.sh
fingerprint=DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF
export GNUPGHOME
GNUPGHOME=$(mktemp -d /dev/shm/cutefish.XXXXXXXX)
trap 'gpgconf --kill all; rm -rf "$GNUPGHOME"' EXIT
gpg --dearmor <ci/cutefish-key.asc >"$GNUPGHOME/public.gpg"
mkdir -p site/x86_64
cp ci/cutefish-key.asc install.sh ci/index.html site/
git rev-parse HEAD >site/revision
for pkg in "${packages[@]}"; do
  file=$(filename "$pkg")
  cp "incoming/$file" site/x86_64/
  if [[ -f incoming/$file.sig ]]; then
    cp "incoming/$file.sig" site/x86_64/
  fi
done
cd site/x86_64
docker run --rm --network none -v "$PWD:/repo" -w /repo archlinux:base \
  bash -ec 'repo-add -q cutefish.db.tar.gz ./*.pkg.tar.zst'
printf '%s' "$SIGNING_KEY" | gpg --batch --import
unset SIGNING_KEY
for file in ./*.pkg.tar.zst cutefish.db.tar.gz cutefish.files.tar.gz; do
  if [[ ! -f $file.sig ]]; then
    gpg --batch --local-user "$fingerprint!" --detach-sign "$file"
  fi
  gpgv --keyring "$GNUPGHOME/public.gpg" "$file.sig" "$file"
done
for name in cutefish.db cutefish.files; do
  cp --remove-destination "$name.tar.gz" "$name"
  cp "$name.tar.gz.sig" "$name.sig"
done

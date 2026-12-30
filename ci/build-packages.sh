#!/usr/bin/env bash
set -euo pipefail
cd /src
source ci/packages.sh
pacman -Syu --needed --noconfirm base-devel sudo git python zstd
useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/builder
chmod 440 /etc/sudoers.d/builder
printf '\nOPTIONS+=(!debug)\n' >>/etc/makepkg.conf
install -d -o builder -g builder /home/builder/pkgs
gpg --dearmor <ci/cutefish-key.asc >/tmp/repository.gpg
url=https://repo-medusa.github.io/cutefish/x86_64

fetch_signed() {
  local file=$1
  curl -fsS "$url/$file.sig" -o "/tmp/$file.sig" &&
    curl -fsS "$url/$file" -o "/tmp/$file" &&
    gpgv --keyring /tmp/repository.gpg "/tmp/$file.sig" "/tmp/$file"
}

declare -A previous=()
if fetch_signed cutefish.db; then
  bsdtar -xOf /tmp/cutefish.db '*/desc' | awk '
    /^%FILENAME%$/ { getline file }
    /^%NAME%$/ { getline name; print name, file }
  ' >/tmp/previous
  while read -r name file; do
    previous[$name]=$file
  done </tmp/previous
fi

install_package() {
  local pkg=$1 archive=$2
  [[ $(pacman -Qqp "$archive") == "$pkg" ]] || return 1
  # The test compositor installs the same paths as the official one.
  # Keep the official package installed for other build dependencies.
  [[ $pkg == cutefish-compositor-test ]] || pacman -U --noconfirm "$archive"
}

reuse() {
  local pkg=$1 file=$2
  [[ $file == "$pkg-"*.pkg.tar.zst && $file != */* ]] &&
    fetch_signed "$file" &&
    cp "/tmp/$file" /home/builder/pkgs/ &&
    install_package "$pkg" "/home/builder/pkgs/$file"
}

build() {
  local pkg=$1 file=$2
  cp -r "packaging/$pkg" /home/builder/ &&
    chown -R builder:builder "/home/builder/$pkg" &&
    (cd "/home/builder/$pkg" && sudo -u builder env PKGDEST=/home/builder/pkgs \
      makepkg --syncdeps --noconfirm --nocheck) &&
    install_package "$pkg" "/home/builder/pkgs/$file"
}

published=0
for pkg in "${packages[@]}"; do
  echo "::group::$pkg"
  file=$(filename "$pkg") || file=
  old=${previous[$pkg]:-}
  state=failed
  if [[ ${INCREMENTAL:-} == true && -n $file && $file == "$old" ]] && reuse "$pkg" "$old"; then
    state=cached
  elif [[ -n $file ]] && build "$pkg" "$file"; then
    state=built
  elif [[ -n $old ]] && reuse "$pkg" "$old"; then
    state=fallback
    file=$old
    echo "::warning::$pkg failed; retaining signed $old"
  fi
  if [[ $state == failed ]]; then
    echo "::warning::$pkg unavailable; continuing with independent packages"
  else
    cp "/home/builder/pkgs/$file" /out/
    if [[ $state != built ]]; then
      cp "/tmp/$file.sig" /out/
    fi
    published=$((published+1))
  fi
  printf '%s\t%s\t%s\n' "$pkg" "$state" "$file" >>/out/status.tsv
  pacman -Scc --noconfirm
  rm -rf "/home/builder/$pkg"
  echo "::endgroup::"
done
python ci/verify-display-release.py --installed \
  --test-package "/out/$(filename cutefish-compositor-test)" /out/status.tsv
(( published > 0 )) || { echo "::error::No packages to publish"; exit 1; }

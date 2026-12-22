#!/usr/bin/env bash
set -euo pipefail
cd /src
source ci/packages.sh
pacman -Syu --needed --noconfirm base-devel sudo git
useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/builder
chmod 440 /etc/sudoers.d/builder
printf '\nOPTIONS+=(!debug)\n' >>/etc/makepkg.conf
install -d -o builder -g builder /home/builder/pkgs
gpg --dearmor <ci/cutefish-key.asc >/tmp/repository.gpg
for pkg in "${packages[@]}"; do
  file=$(filename "$pkg")
  echo "::group::$file"
  if [[ ${INCREMENTAL:-} == true ]] &&
     curl -fsS "https://repo-medusa.github.io/cutefish/x86_64/$file.sig" -o "/out/$file.sig"; then
    curl -fsS "https://repo-medusa.github.io/cutefish/x86_64/$file" -o "/out/$file"
    gpgv --keyring /tmp/repository.gpg "/out/$file.sig" "/out/$file"
    cp "/out/$file" /home/builder/pkgs/
  else
    cp -r "packaging/$pkg" /home/builder/
    chown -R builder:builder "/home/builder/$pkg"
    (cd "/home/builder/$pkg" && sudo -u builder env PKGDEST=/home/builder/pkgs \
       makepkg --syncdeps --noconfirm --nocheck)
    cp "/home/builder/pkgs/$file" /out/
  fi
  pacman -U --noconfirm "/home/builder/pkgs/$file"
  pacman -Scc --noconfirm
  rm -rf "/home/builder/$pkg"
  echo "::endgroup::"
done

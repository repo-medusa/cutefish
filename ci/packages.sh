packages=(
  lzfse cutefish-toolkit cutefish-framework cutefish-ghostty-vt
  cutefish-icon-theme cutefish-wallpapers cutefish-plymouth-theme
  cutefish-core cutefish-qt-plugins cutefish-compositor cutefish-dm
  cutefish-filemanager cutefish-terminal cutefish-settings
  cutefish-system-monitor cutefish-text-editor cutefish-calculator
  cutefish-clock cutefish-disk-utility cutefish-preview cutefish-video-player
  cutefish-calendar xdg-desktop-portal-cutefish cutefish-desktop
  cutefish-computer-use cutefish-installer cutefish-compositor-test
)

filename() {
  local recipe="packaging/$1/PKGBUILD" version release arch
  version=$(sed -n 's/^pkgver=//p' "$recipe")
  release=$(sed -n 's/^pkgrel=//p' "$recipe")
  arch=$(sed -n "s/^arch=('\(.*\)')$/\1/p" "$recipe")
  [[ $version =~ ^[a-zA-Z0-9.]+$ && $release =~ ^[0-9]+$ && $arch =~ ^(any|x86_64)$ ]] || return 1
  echo "$1-$version-$release-$arch.pkg.tar.zst"
}

key_fingerprint=DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF

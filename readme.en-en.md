# Cutefish for Arch Linux

[Русский](README.md) · English

Install Cutefish alongside your existing desktop on **Arch Linux** or an Arch-based distribution. Add the repository, install `cutefish-desktop` with pacman, then reboot and select Cutefish at the login screen. No ISO or reinstall is needed.

`repo-medusa/cutefish` builds and publishes binary packages for pacman. If you build an ISO, configure the repository in your build environment and add `cutefish-desktop` to `packages.x86_64`.

## Packages

The 27 packages below are listed in dependency order. Most correspond to one of the 22 upstream CMake projects. We also package `lzfse` separately.

| Package | Source | Purpose |
|---|---|---|
| `lzfse` | lzfse/lzfse | Library required by the file manager but missing from the official Arch repositories |
| `cutefish-toolkit` | os-medusa/cutefish-toolkit | Native Wayland/Skia UI toolkit, including inline HDR comparison. Builds **Skia from source**, the longest build in the set |
| `cutefish-framework` | os-medusa/cutefish-framework | System services framework. Builds **PDFium from source** |
| `cutefish-ghostty-vt` | ghostty 1.0.1 release | Static dependency of the terminal. Requires Zig 0.17.1 |
| `cutefish-icon-theme` / `-wallpapers` / `-plymouth-theme` | icons / wallpapers / plymouth-theme | Data files only |
| `cutefish-core` | cutefish-core | Session services and D-Bus |
| `cutefish-qt-plugins` | qt-plugins | Qt 6 platform theme plugin |
| `cutefish-compositor` | cutefishos/cutefish-compositor | Upstream Wayland compositor (default) |
| `cutefish-dm` | cutefish-dm | Login manager with PAM and sysusers configuration supplied by this repository |
| `cutefish-filemanager` / `-terminal` / `-settings` / `-system-monitor` / `-text-editor` / `-calculator` / `-clock` / `-disk-utility` / `-preview` / `-video-player` / `-calendar` | Individual repositories, including os-medusa/settings | Desktop applications |
| `xdg-desktop-portal-cutefish` | xdg-desktop-portal-cutefish | File chooser, screenshots and screen sharing |
| `cutefish-desktop` | This repository | Metapackage for the desktop suite |
| `cutefish-computer-use` | cutefish-computer-use | Rust MCP server that lets agents control the desktop |
| `cutefish-installer` | cutefish-installer | System installer |
| `cutefish-compositor-test` | os-medusa/cutefish-compositor | Medusa PR #252 test compositor, same files and session |

A normal `sudo pacman -Syu` upgrades the previously installed `cutefish-compositor` package to upstream. For controlled measurements, explicitly select the Medusa test build:

```bash
sudo pacman -Syu cutefish-compositor-test
```

For comparable measurements the expected versions are `1.0.23.rf1c5c57c-1` (upstream) and `1.0.23.rf46b35e5-1` (PR #252). Both are built without distribution patches; the test source is pinned manually, not tracked from fork `main`. Check actual package versions before each run; dependency changes may require rebuilding. Separate fork features, such as native keyboard layouts, are not part of this PR build.

Switch back with `sudo pacman -Syu cutefish-compositor`. Confirm replacing the conflicting package and restart the session. The variants cannot be installed together; the other desktop dependencies remain installed.

## Building packages

Build in an Arch container. The host does not need to run Arch:

```bash
mkdir -p incoming
docker run --rm \
  -v "$PWD/packaging:/src/packaging:ro" \
  -v "$PWD/ci:/src/ci:ro" \
  -v "$PWD/incoming:/out" \
  archlinux:base bash /src/ci/build-packages.sh
```

The container writes packages to `/out`, mounted as `incoming/` on the host. For publication, `ci/sign.sh` signs the packages and repository databases, then stages them in `site/` alongside `install.sh`, `cutefish-key.asc` and `index.html`. GitHub Pages serves that directory.

The `build-packages.yml` workflow uses **incremental builds by default** on pushes to `main`, scheduled runs and manual runs. With `INCREMENTAL=true`, it reuses a published package if the expected filename matches and the signature verifies. Select **Force rebuild** when starting a manual run to rebuild every package.

The daily job checks the pinned commits for Toolkit, Framework, the upstream compositor, Core, File Manager and Settings. It commits any changes and skips the build if the pins are unchanged and the published revision already matches `main`.

Toolkit, Framework and their dependent packages are published together: every member must be built or reused at the exact recipe version. The pre-publication gate checks the display-client SONAME 2, rejects stale ELF dependencies, requires Little CMS in the compositor, the native inline HDR engine and header in Toolkit, its consumer in Settings, and the fullscreen HDR viewer. The public API alone in a stub build is not enough. If this gate fails, the previous published repository stays in place. Changing a Toolkit or Framework source pin increments pkgrel for its direct/transitive runtime and build dependency cohort. When both change, the union is bumped once; members with a source bump already get a new pkgver.

## Installation options

All methods use the same prebuilt packages. Expect a download of about 300 MB. **You do not need to compile Skia or PDFium.**

| Method | Command | When to use it |
|---|---|---|
| Installer script | `curl -fsSL https://repo-medusa.github.io/cutefish/install.sh \| sudo bash` | One command, no AUR required |
| Manual setup | [Step-by-step instructions](#manual-installation) | Full control or automated deployment |
| AUR bootstrap package (pending publication) | Once published: `yay -S cutefish-arch-repo`, then `sudo pacman -Syy && sudo pacman -S cutefish-desktop` | Manage the repository configuration as a package with `yay` and `pacman -Q` |

The bootstrap package verifies and imports the public signing key, adds `[cutefish]` to `/etc/pacman.conf` and enforces `SigLevel = Required`. The desktop itself still comes from this binary repository. This is similar to `archlinuxcn-keyring` and `chaotic-keyring`. See [`aur/README.md`](aur/README.md).

## Manual installation

### Requirements

- **System:** Arch Linux or a derivative such as Manjaro, EndeavourOS or Garuda.
- **Architecture:** baseline x86_64, including v3 and v4 CPUs.
- **Disk space:** about 2–3 GB after installation and 5 GB of temporary space during installation.
- **Network:** access to GitHub Pages at `repo-medusa.github.io`.

### 1. Add the repository

Append the following to `/etc/pacman.conf`:

```ini
[cutefish]
SigLevel = Required
Server = https://repo-medusa.github.io/cutefish/x86_64
```

Every `.pkg.tar.zst` has a matching `.sig`, and `cutefish.db` has a `cutefish.db.sig`. `SigLevel = Required` makes pacman verify both packages and databases. Neither the installer nor the bootstrap package falls back to `Never`.

Import the key **before** refreshing the databases. Otherwise `pacman -Syy` may report `signature is unknown trust`.

### 2. Import the public GPG key

The key is hosted on GitHub Pages, not on a keyserver. **Do not use `pacman-key --recv-keys`.** Download the key and display its fingerprint:

```bash
curl -fsSLO https://repo-medusa.github.io/cutefish/cutefish-key.asc
gpg --show-keys --with-fingerprint cutefish-key.asc
```

Only proceed if the fingerprint matches `DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF` exactly. Import the key and sign it locally:

```bash
sudo pacman-key --add cutefish-key.asc
sudo pacman-key --lsign-key DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF
```

### 3. Refresh the pacman databases

```bash
sudo pacman -Syy
```

This downloads the package list and verifies the signature of `cutefish.db`.

### 4. Install the desktop

```bash
sudo pacman -S cutefish-desktop
```

### 5. Reboot and select Cutefish

```bash
sudo reboot
```

Select **Cutefish (Wayland)** or **Cutefish** in the session menu of SDDM, GDM or LightDM.

**Your existing desktop stays installed.** The installer adds `cutefish-dm` but does not enable it. You can keep your current login manager. If you prefer Cutefish's own login manager, disable the current one before enabling the replacement:

```bash
sudo systemctl enable cutefish-dm
```

### 6. Sign in for the first time

1. Choose your time zone, keyboard layout and language.
2. If `xdg-user-dirs` is installed, user folders get localized names.
3. If the Cutefish app store is available, you can use it to install more applications.

### Check the installation

Open Terminal from the application list or press `Ctrl+Alt+T`. Check the compositor, session service and file manager:

```bash
pgrep -af '^([^ ]*/)?cutefish-compositor( |$)'
systemctl --user status cutefish-session
pgrep -af '^([^ ]*/)?cutefish-filemanager( |$)'
```

The first and last commands list matching processes. Check that the session service is active.

### Common tasks

Install individual applications without the full desktop:

```bash
sudo pacman -S cutefish-filemanager    # File manager
sudo pacman -S cutefish-terminal       # Terminal
sudo pacman -S cutefish-calculator     # Calculator
sudo pacman -S cutefish-settings       # Settings
```

List installed Cutefish packages:

```bash
pacman -Q | grep cutefish
```

Update Cutefish along with the rest of the system:

```bash
sudo pacman -Syu
```

### Uninstall

Remove the metapackage and dependencies that are no longer needed:

```bash
sudo pacman -Rns cutefish-desktop
```

To remove only the metapackage and leave its dependencies installed, use `-R`:

```bash
sudo pacman -R cutefish-desktop
```

To explicitly remove the core components as well, use `cutefish-compositor-test` instead of `cutefish-compositor` in the following command if that is the installed variant. Review the removal list before confirming:

```bash
sudo pacman -Rns cutefish-desktop cutefish-compositor cutefish-core \
  cutefish-toolkit cutefish-framework cutefish-qt-plugins
```


Then remove the `[cutefish]` section from `/etc/pacman.conf`.

### Build from source

See [Building packages](#building-packages) for the Arch container command, the output directory and the signing process.

## Troubleshooting

### `target not found`

Check that the `[cutefish]` section in `/etc/pacman.conf` points to `https://repo-medusa.github.io/cutefish/x86_64`. Make sure you imported the public key, then run `sudo pacman -Syy`.

### `dependency cycle` or `cannot resolve dependency`

Update the system, then retry `sudo pacman -S cutefish-desktop`:

```bash
sudo pacman -Syu
```

### Cutefish is missing from the login screen

Check whether the session files are installed:

```bash
ls /usr/share/xsessions/ | grep cutefish
ls /usr/share/wayland-sessions/ | grep cutefish
```

If the Wayland session file exists, check that your login manager supports Wayland sessions. Alternatively, switch to `cutefish-dm` as described in step 5.

### Black screen with a blinking cursor after selecting Cutefish

Check the session log first. For SDDM, use its `wayland-session.log` instead:

```bash
cat ~/.local/share/plasmalogin/wayland-session.log
```

Look for these lines at the end:

```text
cutefish.drm: critical: No DRM devices found
cutefish.session: critical: Compositor did not confirm startup
```

The compositor could not find a graphics device. On Hyper-V, `hyperv_drm` uses VMBus rather than PCI. When libdrm scans sysfs without udev, `drmGetDevices2()` may return no devices.

For an exact comparison with upstream, the PR #252 test build does not
apply the Hyper-V workaround. If enumeration returns no devices, specify the device explicitly:

```bash
cutefish-compositor --drm-device /dev/dri/card1
```

Look for `DRM device: /dev/dri/card1` and `KMS-commits` in the log.

If the session fails, the login manager may still be running even though its greeter has exited, leaving a blank virtual terminal. Restart the appropriate login manager to return to the login screen:

```bash
sudo systemctl restart plasmalogin    # Or sddm / gdm
```

### Black screen after switching to `cutefish-dm`

The greeter runs outside a logind session and relies on `seatd` for graphics access. Its socket has permissions `0770 root:seat`, so the greeter account must belong to the `seat` group:

```bash
getent group seat    # Look for cutefish-greeter
```

If the account is missing, update and reapply the sysusers configuration. `cutefish-dm` added the group membership to `cutefish-greeter.conf` in package release `-3`.

```bash
sudo pacman -Syu
sudo systemd-sysusers
getent group seat
```

Check that `seatd`, a required dependency, is running and inspect the login manager log:

```bash
systemctl is-active seatd
journalctl -u cutefish-dm -n 50 -b
```

### The desktop starts but applications do not open

The `cutefish-framework` D-Bus service may have failed to start. Restart it and check the log:

```bash
systemctl --user restart cutefish-framework
journalctl --user -u cutefish-framework -n 50
```

### Skia or PDFium fails to build locally

Both libraries build from source and can run out of memory. Give the container at least 4 GB of RAM. A GitHub Actions runner with 7 GB should normally suffice.

### The desktop crashes after an update

Before reinstalling, complete a full system upgrade:

```bash
sudo pacman -Syu
```

If the compositor crashed, switch to a TTY with `Ctrl+Alt+F3` and run:

```bash
systemctl --user restart cutefish-compositor
```

Return to the desktop with `Ctrl+Alt+F2` or `Ctrl+Alt+F1`.

### `Could not activate remote peer 'org.freedesktop.PackageKit'` at the end of installation

```text
( 9/14) Refreshing PackageKit...
Error: GDBus.Error:org.freedesktop.DBus.Error.NameHasNoOwner: Could not activate
remote peer 'org.freedesktop.PackageKit': startup job failed
error: command failed to execute correctly
```

**This message alone does not mean installation failed.** `cutefish-core` depends on `packagekit`, which installs `/usr/share/libalpm/hooks/90-packagekit-refresh.hook`. The hook refreshes the PackageKit cache **after** pacman writes the packages to disk.

On a fresh system, inside `arch-chroot` or before a graphical session starts, D-Bus may be unable to start `packagekitd`. Check the installed packages:

```bash
pacman -Q cutefish-desktop
pacman -Q | grep -c cutefish
```

If the packages are present, reboot and select Cutefish. To avoid the warning, start PackageKit before installing on a running system:

```bash
sudo systemctl start packagekit
```

Alternatively, temporarily disable the hook. Upgrading `packagekit` restores it:

```bash
sudo mv /usr/share/libalpm/hooks/90-packagekit-refresh.hook{,.disabled}
```

## Package and database signatures

The primary GPG key fingerprint is `DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF`. Before publication, `ci/sign.sh` creates `.sig` files for every `.pkg.tar.zst`, `cutefish.db` and `cutefish.files`, then verifies all signatures with the public key.

The public key is available on [GitHub Pages](https://repo-medusa.github.io/cutefish/cutefish-key.asc) and in [`ci/cutefish-key.asc`](ci/cutefish-key.asc), not on a keyserver. Follow [step 2](#2-import-the-public-gpg-key) to verify and import it.

## Packaging decisions

**Why not `-march=native`?** Some distributions tune `makepkg.conf` for v3 or v4 CPUs. A package marked `x86_64_v3` may fail on older machines with `package architecture is not valid`. We use baseline `-march=x86-64` so the same packages work across x86_64 systems.

**Why is `plymouth` optional?** The theme files do not require Plymouth to be installed. `cutefish-plymouth-theme` lists it in `optdepends`, and the metapackage does not require it. This avoids forcing users to enable the AUR for a boot theme.

**Why ship PAM files with `cutefish-dm`?** Upstream reads `/etc/default/locale`, while Arch uses `/etc/locale.conf`. We create the greeter account through `sysusers.d` rather than running `useradd` in a script. The `backup=` entries protect locally edited configuration files during upgrades.

**Why is `cutefish-desktop` marked `arch=any`?** It contains only dependencies and a Firefox policy file, with no architecture-specific binaries.

**Why pass `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` to `build()`?** CMake 4 dropped compatibility with `cmake_minimum_required()` versions below 3.5. `lzfse 1.0` from 2017 still specifies 3.0. Raising the policy minimum lets older projects configure without affecting those already requiring 3.22.

## Project status

- [x] First successful CI container builds: `lzfse`, `cutefish-icon-theme`, `cutefish-wallpapers` and `cutefish-plymouth-theme` (2026-12-04).
- [x] List 27 packages in `ci/packages.sh`; sign and verify packages and databases with `ci/sign.sh`.
- [x] Verify published packages against their `.sig` files before reuse in incremental builds.
- [x] Publish to [GitHub Pages](https://repo-medusa.github.io/cutefish/).
- [x] Publish the GPG public key as `cutefish-key.asc` at the site root.
- [x] Sign `cutefish.db` and `cutefish.files` and enforce `SigLevel = Required`.
- [x] Prepare the Hyper-V/VMBus `/dev/dri/card*` fallback patch (not applied to comparison builds).
- [x] Package `cutefish-computer-use`, the Rust MCP server.
- [x] Package `cutefish-installer`, the system installer.
- [ ] Package `cutefish-webkit`. A full WebKit build takes about 13 CPU hours, which is impractical for the current CI setup.
- [x] Set up `repo-medusa/cutefish` with the `[cutefish]` repository and the x86_64 Pages path.
- [x] Run `ci/bump-pins.sh` daily to track commits in the tracked os-medusa forks.
- [ ] Repeat end-to-end VM verification of `cutefish-arch-repo` after switching to `repo-medusa/cutefish` and mandatory signature checks.
- [ ] Publish `aur/cutefish-arch-repo` to the AUR. This requires an AUR account and `git push`. See [`aur/README.md`](aur/README.md).

## License

Each package retains its upstream license. The packaging scripts are licensed under MIT.

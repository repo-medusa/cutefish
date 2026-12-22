# cutefish

Cutefish 桌面环境移植到 **Arch Linux** 的打包仓库。

目标很简单：让一个已经在跑 Arch Linux（或任意衍生版）的人，
加一个仓库、`pacman -S cutefish-desktop`，重启后就能在登录界面选到 Cutefish。
不需要重装系统，不需要 ISO。

本仓库 `repo-medusa/cutefish` 负责把 Cutefish 编成 pacman 包，发布成二进制仓库；
ISO 构建可以复用本仓库的 pacman 包，只需在 `packages.x86_64` 里写 `cutefish-desktop`。

## 包清单

26 个包，顺序即依赖顺序。上游是 22 个独立 CMake 工程，这里按上游仓库一对一拆，
例外是 `lzfse`（见下）。

| 包 | 来源 | 说明 |
|---|---|---|
| `lzfse` | lzfse/lzfse | Arch 官方仓库没有，`filemanager` 又要链它，只能自带 |
| `cutefish-toolkit` | cutefishos/cutefish-toolkit | QML 控件库，**从源码编 Skia**，最慢的一个 |
| `cutefish-framework` | cutefishos/cutefish-framework | 系统服务框架，**从源码编 PDFium** |
| `cutefish-ghostty-vt` | ghostty 1.0.1 发布包 | `terminal` 的静态依赖，需要固定版本 Zig 0.17.1 |
| `cutefish-icon-theme` / `-wallpapers` / `-plymouth-theme` | icons / wallpapers / plymouth-theme | 纯数据 |
| `cutefish-core` | cutefish-core | 会话服务、DBus |
| `cutefish-qt-plugins` | qt-plugins | Qt 6 平台主题插件 |
| `cutefish-compositor` | cutefish-compositor | Wayland 合成器，装 `wayland-sessions/cutefish-wayland.desktop` |
| `cutefish-dm` | cutefish-dm | 自带登录器，PAM 与 sysusers 由本仓库提供 |
| `cutefish-filemanager` / `-terminal` / `-settings` / `-system-monitor` / `-text-editor` / `-calculator` / `-clock` / `-disk-utility` / `-preview` / `-video-player` / `-calendar` | 各自仓库 | 应用 |
| `xdg-desktop-portal-cutefish` | xdg-desktop-portal-cutefish | 文件选择框、截图、屏幕共享 |
| `cutefish-desktop` | 本仓库 | 元包，装它等于装整套 |
| `cutefish-computer-use` | cutefish-computer-use | MCP server，agent 操控桌面（Rust） |
| `cutefish-installer` | cutefish-installer | 系统安装器 |

## 构建

在 Arch 容器里构建，不需要本机装 Arch：

```bash
mkdir -p incoming
docker run --rm \
  -v "$PWD/packaging:/src/packaging:ro" \
  -v "$PWD/ci:/src/ci:ro" \
  -v "$PWD/incoming:/out" \
  archlinux:base bash /src/ci/build-packages.sh
```

构建产物在 `incoming/`。`ci/sign.sh` 随后为包和仓库数据库生成签名，并把
`install.sh`、`cutefish-key.asc`、`index.html` 一起组装到 `site/`，由 GitHub Pages 发布。

GitHub Actions 的 `build-packages.yml` 手动触发时执行全量重建；每日定时任务只重建
上游发生变更的包（`INCREMENTAL=true`，复用前先验证 Pages 上已有包的签名），并在有
pin 变化时提交更新。

## 安装方式

三种，按省事程度排：

| 方式 | 命令 | 适合 |
|---|---|---|
| **AUR 引导包** | `yay -S cutefish-arch-repo`<br>然后 `sudo pacman -Syy && sudo pacman -S cutefish-desktop` | 习惯 Arch 流程的人；包可被 `yay` 搜索、可 `pacman -Q` 管理 |
| **一键脚本** | `curl -fsSL https://repo-medusa.github.io/cutefish/install.sh \| sudo bash` | 一条命令搞定，不需要 AUR |
| **手动配置** | 见下一节 | 需要完全可控，或写进自动化部署 |

三条路装的是同一批预编译包——**都不会在本地编译 Skia 和 PDFium**，下载约 300 MB。

AUR 引导包只做一件事：导入并验证仓库签名公钥、把 `[cutefish]` 段写进
`/etc/pacman.conf`，并强制 `SigLevel = Required`。桌面本体仍然来自本仓库的二进制包。
这也是 `archlinuxcn-keyring`、`chaotic-keyring` 用的模式，详见 [`aur/README.md`](aur/README.md)。

## 从零开始安装

### 前提

- **操作系统**：Arch Linux 或任意衍生版（Manjaro、EndeavourOS、Garuda 等均可）
- **架构**：x86_64（v3/v4 CPU 通用，baseline 编译，所有 x86_64 机器都能装）
- **磁盘空间**：安装后约 2–3 GB；安装过程需要约 5 GB 临时空间
- **网络**：能访问 GitHub Pages（`repo-medusa.github.io`）

### 第一步：添加仓库

编辑 `/etc/pacman.conf`，在文件末尾追加：

```
[cutefish]
SigLevel = Required
Server = https://repo-medusa.github.io/cutefish/x86_64
```

> **关于 `SigLevel`**：仓库里的每个 `.pkg.tar.zst` 都有 `.sig`，数据库
> `cutefish.db` 也有 `.db.sig`。因此必须使用 `SigLevel = Required`，同时强制校验
> 数据库和包签名；`install.sh` 和 AUR 引导包也使用这一设置，不会回退到 `Never`。
>
> 如果未导入下面的公钥，`pacman -Syy` 会报 `signature is unknown trust`。

### 第二步：导入 GPG 公钥

公钥发布在仓库 Pages 根目录，指纹为
`DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF`。**不要用 `pacman-key --recv-keys`**——
这把钥匙没有发布到任何 keyserver。下载后先核对指纹，再本地导入并标记为信任：

```bash
curl -fsSLO https://repo-medusa.github.io/cutefish/cutefish-key.asc
gpg --show-keys --with-fingerprint cutefish-key.asc
sudo pacman-key --add cutefish-key.asc
sudo pacman-key --lsign-key DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF
```

### 第三步：刷新 pacman 数据库

```bash
sudo pacman -Syy
```

这一步让 pacman 知道新仓库里有什么包，并按 `SigLevel = Required` 校验 `cutefish.db` 的签名。

### 第四步：安装 Cutefish 桌面

```bash
sudo pacman -S cutefish-desktop
```

### 第五步：重启并选择 Cutefish

```bash
sudo reboot
```

重启后在登录界面（sddm / gdm / lightdm）的会话选择器里选 **Cutefish (Wayland)**
或 **Cutefish** 即可。

> **不会动你现在的桌面。** `cutefish-dm` 装了但不 enable，现有的 sddm/gdm
> 照常工作，Cutefish 只是多出一个登录选项。想换成 Cutefish 自己的登录器
> （`cutefish-dm`），装完后执行：
>
> ```bash
> sudo systemctl enable cutefish-dm
> ```

### 第六步：首次登录

首次进入 Cutefish 桌面时：

1. **区域设置**——Cutefish 会引导你选时区、键盘布局、语言
2. **用户目录**——如果装了 `xdg-user-dirs`，文件夹名称会本地化
3. **应用商店**——Cutefish 的应用商店如果可用，可以从这里装额外应用

### 验证安装是否成功

登录后，打开终端（`Ctrl+Alt+T` 或在应用列表里找 Terminal），运行：

```bash
# 检查 compositor 是否在跑
pgrep -a cutefish-compositor

# 检查会话服务
systemctl --user status cutefish-session

# 检查文件管理器
pgrep -a cutefish-filemanager
```

如果三个命令都有输出，安装成功。

### 常用操作

**单独装某个应用**（不装整套）：

```bash
sudo pacman -S cutefish-filemanager    # 只装文件管理器
sudo pacman -S cutefish-terminal       # 只装终端
sudo pacman -S cutefish-calculator     # 只装计算器
sudo pacman -S cutefish-settings       # 只装设置
```

**查看已安装的 Cutefish 包**：

```bash
pacman -Q | grep cutefish
```

**升级 Cutefish**：

```bash
sudo pacman -Syu
```

仓库里的包有新版时，pacman 会自动拉取。

### 卸载

**卸载整套桌面**：

```bash
sudo pacman -Rns cutefish-desktop
```

`-Rns` 会移除包和不再被其他包依赖的依赖项。如果你只想删 Cutefish 但保留
依赖（比如你还在用其他 Wayland 桌面），用 `-R`：

```bash
sudo pacman -R cutefish-desktop
```

**彻底清理**（包括依赖）：

```bash
sudo pacman -Rns cutefish-desktop cutefish-compositor cutefish-core \
  cutefish-toolkit cutefish-framework cutefish-qt-plugins
```

然后从 `/etc/pacman.conf` 删掉 `[cutefish]` 段。

### 从源码构建（开发者）

见上面的「构建」一节。本地构建在 Arch 容器中运行 `ci/build-packages.sh`，产物输出到
`/out`；发布用的 `ci/sign.sh` 会为包和仓库数据库生成签名，并组装 Pages 站点目录。

### 故障排查

**安装时报 `target not found`**

仓库没加对。检查 `/etc/pacman.conf` 里的 `[cutefish]` 段，
`Server` 行的 URL 是不是 `https://repo-medusa.github.io/cutefish/x86_64`，
并确认已按上面的步骤导入公钥。然后 `sudo pacman -Syy` 刷新。

**安装时报 `dependency cycle` 或 `cannot resolve dependency`**

上游依赖没装全。跑：

```bash
sudo pacman -Syu
```

再重试 `sudo pacman -S cutefish-desktop`。

**登录界面看不到 Cutefish**

会话文件没装或没注册。检查：

```bash
ls /usr/share/xsessions/ | grep cutefish
ls /usr/share/wayland-sessions/ | grep cutefish
```

如果有文件但登录界面不显示，可能是你的显示管理器不支持 Wayland 会话
选择器。试试在命令行启动：

```bash
startx /usr/bin/cutefish-compositor
```

或者切到 `cutefish-dm`：`sudo systemctl enable cutefish-dm`。

**选了 Cutefish 后黑屏，只有左上角光标在闪**

先看会话日志，原因基本都在里面：

```bash
cat ~/.local/share/plasmalogin/wayland-session.log   # 或 sddm 的 wayland-session.log
```

如果末尾是这两行：

```
cutefish.drm: critical: No DRM devices found
cutefish.session: critical: Compositor did not confirm startup
```

就是 compositor 没枚举到显卡设备。**Hyper-V 上必然如此**：`hyperv_drm` 是 VMBus
设备，不在 PCI 总线上，`drmGetDevices2()` 对它返回 0 个设备（libdrm 未启用 udev
时走 sysfs 扫描，描述不了这种设备）。

`cutefish-compositor` 从 `-3` 起带了这个兜底——枚举为空时回落到扫描
`/dev/dri/card*`。升级即可：

```bash
sudo pacman -Syu
pacman -Q cutefish-compositor     # 期望 1.0.r78bcbb9-3 或更高
```

老版本可以先手动指定设备验证：

```bash
cutefish-compositor --drm-device /dev/dri/card1
```

日志里出现 `DRM device: /dev/dri/card1` 和 `KMS-commits` 就说明设备没问题了。

另外，会话启动失败后登录器主进程可能还活着、但 greeter 已经退出，屏幕就停在裸
VT 上（这也表现为"黑屏 + 光标"）。重启登录器即可回到登录界面：

```bash
sudo systemctl restart plasmalogin    # 或 sddm / gdm
```

**换成 `cutefish-dm` 后黑屏**

`cutefish-dm` 的登录界面不是跑在 logind 会话里的，它拿不到 seat，只能通过
`seatd` 打开显卡。而 `seatd` 的 socket 是 `0770 root:seat`，所以 greeter 账号
必须在 `seat` 组里：

```bash
getent group seat        # 期望末尾有 cutefish-greeter
```

没有的话说明装的是老版本（`cutefish-dm` 从 `-3` 起才把这一条写进
`cutefish-greeter.conf`），升级后重新应用：

```bash
sudo pacman -Syu
sudo systemd-sysusers
getent group seat
```

另外确认 `seatd` 在跑——它是 `cutefish-dm` 的硬依赖：

```bash
systemctl is-active seatd
```

日志看 `journalctl -u cutefish-dm -n 50 -b`。

**桌面能进但应用打不开**

通常是 `cutefish-framework` 的 DBus 服务没起来。运行：

```bash
systemctl --user restart cutefish-framework
```

如果没有这个服务，检查日志：

```bash
journalctl --user -u cutefish-framework -n 50
```

**Skia 或 PDFium 编译失败（本地构建时）**

这两个是从源码编的，编译时间长且容易 OOM。确保容器至少有 4 GB 内存。
GitHub Actions 的 runner 有 7 GB 内存，应该够。

**升级后桌面崩了**

先别急着重装。试：

```bash
sudo pacman -D --asdeps cutefish-desktop   # 标记为依赖，防止误删
sudo pacman -Syu                            # 确保全量升级到一致状态
```

如果 compositor 崩了，在 TTY（`Ctrl+Alt+F3`）里：

```bash
systemctl --user restart cutefish-compositor
```

回到桌面（`Ctrl+Alt+F2` 或 `Ctrl+Alt+F1`）。

**安装结尾报 `Could not activate remote peer 'org.freedesktop.PackageKit'`**

完整报错长这样：

```
( 9/14) Refreshing PackageKit...
Error: GDBus.Error:org.freedesktop.DBus.Error.NameHasNoOwner: Could not activate
remote peer 'org.freedesktop.PackageKit': startup job failed
error: command failed to execute correctly
```

**这不是安装失败，可以忽略。** 报错来自 `packagekit` 包自带的 pacman hook
（`/usr/share/libalpm/hooks/90-packagekit-refresh.hook`），它在每次事务结束后
调用 PackageKit 刷新缓存。`cutefish-core` 依赖 `packagekit`，所以装 Cutefish
一定会带上它。

在新装的系统、`arch-chroot` 或还没有图形会话的环境里，`packagekitd` 尚未启动、
D-Bus 也激活不了它，hook 就失败了。post-transaction hook 是在包已经写盘**之后**
才运行的，所以包是装好的。确认一下：

```bash
pacman -Q cutefish-desktop
pacman -Q | grep -c cutefish
```

包都在就直接重启，进 Cutefish 即可。

想消掉这个报错，二选一：

```bash
# 装包前先启动 packagekit（正常系统重启后会由 D-Bus 自动激活）
sudo systemctl enable --now packagekit
```

```bash
# 或者临时禁用这个 hook（升级 packagekit 会恢复）
sudo mv /usr/share/libalpm/hooks/90-packagekit-refresh.hook{,.disabled}
```

### 签名状态

GPG 主密钥指纹为 `DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF`。CI 发布时用
`ci/sign.sh` 为每个 `.pkg.tar.zst` 以及仓库数据库 `cutefish.db`、`cutefish.files`
生成 `.sig`，并用公钥验证所有签名后才发布 Pages。

公钥同时发布在仓库 Pages 根目录（`https://repo-medusa.github.io/cutefish/cutefish-key.asc`）
和源码树（`ci/cutefish-key.asc`），**不在任何 keyserver 上**，所以要本地导入：

```bash
curl -fsSLO https://repo-medusa.github.io/cutefish/cutefish-key.asc
gpg --show-keys --with-fingerprint cutefish-key.asc
sudo pacman-key --add cutefish-key.asc
sudo pacman-key --lsign-key DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF
```

## 几个刻意的选择

**为什么不用 `-march=native`。** 部分衍生版的 `makepkg.conf` 默认优化到 v3/v4，这样打出来的包
`arch` 是 `x86_64_v3`，老机器直接 `package architecture is not valid`。桌面环境对指令集不敏感，
所以这里一律 baseline（`archlinux:latest` 容器的默认 `-march=x86-64`），一份包所有 x86_64 都能装。

**为什么 `plymouth` 不是硬依赖。** plymouth 在 Arch 是 AUR 包。主题文件本身不需要它，
所以 `cutefish-plymouth-theme` 只把它列成 optdepends，元包里也不强拉——否则装个桌面还要先开 AUR。

**为什么 `cutefish-dm` 自带 PAM 文件。** 上游的 PAM 读 `/etc/default/locale`，Arch 用
`/etc/locale.conf`；greeter 用户靠 `sysusers.d` 建，而不是 `useradd` 写在脚本里。
这些文件标了 `backup=`，升级不会静默覆盖用户改过的版本。

**为什么 `cutefish-desktop` 是 `arch=any`。** 它只有依赖和一个 Firefox 策略文件，没有架构相关的产物。

**为什么所有 `build()` 都带 `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`。** CMake 4 移除了对
`cmake_minimum_required()` 低于 3.5 的兼容，而 `lzfse 1.0`（2017）还在声明 3.0。抬高策略下限
对本来就要求 3.22 的项目毫无影响，却让老式数据包也能配置。

## 待办

- [x] 流水线跑通：`lzfse`、`cutefish-icon-theme`、`cutefish-wallpapers`、`cutefish-plymouth-theme` 四个包在 CI 容器里构建成功（2026-12-04）
- [x] 构建流程：`ci/packages.sh` 列出 26 个包，`ci/sign.sh` 在发布前签名并验证包和数据库
- [x] 增量复用：每日任务先用 Pages 上已有包及其 `.sig` 校验，只重建上游有变化的包
- [x] 发布到 GitHub Pages：`https://repo-medusa.github.io/cutefish/`
- [x] GPG 签名：公钥发布在站点根目录 `cutefish-key.asc`（指纹 `DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF`）
- [x] 数据库签名：`ci/sign.sh` 为 `cutefish.db` / `cutefish.files` 生成 `.sig`，仓库使用 `SigLevel = Required`
- [x] Hyper-V / VMBus 兼容：`hyperv_drm` 不在 PCI 总线上，`drmGetDevices2()` 返回 0 个设备，
      `cutefish-compositor` 从 `-3` 起在枚举为空时回落扫描 `/dev/dri/card*`
- [x] `cutefish-computer-use`（Rust MCP server）已打包
- [x] `cutefish-installer`（系统安装器）已打包
- [ ] `cutefish-webkit` 尚未打包：完整 WebKit 移植需 13 CPU 小时构建，不适合 CI，待后续处理
- [x] `repo-medusa/cutefish` 仓库已建立，使用 `[cutefish]` 仓库名和 x86_64 Pages 路径
- [x] 上游自动跟踪：每日任务运行 `ci/bump-pins.sh`，检查 `cutefish-compositor` 与
      `cutefish-settings` 的上游 commit pin，只有变化时才更新并重建
- [ ] AUR 引导包 `cutefish-arch-repo`：已更新为 `repo-medusa/cutefish` 与强制 `Required` 验签，
      需要在 VM 中重新做端到端验证
- [ ] AUR 正式发布：`aur/cutefish-arch-repo` 已就绪，需要 AUR 账号 `git push`，
      步骤见 [`aur/README.md`](aur/README.md)

## 许可

各包跟随上游。打包脚本本身 MIT。

#!/usr/bin/env bash
# IRiSH AMR Simulator: set up a fresh Ubuntu (22.04 / 24.04 / 26.04, x86_64 / arm64).
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh)
#
# Checks every part first and prints the list. Then it asks only about the
# optional parts that are missing, and installs every missing required part
# without asking (sudo asks for your password once, at the first apt step).
#   --check   report only, install nothing
#   --yes     install the optional parts too, without asking (CI)
set -uo pipefail

REPO=Oscars03/amr-sim-dashboard
APP_DIR="$HOME/Applications"
# No version in the file name: the in-app updater then overwrites this same
# file, so the menu entry keeps working after every update.
APP="$APP_DIR/irish-amr-sim.AppImage"
DESKTOP="$HOME/.local/share/applications/irish-amr-sim.desktop"
ICON="$HOME/.local/share/icons/irish-amr-sim.png"

MODE=ask
for a in "$@"; do
  case $a in
    --check) MODE=check ;;
    --yes|-y) MODE=yes ;;
    -h|--help) echo "usage: install.sh [--check | --yes]"; exit 0 ;;
    *) echo "Unknown option: $a (use --check or --yes)" >&2; exit 2 ;;
  esac
done

if [ "$(id -u)" -eq 0 ]; then
  if [ -n "${SUDO_USER:-}" ]; then
    echo "Don't run this with sudo: the app goes in your home folder. The script asks for your password when it needs it." >&2
    exit 1
  fi
  SUDO=()
else
  SUDO=(sudo)
fi

# shellcheck disable=SC1091
. /etc/os-release
CODENAME=${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}
case $(uname -m) in
  x86_64) ARCH=x86_64 ;;
  aarch64) ARCH=arm64 ;;
  *) echo "Unsupported CPU $(uname -m) (supported: x86_64 and aarch64)" >&2; exit 1 ;;
esac

# Same order map-server.cjs uses to pick a distro, then the one apt offers here.
DISTRO=""
for d in ${ROS_DISTRO:-} lyrical jazzy humble; do
  if [ -f "/opt/ros/$d/setup.bash" ]; then DISTRO=$d; break; fi
done
if [ -z "$DISTRO" ]; then
  case $CODENAME in
    resolute) DISTRO=lyrical ;;
    noble) DISTRO=jazzy ;;
    jammy) DISTRO=humble ;;
  esac
fi

# Library soname -> package. Ubuntu 24.04 renamed four of them (64-bit time_t).
if [ "$CODENAME" = jammy ]; then T=""; else T="t64"; fi
FUSE_LIB="libfuse.so.2:libfuse2$T"
APP_LIBS="libasound.so.2:libasound2$T libgbm.so.1:libgbm1 libgtk-3.so.0:libgtk-3-0$T
  libnss3.so:libnss3 libXss.so.1:libxss1 libXtst.so.6:libxtst6 libnotify.so.4:libnotify4
  libsecret-1.so.0:libsecret-1-0 libatspi.so.0:libatspi2.0-0$T"

missing_pkgs() {  # soname:package pairs -> packages whose library is absent
  local cache pair
  cache=$(ldconfig -p 2>/dev/null)
  for pair in "$@"; do
    grep -q "${pair%%:*} " <<<"$cache" || printf '%s ' "${pair#*:}"
  done
}

run() { printf '    $ %s\n' "$*"; "$@"; }

APT_FRESH=0
apt_install() {
  if [ $APT_FRESH -eq 0 ]; then run "${SUDO[@]}" apt-get update || return 1; APT_FRESH=1; fi
  run "${SUDO[@]}" env DEBIAN_FRONTEND=noninteractive apt-get install -y "$@"
}

ros_share() { [ -n "$DISTRO" ] && [ -d "/opt/ros/$DISTRO/share/$1" ]; }

# ── The parts, in install order ──────────────────────────────────────────────
# For each: label_X, check_X (0 = present), install_X, and optional needs_X
# (a part that must be present first) and optional_X (asked with default No).

label_ros_repo="ROS 2 apt repository (packages.ros.org)"
check_ros_repo() {
  [ -f "/opt/ros/$DISTRO/setup.bash" ] || dpkg -s ros2-apt-source >/dev/null 2>&1 ||
    grep -rqs packages.ros.org /etc/apt/sources.list /etc/apt/sources.list.d/
}
install_ros_repo() {
  if [ -z "$DISTRO" ]; then
    echo "    Ubuntu ${VERSION_ID:-?} ($CODENAME): this script installs ROS 2 only on 22.04 (Humble), 24.04 (Jazzy) and 26.04 (Lyrical)"
    echo "    Install ROS 2 yourself from https://docs.ros.org, then run this script again"
    return 1
  fi
  local v deb
  apt_install software-properties-common curl &&
  run "${SUDO[@]}" add-apt-repository -y universe || return 1
  # The steps in docs.ros.org's "Enable required repositories" for Humble and Jazzy.
  v=$(curl -fsSL -o /dev/null -w '%{url_effective}' https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
  [ -n "$v" ] || { echo "    Could not find the ros-apt-source version (are you online?)"; return 1; }
  deb=$(mktemp --suffix=.deb)
  run curl -fL -o "$deb" "https://github.com/ros-infrastructure/ros-apt-source/releases/download/$v/ros2-apt-source_$v.${CODENAME}_all.deb" &&
  run "${SUDO[@]}" dpkg -i "$deb"
  local rc=$?
  rm -f "$deb"
  APT_FRESH=0
  return $rc
}

# ROS 2 itself, any variant: what rosbridge and Nav2 need first. Not a step of
# its own (no entry in PARTS); ros_desktop below installs it.
label_ros_core="ROS 2 ${DISTRO:-?}"
check_ros_core() { [ -n "$DISTRO" ] && [ -f "/opt/ros/$DISTRO/setup.bash" ]; }

# Desktop, not ros-base: it brings RViz, rqt and the demos, which is what most
# people running this already have. A machine with only ros-base fails the
# check (no rviz2), and the install adds the desktop parts on top of it.
label_ros_desktop="ROS 2 ${DISTRO:-?} Desktop (includes RViz and rqt)"
needs_ros_desktop=ros_repo
check_ros_desktop() { check_ros_core && ros_share rviz2; }
install_ros_desktop() {
  # docs.ros.org (Humble): update systemd and udev before installing ROS 2 on 22.04.
  if [ "$CODENAME" = jammy ]; then apt_install --only-upgrade systemd udev || return 1; fi
  apt_install "ros-$DISTRO-desktop"
}

label_rosbridge="rosbridge + rosapi (how the dashboard talks to ROS)"
needs_rosbridge=ros_core
check_rosbridge() { ros_share rosbridge_server && ros_share rosapi; }
install_rosbridge() { apt_install "ros-$DISTRO-rosbridge-suite"; }

label_numpy="python3-numpy (used by the sim node)"
check_numpy() { python3 -c 'import numpy' 2>/dev/null; }
install_numpy() { apt_install python3-numpy; }

label_fuse="libfuse2 (the AppImage needs it to start)"
check_fuse() { [ -z "$(missing_pkgs "$FUSE_LIB")" ]; }
install_fuse() { apt_install "${FUSE_LIB#*:}"; }

label_libs="Electron libraries (audio, GTK, GBM ...)"
check_libs() { [ -z "$(missing_pkgs $APP_LIBS)" ]; }
# shellcheck disable=SC2046
install_libs() { apt_install $(missing_pkgs $APP_LIBS); }

label_nav2="Nav2 + SLAM Toolbox (for Nav2 and SLAM work)"
needs_nav2=ros_core
optional_nav2=1
check_nav2() { ros_share nav2_bringup && ros_share nav2_mppi_controller && ros_share slam_toolbox && ros_share rviz2; }
install_nav2() {
  apt_install "ros-$DISTRO-navigation2" "ros-$DISTRO-nav2-bringup" "ros-$DISTRO-slam-toolbox" "ros-$DISTRO-rviz2"
}

label_app="The latest app AppImage -> $APP"
check_app() { [ -x "$APP" ]; }
install_app() {
  local tag ver tmp
  command -v curl >/dev/null || apt_install curl || return 1
  # Follow the "latest" redirect instead of the GitHub API: no rate limit when a
  # whole class downloads from one IP.
  tag=$(curl -fsSL -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest" | awk -F/ '{print $NF}')
  ver=${tag#v}
  [ -n "$ver" ] && [ "$ver" != latest ] || { echo "    Could not find the latest version (are you online?)"; return 1; }
  mkdir -p "$APP_DIR" || return 1
  tmp="$APP.part"
  run curl -fL --progress-bar -o "$tmp" \
    "https://github.com/$REPO/releases/download/$tag/irish-amr-sim_${ver}_jazzy_${ARCH}.AppImage" &&
  chmod +x "$tmp" && mv -f "$tmp" "$APP" || { rm -f "$tmp"; return 1; }
  echo "    Got v$ver"
}

label_menu="App menu entry"
needs_menu=app
check_menu() { [ -f "$DESKTOP" ] && grep -qF "$APP" "$DESKTOP"; }
install_menu() {
  local tmp png
  tmp=$(mktemp -d) || return 1
  # The icon at the AppImage root is a symlink into usr/share/icons; take the largest real file.
  (cd "$tmp" && "$APP" --appimage-extract 'usr/share/icons/*' >/dev/null 2>&1)
  png=$(find "$tmp/squashfs-root" -type f -name '*.png' -printf '%s %p\n' 2>/dev/null | sort -n | tail -1 | cut -d' ' -f2-)
  mkdir -p "$(dirname "$DESKTOP")" "$(dirname "$ICON")"
  [ -n "$png" ] && cp "$png" "$ICON"
  rm -rf "$tmp"
  cat >"$DESKTOP" <<EOF
[Desktop Entry]
Name=IRiSH AMR Simulator
Comment=2D AMR simulator and dashboard for ROS 2
Exec="$APP" %U
Icon=$ICON
Terminal=false
Type=Application
Categories=Education;Science;
StartupWMClass=IRiSH AMR Simulator
EOF
  command -v update-desktop-database >/dev/null && update-desktop-database "$(dirname "$DESKTOP")" 2>/dev/null
  echo "    $DESKTOP"
}

PARTS=(ros_repo ros_desktop rosbridge numpy fuse libs nav2 app menu)

var() { local n="$1_$2"; printf '%s' "${!n:-}"; }
is_ok() { "check_$1"; }

# ── 1. Check everything first ────────────────────────────────────────────────
echo "IRiSH AMR Simulator installer"
echo "  Ubuntu ${VERSION_ID:-?} ($CODENAME) · $ARCH · ROS 2 ${DISTRO:-not installed, and this script cannot install it on this Ubuntu release}"
echo
echo "Checking what this machine has:"
MISSING=()
for p in "${PARTS[@]}"; do
  if is_ok "$p"; then
    printf '  ✅ %s\n' "$(var label "$p")"
  else
    tag=""; [ -n "$(var optional "$p")" ] && tag=" (optional)"
    printf '  ❌ %s%s\n' "$(var label "$p")" "$tag"
    MISSING+=("$p")
  fi
done
echo

if [ ${#MISSING[@]} -eq 0 ]; then
  echo "Everything is installed. Open IRiSH AMR Simulator from the app menu, or run: $APP"
  exit 0
fi
if [ "$MODE" = check ]; then
  for p in "${MISSING[@]}"; do [ -z "$(var optional "$p")" ] && exit 1; done
  exit 0
fi
# ── 2. Ask about the optional parts only, all up front ──────────────────────
# Asked before anything installs, so the rest runs to the end on its own.
# With no terminal to ask on (e.g. piped into bash), optional parts are skipped.
ask() {  # $1 question; default No
  [ "$MODE" = yes ] && return 0
  local ans
  read -r -p "$1 [y/N] " ans 2>/dev/null </dev/tty || return 1
  [[ $ans =~ ^[Yy] ]]
}

declare -A WANT=()
for p in "${MISSING[@]}"; do
  [ -n "$(var optional "$p")" ] || continue
  if ask "Install $(var label "$p")?"; then WANT[$p]=1; fi
done
[ "$MODE" = ask ] && echo

# ── 3. Install the missing parts, in order, without asking ──────────────────
for p in "${MISSING[@]}"; do
  label=$(var label "$p")
  if [ -n "$(var optional "$p")" ] && [ -z "${WANT[$p]:-}" ]; then
    continue
  fi
  need=$(var needs "$p")
  if [ -n "$need" ] && ! is_ok "$need"; then
    echo "⏭  Skipping $label: needs $(var label "$need") first"
    continue
  fi
  echo "▶ Installing $label"
  if "install_$p" && is_ok "$p"; then
    echo "  ✅ $label"
  else
    echo "  ❌ $label failed (see the messages above; you can run this script again)"
  fi
  echo
done

# ── 4. Summary ───────────────────────────────────────────────────────────────
echo "Summary:"
rc=0
for p in "${PARTS[@]}"; do
  if is_ok "$p"; then
    printf '  ✅ %s\n' "$(var label "$p")"
  else
    if [ -n "$(var optional "$p")" ]; then mark="⏭ "; else mark="❌"; rc=1; fi
    printf '  %s %s\n' "$mark" "$(var label "$p")"
  fi
done
echo
if [ $rc -eq 0 ]; then
  echo "Ready: open IRiSH AMR Simulator from the app menu, or run $APP"
  echo "The app checks for and installs updates by itself (no need to run this script again)"
else
  echo "Some parts are still missing. Fix what the messages above say, then run this script again: it only installs what is missing."
fi
exit $rc

#!/usr/bin/env bash
# IRiSH AMR Simulator: set up a fresh Ubuntu (22.04 / 24.04 / 26.04, x86_64 / arm64).
#
#   bash <(wget -qO- https://raw.githubusercontent.com/Oscars03/amr-sim-dashboard/main/install.sh)
#
# Checks every part first and prints the list, then installs what is missing
# without asking. The one question: remove an old .deb copy of the app, if any.
# What is already there stays: an existing ROS 2 only gets the missing packages,
# and the app is replaced only when a newer version is out.
#   --check   report only, install nothing
#   --yes     answer yes to every question (CI)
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

# On a terminal: colors, and apt's own green progress bar at the bottom (apt
# shows it by default, apt-get only when asked). Plain text in a log file.
APT_OPTS=(); GREEN=""; YELLOW=""; RED=""; BOLD=""; RESET=""
if [ -t 1 ]; then
  APT_OPTS=(-o Dpkg::Progress-Fancy=1)
  GREEN=$'\e[32m'; YELLOW=$'\e[33m'; RED=$'\e[31m'; BOLD=$'\e[1m'; RESET=$'\e[0m'
fi

# Shown before the checks below, which can wait on a slow network.
echo "${BOLD}IRiSH AMR Simulator installer$RESET"
echo "Ubuntu ${VERSION_ID:-?} ($CODENAME), $ARCH, ROS 2 ${DISTRO:-not installed, and this script cannot install it on this Ubuntu release}"
echo
echo "Checking installed components..."

# A fresh Ubuntu often runs its own updates right after boot. Wait up to 15
# minutes for them instead of failing: "install" can do that itself and shows a
# counter, "update" cannot, so wait_for_update does it.
apt_get() { "${SUDO[@]}" env DEBIAN_FRONTEND=noninteractive apt-get "${APT_OPTS[@]}" -o DPkg::Lock::Timeout=900 -y "$@"; }

update_running() {
  local inode
  inode=$(stat -c %i /var/lib/apt/lists/lock 2>/dev/null) && grep -q ":$inode " /proc/locks
}
wait_for_update() {
  local i
  update_running || return 0
  echo "Waiting for Ubuntu's own update check to finish..."
  for ((i = 0; i < 450; i++)); do update_running || return 0; sleep 2; done
}

# wget, not curl: Ubuntu Desktop comes with wget but without curl.
command -v wget >/dev/null || { echo "wget is missing. Run: sudo apt install wget"; exit 1; }
# Give up on a dead connection instead of hanging: 30 s without data, 3 tries.
fetch() { wget -nv --timeout=30 --tries=3 "$@"; }
# Version of a repo's latest release. Follows the "latest" link instead of the
# GitHub API: no rate limit when a whole class downloads from one IP. Empty when
# offline.
latest_tag() {
  wget -S --spider --max-redirect=0 --timeout=20 --tries=1 "https://github.com/$1/releases/latest" 2>&1 |
    sed -n 's|^ *[Ll]ocation: .*/tag/\([^][[:space:]]*\).*|\1|p' | head -1
}

APT_FRESH=0
apt_install() {
  if [ $APT_FRESH -eq 0 ]; then wait_for_update; apt_get update || return 1; APT_FRESH=1; fi
  apt_get install "$@"
}

ros_share() { [ -n "$DISTRO" ] && [ -d "/opt/ros/$DISTRO/share/$1" ]; }

# ── The parts, in install order ──────────────────────────────────────────────
# For each: label_X, check_X (0 = present), install_X. Some also have needs_X (a
# part that must be present first), optional_X (the question to ask; default
# No), state_X (what the list shows instead of installed / missing) and verb_X.

label_ros_repo="ROS 2 apt repository"
check_ros_repo() {
  [ -f "/opt/ros/$DISTRO/setup.bash" ] || dpkg -s ros2-apt-source >/dev/null 2>&1 ||
    grep -rqs packages.ros.org /etc/apt/sources.list /etc/apt/sources.list.d/
}
install_ros_repo() {
  if [ -z "$DISTRO" ]; then
    echo "This script installs ROS 2 only on Ubuntu 22.04 (Humble), 24.04 (Jazzy) and 26.04 (Lyrical)."
    echo "Install ROS 2 yourself from https://docs.ros.org, then run this script again."
    return 1
  fi
  local v deb
  apt_install software-properties-common &&
  "${SUDO[@]}" add-apt-repository -y --no-update universe || return 1
  # The steps docs.ros.org gives for Humble, Jazzy and Lyrical.
  v=$(latest_tag ros-infrastructure/ros-apt-source)
  [ -n "$v" ] || { echo "Could not find the ros-apt-source version. Are you online?"; return 1; }
  deb=$(mktemp --suffix=.deb)
  fetch -O "$deb" "https://github.com/ros-infrastructure/ros-apt-source/releases/download/$v/ros2-apt-source_$v.${CODENAME}_all.deb" &&
  chmod 644 "$deb" && apt_get install "$deb"
  local rc=$?
  rm -f "$deb"
  APT_FRESH=0
  return $rc
}

# ROS 2 itself, any variant: what rosbridge needs first. Not a step of
# its own (no entry in PARTS); ros_desktop below installs it.
label_ros_core="ROS 2"
check_ros_core() { [ -n "$DISTRO" ] && [ -f "/opt/ros/$DISTRO/setup.bash" ]; }

# Desktop, not ros-base: it brings RViz, rqt and the demos, which is what most
# people running this already have. A machine with only ros-base fails the
# check (no rviz2), and the install adds the desktop parts on top of it.
label_ros_desktop="ROS 2 ${DISTRO^} Desktop (RViz, rqt, demos)"
needs_ros_desktop=ros_repo
check_ros_desktop() { check_ros_core && ros_share rviz2; }
install_ros_desktop() {
  # docs.ros.org (Humble): update systemd and udev before installing ROS 2 on 22.04.
  if [ "$CODENAME" = jammy ]; then apt_install --only-upgrade systemd udev || return 1; fi
  apt_install "ros-$DISTRO-desktop"
}

label_rosbridge="rosbridge and rosapi"
needs_rosbridge=ros_core
check_rosbridge() { ros_share rosbridge_server && ros_share rosapi; }
install_rosbridge() { apt_install "ros-$DISTRO-rosbridge-suite"; }

label_numpy="python3-numpy"
check_numpy() { python3 -c 'import numpy' 2>/dev/null; }
install_numpy() { apt_install python3-numpy; }

label_fuse="libfuse2"
check_fuse() { [ -z "$(missing_pkgs "$FUSE_LIB")" ]; }
install_fuse() { apt_install "${FUSE_LIB#*:}"; }

label_libs="Electron libraries"
check_libs() { [ -z "$(missing_pkgs $APP_LIBS)" ]; }
# shellcheck disable=SC2046
install_libs() { apt_install $(missing_pkgs $APP_LIBS); }

# So that ros2 works in every new terminal (docs.ros.org: "Set up your
# environment"). A line that sources any ROS 2 install or workspace counts, also
# one the user wrote: adding ours after it would put the workspace behind ROS.
label_bashrc="ROS 2 in new terminals (~/.bashrc)"
needs_bashrc=ros_core
verb_bashrc="Setting up"
check_bashrc() { grep -qsE '^[^#]*(/opt/ros/[^/]+|install)/(local_)?setup\.(ba)?sh' "$HOME/.bashrc"; }
install_bashrc() {
  printf '\n# Added by the IRiSH AMR Simulator installer\nsource /opt/ros/%s/setup.bash\n' "$DISTRO" >>"$HOME/.bashrc" &&
  echo "Added 'source /opt/ros/$DISTRO/setup.bash' to ~/.bashrc"
}

# A copy installed from the .deb still works next to the AppImage, but leaves
# two entries with the same name in the app menu.
OLD_DEB=$(dpkg-query -W -f='${Status} ${Version}' irish-amr-simulator 2>/dev/null | sed -n 's/^install ok installed //p')
label_old_deb="Other copy of the app (.deb package)"
optional_old_deb="Remove the other copy of the app, installed from a .deb ($OLD_DEB)? Your robots and worlds stay."
verb_old_deb="Removing"
state_old_deb() { if check_old_deb; then echo "${GREEN}removed"; else echo "${YELLOW}$OLD_DEB, can be removed"; fi; }
check_old_deb() { ! dpkg-query -W -f='${Status}' irish-amr-simulator 2>/dev/null | grep -q '^install ok installed'; }
install_old_deb() { apt_get remove irish-amr-simulator; }

LATEST=$(latest_tag "$REPO"); LATEST=${LATEST#v}
app_version() {  # electron-builder writes it in the AppImage's .desktop file
  local tmp
  tmp=$(mktemp -d) || return
  (cd "$tmp" && "$APP" --appimage-extract '*.desktop' >/dev/null 2>&1)
  sed -n 's/^X-AppImage-Version=//p' "$tmp"/squashfs-root/*.desktop 2>/dev/null | head -1
  rm -rf "$tmp"
}
APP_VER=""; [ -x "$APP" ] && APP_VER=$(app_version)
label_app="IRiSH AMR Simulator app"
[ -n "$APP_VER" ] && verb_app="Updating"
state_app() {
  if check_app; then echo "$GREEN${APP_VER:-installed}"
  elif [ -n "$APP_VER" ]; then echo "$YELLOW$APP_VER, update to $LATEST available"
  else echo "${RED}missing"; fi
}
# Present, and not older than the latest release (offline: present is enough).
check_app() {
  [ -x "$APP" ] || return 1
  [ -z "$LATEST" ] || { [ -n "$APP_VER" ] && [ "$(printf '%s\n' "$LATEST" "$APP_VER" | sort -V | tail -1)" = "$APP_VER" ]; }
}
install_app() {
  local tmp="$APP.part" bar=()
  [ -n "$LATEST" ] || { echo "Could not find the latest version. Are you online?"; return 1; }
  mkdir -p "$APP_DIR" || return 1
  echo "Downloading version $LATEST"
  [ -t 1 ] && bar=(-q --show-progress --progress=bar:force:noscroll)
  printf '%s' "$GREEN"
  fetch "${bar[@]}" -O "$tmp" \
    "https://github.com/$REPO/releases/download/v$LATEST/irish-amr-sim_${LATEST}_jazzy_${ARCH}.AppImage"
  local rc=$?
  printf '%s' "$RESET"
  [ $rc -eq 0 ] && chmod +x "$tmp" && mv -f "$tmp" "$APP" || { rm -f "$tmp"; return 1; }
  APP_VER=$(app_version)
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
  update-desktop-database "$(dirname "$DESKTOP")" 2>/dev/null || true  # not on every system
}

PARTS=(ros_repo ros_desktop rosbridge numpy fuse libs bashrc app menu)
[ -n "$OLD_DEB" ] && PARTS+=(old_deb)

var() { local n="$1_$2"; printf '%s' "${!n:-}"; }
is_ok() { "check_$1"; }

list_parts() {
  local p state
  for p in "${PARTS[@]}"; do
    if declare -F "state_$p" >/dev/null; then state=$("state_$p")
    elif is_ok "$p"; then state="${GREEN}installed"
    elif [ -n "$(var optional "$p")" ]; then state="${YELLOW}not installed (optional)"
    else state="${RED}missing"; fi
    printf '  %-44s %s%s\n' "$(var label "$p")" "$state" "$RESET"
  done
}

# ── 1. Check everything first ────────────────────────────────────────────────
list_parts
echo

MISSING=()
for p in "${PARTS[@]}"; do is_ok "$p" || MISSING+=("$p"); done

if [ "$MODE" = check ]; then
  for p in "${MISSING[@]}"; do [ -z "$(var optional "$p")" ] && exit 1; done
  exit 0
fi

# ── 2. Ask about the optional part, up front ────────────────────────────────
# Asked before anything installs, so the rest runs to the end on its own.
# With no terminal to ask on (e.g. piped into bash), the answer is No.
ask() {  # $1 question; default No
  [ "$MODE" = yes ] && return 0
  local ans
  { printf '%s [y/N] ' "$1" >/dev/tty; } 2>/dev/null && read -r ans </dev/tty && [[ $ans =~ ^[Yy] ]]
}

TODO=()
for p in "${MISSING[@]}"; do
  q=$(var optional "$p")
  if [ -z "$q" ] || ask "$q"; then TODO+=("$p"); fi
done

# ── 3. Install the missing parts, in order, without asking ──────────────────
# Ask for the password now and keep it valid: ROS 2 can take longer to download
# than sudo remembers it, and the next step would stop to ask again.
if [ ${#SUDO[@]} -gt 0 ] && [[ " ${TODO[*]} " =~ \ (ros_repo|ros_desktop|rosbridge|numpy|fuse|libs|old_deb)\  ]]; then
  sudo -v || exit 1
  while sleep 60 && kill -0 $$ 2>/dev/null; do sudo -n -v 2>/dev/null; done &
  KEEP=$!; trap 'kill "$KEEP" 2>/dev/null' EXIT
fi

n=0
for p in "${TODO[@]}"; do
  n=$((n + 1))
  label=$(var label "$p"); verb=$(var verb "$p"); need=$(var needs "$p")
  echo
  echo "${BOLD}[$n/${#TODO[@]}] ${verb:-Installing} $label$RESET"
  if [ -n "$need" ] && ! is_ok "$need"; then
    echo "${YELLOW}Skipped: needs $(var label "$need") first$RESET"
  elif "install_$p" && is_ok "$p"; then
    echo "${GREEN}Done$RESET"
  else
    echo "${RED}Failed: see the messages above$RESET"
  fi
done

# ── 4. Summary ───────────────────────────────────────────────────────────────
rc=0
for p in "${PARTS[@]}"; do is_ok "$p" || [ -n "$(var optional "$p")" ] || rc=1; done
if [ ${#TODO[@]} -gt 0 ]; then
  echo
  echo "${BOLD}Result$RESET"
  list_parts
  echo
fi
if [ $rc -eq 0 ]; then
  echo "IRiSH AMR Simulator${APP_VER:+ $APP_VER} is ready. Open it from the app menu, or run:"
  echo "  $APP"
  [[ " ${TODO[*]} " == *" bashrc "* ]] && echo "The ros2 command works in terminals you open from now on."
else
  echo "Some components are still missing. Fix what the messages above say, then run"
  echo "this script again. It installs only what is missing."
fi
exit $rc

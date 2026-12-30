#!/usr/bin/env bash
set -euo pipefail

# Bootstrap script to set up symlinks and enable/start systemd services

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
ssh_machine_role=managed-target
nebula_mode=off
dry_run=false
capture=false
network=false
firewall=false
depth_preview=false
role_given=false

usage() {
	cat <<'EOF'
NAME
    bootstrap.sh - restore the tracked CachyOS workstation configuration

SYNOPSIS
    bootstrap.sh [--dry-run] [--role managed-target|peer-workstation]
                 [--with-network] [--with-ufw] [--with-depth-preview] [--with-nebula]
    bootstrap.sh --capture [--dry-run] [--with-network] [--with-ufw]
    bootstrap.sh --nebula-only [--dry-run]
    bootstrap.sh --help

DESCRIPTION
    Restores the repository-owned user and system configuration. Every role
    installs the same key-only SSH daemon policy and authorized management keys.
    The role controls only whether this machine receives an outgoing SSH client
    identity.

OPTIONS
    --dry-run
        Print planned operations without writing files or invoking installers.
    --capture
        Import differing regular user settings and readable system snapshots
        into the checkout. Do not link, enable services or request privileges.
        Excludes SSH, helper binaries, dconf and external builds. Review
        settings for embedded secrets before committing captured files.
    --with-network
        Include NetworkManager, iwd and the additional wireless-regdom file.
    --with-ufw
        Include the saved UFW configuration and IPv4/IPv6 rules. Restore
        also enables and starts the service if available.
    --with-depth-preview
        Build, test and install the native KWin effect without reloading KWin.
    --role ROLE
        managed-target is the default and creates no outgoing private key.
        peer-workstation generates ~/.ssh/id_ed25519 when no client key exists.
    --with-nebula
        Restore Nebula after the workstation. Both Nebula modes require
        existing credentials and the sibling nebula-admin project.
    --nebula-only
        Restore just the desktop mesh and expiry timer, skipping all other stages.
    -h, --help
        Display this help text.

OPERATION
    Restore uses the repository as the source. Existing regular files are
    backed up before replacement. Review --dry-run before applying changes.
    Close applications that write preferences before restoring their files.
    managed-target authorizes the repository's management public keys and leaves
    any existing client private key untouched. peer-workstation does the same,
    then creates a unique Ed25519 client key pair if both standard key paths are
    absent. Existing keys are validated and never replaced.

EXAMPLES
    ./bootstrap.sh --dry-run
    ./bootstrap.sh --capture --dry-run
    ./bootstrap.sh
    ./bootstrap.sh --role managed-target
    ./bootstrap.sh --role peer-workstation
    ./bootstrap.sh --nebula-only

FILES
    ~/Dev/config/ssh/authorized_keys
        Canonical public keys accepted for incoming administration.
    ~/Dev/config/etc/ssh/sshd_config.d/99-security.conf
        Canonical SSH daemon policy.

PATHS
    ~/.ssh/id_ed25519
        Machine-local outgoing private key used only by peer-workstation.
    ~/.ssh/id_ed25519.pub
        Public enrollment key printed when peer-workstation completes.

SECURITY NOTES
    Private keys are never read into the repository, copied from another machine,
    or overwritten. Newly generated unattended client keys have no passphrase;
    protect the user account and ~/.ssh permissions accordingly.

EXIT STATUS
    0 on success; non-zero for invalid arguments, unsafe key state, failed
    validation, or an incomplete bootstrap operation.

AUTHORS
    Terrydaktal and OpenAI Codex.
EOF
}

fail() {
	printf 'bootstrap: %s\n' "$*" >&2
	exit 1
}

while (($#)); do
	case $1 in
	--dry-run)
		dry_run=true
		shift
		;;
	--capture)
		capture=true
		shift
		;;
	--with-network)
		network=true
		shift
		;;
	--with-ufw)
		firewall=true
		shift
		;;
	--with-depth-preview)
		depth_preview=true
		shift
		;;
	--with-nebula | --nebula-only)
		[[ $nebula_mode == off ]] || fail 'choose one Nebula mode'
		nebula_mode=$1
		shift
		;;
	--role)
		(($# >= 2)) || fail '--role requires managed-target or peer-workstation'
		role_given=true
		ssh_machine_role=$2
		shift 2
		;;
	-h | --help)
		usage
		exit 0
		;;
	*) fail "unknown argument: $1" ;;
	esac
done

case $ssh_machine_role in
managed-target | peer-workstation) ;;
*) fail "invalid role: $ssh_machine_role" ;;
esac
readonly ssh_machine_role nebula_mode capture dry_run network firewall depth_preview
if $capture && { $role_given || $depth_preview || [[ $nebula_mode != off ]]; }; then
	fail '--capture cannot be combined with deployment options'
fi

run() {
	if $dry_run; then
		printf 'Would run:'
		printf ' %q' "$@"
		printf '\n'
	else
		"$@"
	fi
}

nebula_admin="${REPO_DIR%/*}/nebula-admin/scripts/mesh.py"
if [[ $nebula_mode != off && ! -x $nebula_admin ]]; then
	fail "restore the nebula-admin project alongside config (missing $nebula_admin)"
fi
if [[ $nebula_mode == --nebula-only ]]; then
	if $role_given || $network || $firewall || $depth_preview; then
		fail '--nebula-only cannot be combined with workstation options'
	fi
	run "$nebula_admin" install --apply
	exit 0
fi

# Use the same allowlist for preview, capture and restore.
backup_dir=
capture_file() {
	local live=$1 tracked=$2 backup tmp
	[[ -f $live && ! -L $live && ! $live -ef $tracked ]] || return 0
	if [[ ! -r $live ]]; then
		echo "Skipping unreadable file: $live" >&2
		return
	fi
	if cmp -s "$live" "$tracked"; then return; fi
	echo "Capture: $live -> $tracked"
	$apply || return 0
	if [[ -z $backup_dir ]]; then
		local state=${XDG_STATE_HOME:-$HOME/.local/state}/config-bootstrap
		mkdir -p "$state"
		backup_dir=$(mktemp -d "$state/capture.XXXXXXXX")
		echo "Original repository files: $backup_dir"
	fi
	backup="$backup_dir/${tracked#"$REPO_DIR"/}"
	mkdir -p "$(dirname "$backup")"
	cp -pT -- "$tracked" "$backup"
	tmp=$(mktemp "$tracked.XXXXXXXX")
	if ! cat -- "$live" >"$tmp" || ! chmod --reference="$tracked" "$tmp" || ! mv -T -- "$tmp" "$tracked"; then
		unlink "$tmp"
		fail "could not capture $live"
	fi
}

preserve() {
	local path=$1
	echo "Back up: $path -> $path.bak (numbered if occupied)"
	if $apply; then mv -T --backup=numbered -- "$path" "$path.bak"; fi
}

user_file() {
	local live=$1 tracked=$2 kind=${3:-config}
	if [[ $kind == external ]]; then
		$capture && return 0
		if [[ ! -x $tracked || ! -f $tracked ]]; then
			echo "External build missing, skipping: $tracked" >&2
			return
		fi
	elif [[ $kind == directory ]]; then
		[[ -d $tracked && ! -L $tracked ]] || fail "missing script directory: $tracked"
	else
		[[ -f $tracked && ! -L $tracked && -r $tracked ]] || fail "missing or unsafe source: $tracked"
	fi
	if $capture; then
		if [[ $kind == config || $kind == xfconf ]]; then capture_file "$live" "$tracked"; fi
		return 0
	fi
	# A parent directory may already point at the checkout. Moving the
	# apparent regular file would then replace our own source with a loop.
	[[ $live -ef $tracked ]] && return 0
	if [[ -L $live ]]; then
		local target
		target=$(readlink -m -- "$live")
		[[ $tracked == "$REPO_DIR"/tmux/* && ($target == "$REPO_DIR/tmux-simple/${tracked##*/}" ||
			($live == "$HOME/.tmux.conf" && $target == "$REPO_DIR/legacy/tmux/tmux.conf")) ]] ||
			fail "unexpected symlink: $live -> $target"
	elif [[ -e $live && ! -f $live ]]; then
		fail "not a regular file: $live"
	fi
	if [[ $kind == xfconf ]]; then
		if cmp -s "$live" "$tracked"; then return; fi
		if pgrep -u "$UID" -x xfconfd >/dev/null; then
			echo "Skipping $live: close Xfconf and rerun to restore the XML" >&2
			return
		fi
		echo "Install: $tracked -> $live"
		if $apply; then install -DT --backup=numbered -m 600 "$tracked" "$live"; fi
		return
	fi
	if [[ -e $live || -L $live ]]; then preserve "$live"; fi
	echo "Link: $live -> $tracked"
	if $apply; then
		mkdir -p "$(dirname "$live")"
		ln -sT -- "$tracked" "$live"
	fi
}

user_units=(wayland-scroll-daemon.service xremap-meta-keyboard.service krfb-tunnel.service
	copyq-window-toggle-loader.service kde-refresh-powerdevil-after-lock.service)

user_files() {
	local name config="$HOME/.config" data=${XDG_DATA_HOME:-$HOME/.local/share}
	local bin="$HOME/.local/bin" libexec="$HOME/.local/libexec/tmux"
	local tmux_config=${XDG_CONFIG_HOME:-$config}
	[[ $tmux_config == /* ]] || tmux_config=$config
	for name in kglobalshortcutsrc kdeglobals kwinrc kwinrulesrc kcminputrc plasma-localerc \
		kxkbrc powerdevilrc powermanagementprofilesrc plasmashellrc \
		plasma-org.kde.plasma.desktop-appletsrc baloofilerc mimeapps.list; do
		user_file "$config/$name" "$REPO_DIR/kde/$name"
	done
	user_file "$data/kwin/scripts/undo-window-resize" "$REPO_DIR/kde/kwin/scripts/undo-window-resize" directory
	user_file "$config/pcmanfm/default/pcmanfm.conf" "$REPO_DIR/pcmanfm/pcmanfm.conf"
	user_file "$config/libfm/libfm.conf" "$REPO_DIR/pcmanfm/libfm.conf"
	for name in pinned_apps.txt settings.txt window_size.txt; do
		user_file "$config/applicationlauncher/$name" "$REPO_DIR/applicationlauncher/$name"
	done

	user_file "$HOME/.gitconfig" "$REPO_DIR/git/gitconfig"
	user_file "$HOME/.codex/config.toml" "$REPO_DIR/codex/config.toml"
	user_file "$HOME/.bashrc" "$REPO_DIR/bash/.bashrc"
	user_file "$HOME/.nanorc" "$REPO_DIR/nano/.nanorc"
	for name in config.fish ls_colours.dircolors fish_frozen_theme.fish; do
		user_file "$config/fish/$name" "$REPO_DIR/fish/$name"
	done
	user_file "$data/fonts/HackTight-Regular.ttf" "$REPO_DIR/fish/fonts/hack-tight/HackTight-Regular.ttf" asset
	for name in accels.scm terminalrc; do
		user_file "$config/xfce4/terminal/$name" "$REPO_DIR/xfce4-terminal/$name"
	done
	user_file "$config/xfce4/xfconf/xfce-perchannel-xml/xfce4-terminal.xml" "$REPO_DIR/xfce4-terminal/xfce4-terminal.xml" xfconf

	user_file "$HOME/.tmux.conf" "$REPO_DIR/tmux/tmux.conf"
	user_file "$tmux_config/tmux-simple/tmux.conf" "$REPO_DIR/tmux/tmux.conf" alias
	user_file "$tmux_config/fish/functions/tmux.fish" "$REPO_DIR/tmux/tmux.fish"
	user_file "$libexec/integration.conf" "$REPO_DIR/tmux/integration.conf"
	user_file "$bin/tmux" "$HOME/repos/tmux/build/runtime/tmux" external
	user_file "$bin/tmux-mosh" "$HOME/Dev/tmux-mosh/tmux-mosh" external
	for name in attach-environment.sh clipboard.sh; do
		user_file "$libexec/$name" "$HOME/repos/tmux/scripts/$name" external
	done

	for name in copyq.conf copyq-commands.ini; do
		user_file "$config/copyq/$name" "$REPO_DIR/CopyQ/$name"
	done
	user_file "$bin/copyq-wayland-paste" "$REPO_DIR/CopyQ/copyq-wayland-paste.sh" helper
	for name in com.github.hluk.copyq.desktop import-environment.desktop; do
		user_file "$config/autostart/$name" "$REPO_DIR/autostart/$name"
	done
	for name in org.xfce.mousepad.desktop net.local.copyq.desktop; do
		user_file "$data/applications/$name" "$REPO_DIR/applications/$name"
	done
	user_file "$config/environment.d/90-nvidia-compute.conf" "$REPO_DIR/environment.d/90-nvidia-compute.conf"
	user_file "$config/environment.d/90-nvidia-vaapi.conf" "$REPO_DIR/environment.d/90-nvidia-vaapi.conf"
	user_file "$config/environment.d/90-triton.conf" "$REPO_DIR/environment.d/90-triton.conf"
	user_file "$bin/google-chrome-fast" "$REPO_DIR/chrome/google-chrome-fast" helper
	user_file "$config/chrome-flags.conf" "$REPO_DIR/chrome/chrome-flags.conf"

	for name in "${user_units[@]}" copyq-show-window.service; do
		user_file "$config/systemd/user/$name" "$REPO_DIR/systemd/user/$name"
	done
	user_file "$bin/kde-refresh-powerdevil-after-lock" "$REPO_DIR/systemd/user/kde-refresh-powerdevil-after-lock" helper
	if [[ -n $profile ]]; then
		user_file "$profile/user.js" "$REPO_DIR/firefox/user.js"
	fi
}

system_args=()
system_file() {
	local path=$1 target=${2:-/$1} mode=${3:-644}
	local source="$REPO_DIR/$path"
	[[ -f $source && ! -L $source && -r $source ]] || fail "missing or unsafe source: $source"
	if $capture; then
		if [[ $mode != 755 ]]; then capture_file "$target" "$source"; fi
	else
		system_args+=("$source" "$target" "$mode")
		if $dry_run; then echo "Install if changed: $source -> $target ($mode)"; fi
	fi
}

system_files() {
	local name
	for name in iw-regdomain modprobe.d/cfg80211-regdom.conf mkinitcpio.conf.d/20-wireless-regdb.conf \
		modules-load.d/uinput.conf ananicy.d/90-local-nice-values.rules systemd/system/nvidia-power-limit.service; do
		system_file "etc/$name"
	done
	for name in hdd-scheduler xremap kwin-reinit-on-hotplug rapl; do
		system_file "etc/udev/rules.d/99-$name.rules"
	done
	system_file etc/udev/kwin-monitor-change-reinit /usr/local/bin/kwin-monitor-change-reinit 755
	if $network; then
		for name in 20-connectivity 30-wifi-powersave-off 40-wifi-backend-iwd; do
			system_file "etc/NetworkManager/conf.d/$name.conf"
		done
		system_file etc/iwd/main.conf
		system_file etc/conf.d/wireless-regdom
	fi
	if $firewall; then
		for name in ufw.conf user.rules user6.rules; do
			system_file "etc/ufw/$name" "/etc/ufw/$name" 600
		done
	fi
}

firefox_profile() {
	local root="$HOME/.config/mozilla/firefox" path
	[[ -r $root/profiles.ini ]] || return 0
	path=$(awk '
		{ sub(/\r$/, "") }
		/^\[/ { install = /^\[Install/; profile = /^\[Profile/ }
		install && /^Default=./ { selected = substr($0, 9); exit }
		profile && /^Path=./ && !first { first = substr($0, 6) }
		END { print selected ? selected : first }
	' "$root/profiles.ini")
	[[ -n $path ]] || return 0
	[[ $path == /* ]] || path="$root/$path"
	if [[ -d $path ]]; then printf '%s\n' "$path"; fi
}

ssh_files() {
	user_file "$HOME/.ssh/config" "$REPO_DIR/ssh/config" ssh
	user_file "$HOME/.ssh/authorized_keys" "$REPO_DIR/ssh/authorized_keys" ssh
}

configure_outgoing_ssh_identity() {
	local role=$1
	local private_key="$HOME/.ssh/id_ed25519"
	local public_key="${private_key}.pub"
	local private_fingerprint
	local public_fingerprint

	mkdir -p "$HOME/.ssh"
	chmod 0700 "$HOME/.ssh"

	if [ "$role" = managed-target ]; then
		if [ -e "$private_key" ] || [ -e "$public_key" ]; then
			echo "ℹ managed-target: preserving the existing outgoing SSH identity"
		else
			echo "✔ managed-target: no outgoing SSH identity was generated"
		fi
		return 0
	fi

	command -v ssh-keygen >/dev/null 2>&1 || {
		echo "✗ ssh-keygen is required for the peer-workstation role" >&2
		return 1
	}

	if [ -L "$private_key" ] || [ -L "$public_key" ]; then
		echo "✗ Refusing to use a symlink as a peer-workstation SSH identity" >&2
		return 1
	fi
	if [ ! -e "$private_key" ] && [ -e "$public_key" ]; then
		echo "✗ $public_key exists without its private key; refusing to overwrite it" >&2
		return 1
	fi
	if [ -e "$private_key" ] && [ ! -e "$public_key" ]; then
		echo "✗ $private_key exists without $public_key; refusing unattended key repair" >&2
		return 1
	fi

	if [ ! -e "$private_key" ]; then
		(
			umask 077
			ssh-keygen -q -t ed25519 -a 100 -N '' \
				-C "$(id -un)@$(hostname)-peer-workstation" -f "$private_key"
		)
		echo "✔ Generated a unique peer-workstation SSH client identity"
	else
		echo "✔ Preserving the existing peer-workstation SSH client identity"
	fi

	[ -f "$private_key" ] && [ -f "$public_key" ] || {
		echo "✗ Peer-workstation SSH identity is incomplete" >&2
		return 1
	}
	chmod 0600 "$private_key"
	chmod 0644 "$public_key"
	private_fingerprint=$(ssh-keygen -lf "$private_key" | awk 'NR == 1 { print $2 }')
	public_fingerprint=$(ssh-keygen -lf "$public_key" | awk 'NR == 1 { print $2 }')
	if [ -z "$private_fingerprint" ] || [ "$private_fingerprint" != "$public_fingerprint" ]; then
		echo "✗ Peer-workstation private and public keys do not match" >&2
		return 1
	fi

	printf '✔ Peer-workstation enrollment fingerprint: %s\n' "$public_fingerprint"
	printf 'PEER_WORKSTATION_SSH_PUBLIC_KEY='
	cat "$public_key"
}

check_system() {
	local required_source
	local -a required_sources=(
		"$REPO_DIR/etc/iw-regdomain"
		"$REPO_DIR/etc/modprobe.d/cfg80211-regdom.conf"
		"$REPO_DIR/etc/mkinitcpio.conf.d/20-wireless-regdb.conf"
		"$REPO_DIR/etc/ssh/sshd_config.d/99-security.conf"
		"$REPO_DIR/firefox/install-autoconfig.sh"
		"$REPO_DIR/firefox/99-firefox-autoconfig.js"
		"$REPO_DIR/firefox/firefox-autoconfig.cfg"
		"$REPO_DIR/firefox/autoconfig/british-dictionary.js"
		"$REPO_DIR/firefox/autoconfig/reverse-autoscroll.js"
		"$REPO_DIR/firefox/autoscroll/ReverseAutoScrollChild.sys.mjs"
		"$REPO_DIR/firefox/autoscroll/scroll-range.sys.mjs"
		"$REPO_DIR/packages/asrock-nct6683-dkms-git/PKGBUILD"
		"$REPO_DIR/packages/asrock-nct6683-dkms-git/verify-dkms"
		"$REPO_DIR/packages/asrock-nct6683-dkms-git/75-asrock-nct6683-dkms.hook"
		"$REPO_DIR/packages/asrock-nct6683-dkms-git/asrock-nct6683.modules-load"
		"$REPO_DIR/packages/asrock-nct6683-dkms-git/asrock-nct6683.modprobe"
	)

	for required_source in "${required_sources[@]}"; do
		if [[ ! -f $required_source || ! -r $required_source || -L $required_source ]]; then
			echo "✗ Required repository source is missing: $required_source" >&2
			return 1
		fi
	done

	if $dry_run; then
		echo "Would install SSH policy, wireless-regdb, hunspell-en_gb and Firefox AutoConfig"
		echo "Would reload udev rules, verify the fan driver and rebuild initramfs"
		echo "Would enable available timesyncd, NVIDIA power-limit and SSH services and reload sshd"
		if $firewall; then echo "Would enable and start UFW if available"; fi
		return
	fi
	command -v pkexec >/dev/null || fail 'administrative authentication unavailable'
}

configure_system() {
	local bootstrap_user
	bootstrap_user="$(id -un)"
	# Variables in the quoted program expand in the administrative shell.
	# shellcheck disable=SC2016
	pkexec bash -c '
set -euo pipefail

repo_dir=$1
bootstrap_user=$2
firewall=$3
shift 3
package_dir="$repo_dir/packages/asrock-nct6683-dkms-git"
sshd_policy_source="$repo_dir/etc/ssh/sshd_config.d/99-security.conf"
sshd_policy_target=/etc/ssh/sshd_config.d/99-security.conf
legacy_installer_policy=/etc/ssh/sshd_config.d/20-cachyos-remote-admin.conf

command -v sshd >/dev/null 2>&1 || {
    echo "OpenSSH server is required before applying the SSH policy" >&2
    exit 1
}
install_config() {
    local source=$1 target=$2 mode=$3
    if [[ -L $target || ( -e $target && ! -f $target ) ]]; then
        echo "Refusing to replace unexpected target: $target" >&2
        exit 1
    fi
    if cmp -s "$source" "$target" && [[ $(stat -c %u:%g:%a "$target") == "0:0:$mode" ]]; then
        return
    fi
    install -DT --backup=numbered -m "$mode" "$source" "$target"
}

sshd -t -f "$sshd_policy_source"
install_config "$sshd_policy_source" "$sshd_policy_target" 644
if [[ -f $legacy_installer_policy ]] && cmp -s "$legacy_installer_policy" <(
    printf "%s\n" \
        "PermitRootLogin prohibit-password" \
        "PasswordAuthentication no" \
        "KbdInteractiveAuthentication no" \
        "PubkeyAuthentication yes"
); then
    rm -f "$legacy_installer_policy"
fi
sshd -t

while (( $# )); do
    install_config "$1" "$2" "$3"
    shift 3
done
systemctl daemon-reload
udevadm control --reload-rules
rm -f /etc/modprobe.d/nct6687-alias.conf
pacman -S --needed --noconfirm wireless-regdb hunspell-en_gb

bash "$repo_dir/firefox/install-autoconfig.sh"

# Firefox gives a page language an exact-match priority over the preferred
# dictionary. AutoConfig removes the bundled en-US entry, while this directory
# exposes only en-GB-large for all page editors.
firefox_dictionary_dir=/usr/local/share/firefox-dictionaries
install -d -m 0755 "$firefox_dictionary_dir"
find "$firefox_dictionary_dir" -mindepth 1 -maxdepth 1 -delete
ln -s /usr/share/hunspell/en_GB-large.aff "$firefox_dictionary_dir/en_GB-large.aff"
ln -s /usr/share/hunspell/en_GB-large.dic "$firefox_dictionary_dir/en_GB-large.dic"

# Remove aliases created by the previous workaround without deleting files
# owned by a real en-US dictionary package.
for suffix in aff dic; do
    legacy_hunspell_alias="/usr/share/hunspell/en_US.$suffix"
    if [[ -L $legacy_hunspell_alias &&
          $(readlink -f "$legacy_hunspell_alias") == "/usr/share/hunspell/en_GB-large.$suffix" ]]; then
        rm -f "$legacy_hunspell_alias"
    fi

    legacy_myspell_alias="/usr/share/myspell/dicts/en_US.$suffix"
    if [[ -L $legacy_myspell_alias ]]; then
        legacy_target=$(readlink "$legacy_myspell_alias")
        if [[ $legacy_target == "/usr/share/hunspell/en_US.$suffix" ||
              $legacy_target == "/usr/share/hunspell/en_GB-large.$suffix" ]]; then
            rm -f "$legacy_myspell_alias"
        fi
    fi
done

nct_package=asrock-nct6683-dkms-git
nct_install_required=0
if ! pacman -Qq "$nct_package" >/dev/null 2>&1; then
    nct_install_required=1
else
    for package_file in \
        /usr/lib/modules-load.d/asrock-nct6683.conf \
        /usr/lib/modprobe.d/asrock-nct6683.conf \
        /usr/lib/asrock-nct6683/verify-dkms; do
        if [[ $(pacman -Qqo "$package_file" 2>/dev/null || true) != "$nct_package" ]]; then
            nct_install_required=1
        fi
    done
fi

if ((nct_install_required)); then
    build_dependencies=(base-devel git dkms linux-cachyos-headers wireless-regdb)
    if pacman -Qq linux-cachyos-lts >/dev/null 2>&1; then
        build_dependencies+=(linux-cachyos-lts-headers)
    fi
    pacman -S --needed --noconfirm "${build_dependencies[@]}"

    bootstrap_home=$(getent passwd "$bootstrap_user" | cut -d: -f6)
    [[ -n $bootstrap_home ]] || {
        echo "Could not determine home directory for $bootstrap_user" >&2
        exit 1
    }
    runuser -u "$bootstrap_user" -- env HOME="$bootstrap_home" \
        bash -c '\''
set -euo pipefail
cd "$1"
makepkg --cleanbuild --clean --force --noconfirm
'\'' bash "$package_dir"
    package_path=$(runuser -u "$bootstrap_user" -- env HOME="$bootstrap_home" \
        bash -c '\''cd "$1" && makepkg --packagelist | tail -n 1'\'' bash "$package_dir")
    [[ -r $package_path ]] || {
        echo "Built NCT6683 package was not found: $package_path" >&2
        exit 1
    }
    pacman -U --noconfirm "$package_path"
fi

/usr/lib/asrock-nct6683/verify-dkms
mkinitcpio -P

enable_system_unit() {
    local unit=$1 mode=$2
    systemctl cat "$unit" >/dev/null 2>&1 || return 0
    if [[ $mode == now ]]; then
        systemctl enable --now "$unit"
    else
        systemctl enable "$unit"
    fi
}

enable_system_unit systemd-timesyncd.service now
enable_system_unit nvidia-power-limit.service enable
if [[ $firewall == true ]]; then enable_system_unit ufw.service now; fi
enable_system_unit sshd.service now
systemctl reload sshd.service
' bash "$REPO_DIR" "$bootstrap_user" "$firewall" "${system_args[@]}"
}

retire_legacy_files() {
	local svc name
	for svc in xremap-keyboard.service xremap-wheel.service; do
		if $dry_run; then
			echo "Would disable obsolete $svc if enabled"
		elif systemctl --user is-enabled "$svc" &>/dev/null; then
			systemctl --user disable --now "$svc"
		fi
	done
	for name in systemd/user/{xremap-keyboard,xremap-wheel,launch-taskbar-app@}.service \
		xremap/{keyboard,config,test_config}.yml; do
		local path="$HOME/.config/$name"
		if [[ -f $path || -L $path ]]; then preserve "$path"; fi
	done
}

clean_legacy_dictionaries() {
	# Remove profile dictionary copies created by the superseded workaround.
	# Firefox now reads the dedicated system directory configured in user.js.
	legacy_dictionary_dir="$profile/dictionaries"
	for dict in en-GB en_GB en-GB-large en_GB-large en-US en_US; do
		for suffix in aff dic; do
			legacy_dictionary="$legacy_dictionary_dir/$dict.$suffix"
			system_dictionary="/usr/share/hunspell/en_GB-large.$suffix"
			if [ -f "$legacy_dictionary" ] && [ -f "$system_dictionary" ] && cmp -s "$legacy_dictionary" "$system_dictionary"; then
				rm -f "$legacy_dictionary"
			fi
		done
	done
	rmdir "$legacy_dictionary_dir" 2>/dev/null || true
}

# Preflight every destination before replacing any preferences. A preview
# uses the same file lists, but never calls installers or service managers.
profile=$(firefox_profile)
if [[ -z $profile ]]; then echo "No Firefox profile found; rerun after first launch to link user.js" >&2; fi
apply=false
inspect_files() {
	system_args=()
	user_files
	system_files
	if ! $capture; then ssh_files; fi
}
if $dry_run; then
	echo "Dry run: no files or services will be changed."
	inspect_files
else
	inspect_files >/dev/null
	apply=true
fi
if $capture; then
	if $apply; then inspect_files; fi
	echo "Capture only: review the repository diff for local data before committing."
	exit 0
fi

if $apply; then
	command -v dconf >/dev/null || fail 'dconf is required to restore Mousepad preferences'
	ssh-keygen -lf "$REPO_DIR/ssh/authorized_keys" >/dev/null
	ssh -G -F "$REPO_DIR/ssh/config" ai >/dev/null
fi
[[ -r $REPO_DIR/mousepad/preferences.dconf ]] || fail 'missing Mousepad preferences'
check_system

if $depth_preview; then
	build="$REPO_DIR/kde/kwin/effects/desktop-depth-preview/build.sh"
	plugin=/usr/lib/qt6/plugins/kwin/effects/plugins/desktop-depth-preview.so
	if $dry_run; then
		echo "Would build and test $build, then install $plugin"
	else
		output=$(bash "$build" | tee /dev/stderr)
		binary=${output##*$'\n'}
		[[ -f $binary && ! -L $binary ]] || fail 'KWin build did not return a plugin'
		system_args+=("$binary" "$plugin" 755)
	fi
fi

retire_legacy_files
if $apply; then
	user_files
	chmod 600 "$REPO_DIR/codex/config.toml"
	mkdir -p "$HOME/.ssh"
	chmod 700 "$HOME/.ssh"
	chmod 600 "$REPO_DIR/ssh/config" "$REPO_DIR/ssh/authorized_keys"
	ssh_files
	configure_outgoing_ssh_identity "$ssh_machine_role"
	if [[ -n $profile ]]; then clean_legacy_dictionaries; fi
	dconf load /org/xfce/mousepad/preferences/ <"$REPO_DIR/mousepad/preferences.dconf"
else
	echo "Would set SSH permissions and configure identity for $ssh_machine_role"
	echo "Would clean legacy Firefox aliases and load Mousepad preferences from mousepad/preferences.dconf"
fi

run systemctl --user daemon-reload
for svc in "${user_units[@]}" ydotool.service; do
	if $dry_run; then
		echo "Would enable $svc if available"
	elif systemctl --user is-enabled "$svc" &>/dev/null; then
		echo "Already enabled: $svc"
	elif systemctl --user cat "$svc" &>/dev/null; then
		systemctl --user enable "$svc"
	else
		echo "User service not found, skipping: $svc" >&2
	fi
done

if $apply; then configure_system; fi
if [[ $nebula_mode == --with-nebula ]]; then
	run "$nebula_admin" install --apply
fi
echo "Finished (SSH role: $ssh_machine_role)."

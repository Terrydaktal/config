#!/usr/bin/env bash
# Exercise user provisioning with an isolated PATH and no administrative tools.
# The fixture scripts expand variables only inside the temporary home.
# shellcheck disable=SC2016
set -Eeuo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'find "$tmp" -depth -delete' EXIT
trap 'echo "bootstrap test failed on line $LINENO" >&2; tail -12 "$tmp/log" >&2' ERR
cd "$tmp"
home="$tmp/test home"
root="$home/Dev/config"
mkdir -p "$root" bin "$home/.config/fish" "$home/.ssh"
for cmd in awk bash cat chmod cmp cp dirname install ln mkdir mktemp mv readlink rmdir ssh ssh-keygen stat unlink; do
	ln -s "$(command -v "$cmd")" "bin/$cmd"
done

# Use the real file list without copying workstation data or other repositories.
git -C "$repo" ls-files -z | while IFS= read -r -d '' path; do
	mkdir -p "$(dirname "$root/$path")"
	printf 'repo\n' >"$root/$path"
done
cp "$repo/ssh/"{config,authorized_keys} "$root/ssh/"
# Replace just the administrative invocation, preserving preflight. Redirect
# reads of system snapshots during capture to a fixture outside the checkout.
sed -e '/administrative authentication unavailable/d' \
	-e '/^configure_system() {/,/^retire_legacy_files() {/c\
configure_system() { printf "%s\\n" "${system_args[@]}" > "$HOME/system-plan"; }\
retire_legacy_files() {' \
	-e 's|capture_file "$target" "$source"|capture_file "$HOME/system$target" "$source"|' \
	"$repo/bootstrap.sh" >"$root/bootstrap.sh"
grep -q 'system-plan' "$root/bootstrap.sh"
cat >bin/systemctl <<'EOF'
#!/bin/bash
echo "$*" >>"$HOME/actions"
[[ $2 != is-enabled ]]
EOF
printf '#!/bin/bash\necho dconf >>"$HOME/actions"\n' >bin/dconf
printf '#!/bin/bash\n[[ -e $HOME/xfconf-running ]]\n' >bin/pgrep
mesh="$home/Dev/nebula-admin/scripts/mesh.py"
mkdir -p "${mesh%/*}"
printf '#!/bin/bash\necho "mesh $*" >>"$HOME/actions"\n' >"$mesh"
chmod +x bin/{systemctl,dconf,pgrep} "$mesh"
run() {
	env -i HOME="$home" PATH="$tmp/bin" LC_ALL=C bash "$root/bootstrap.sh" "$@" >"$tmp/log" 2>&1
}
reject() {
	if run "$@"; then
		echo "Unexpected success: $*" >&2
		exit 1
	fi
}
snapshot() {
	find "$home" -printf '%P %y %m %l\n' | sort
	find "$home" -type f -exec sha256sum {} + | sort
}

printf 'local\n' >"$home/.bashrc"
printf 'old\n' >"$home/.bashrc.bak"
printf 'live\n' >"$home/.config/fish/config.fish"
printf 'private\n' >"$home/.ssh/id_ed25519"
printf 'old ssh\n' >"$home/.ssh/config"
ff="$home/.config/mozilla/firefox"
mkdir -p "$ff/other" "$ff/new profile"
printf '[Profile0]\nPath=other\n[InstallABC]\nDefault=new profile\n' >"$ff/profiles.ini"
mkdir -p "$home/system/etc/modules-load.d"
printf 'custom\n' >"$home/system/etc/modules-load.d/uinput.conf"

chmod -x "$mesh"
reject --nebula-only
reject --with-nebula
run --dry-run
chmod +x "$mesh"
snapshot >before
run --dry-run --with-network --with-ufw --with-depth-preview --with-nebula
grep -Fq '/etc/ufw/user.rules' log
grep -Fq 'desktop-depth-preview.so' log
run --dry-run --nebula-only
grep -Fq 'nebula-admin/scripts/mesh.py install --apply' log
run --capture --dry-run
grep -Fq '.bashrc' log
reject --capture --with-nebula
reject --capture --role peer-workstation
reject --nebula-only --with-network
reject --role invalid
reject --unknown
snapshot | diff -u before -
echo 'preview and invalid flags: passed'

ln -s "$home/foreign" "$home/.ssh/authorized_keys"
reject
grep -q 'unexpected symlink' log
unlink "$home/.ssh/authorized_keys"
[[ ! -e $home/actions && ! -L $home/.bashrc ]]
echo 'preflight: passed'

run --capture
[[ $(cat "$root/bash/.bashrc") == local && ! -L $home/.bashrc ]]
[[ $(cat "$root/etc/modules-load.d/uinput.conf") == custom ]]
cmp "$root/ssh/config" "$repo/ssh/config"
[[ $(cat "$home"/.local/state/config-bootstrap/capture.*/bash/.bashrc) == repo ]]
[[ ! -e $home/actions && ! -e $home/system-plan ]]
snapshot >before
run --capture
snapshot | diff -u before -
echo 'capture, backup, SSH exclusion and repeat capture: passed'

# A symlinked parent makes the live file and the tracked file identical.
ln -s "$root/CopyQ" "$home/.config/copyq"
printf 'preferred\n' >"$root/bash/.bashrc"
touch "$home/xfconf-running"
run
[[ -f $root/CopyQ/copyq.conf && ! -L $root/CopyQ/copyq.conf ]]
xml="$home/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-terminal.xml"
[[ ! -e $xml && -L $home/.bashrc && $(cat "$home/.bashrc") == preferred ]]
[[ $(cat "$home/.bashrc.bak") == local && $(cat "$home/.bashrc.bak.~1~") == old ]]
[[ -L $home/.config/fish/config.fish && -L $home/.local/bin/copyq-wayland-paste ]]
[[ -L $home/.tmux.conf && -L $home/.local/libexec/tmux/integration.conf ]]
[[ -L $ff/new\ profile/user.js && ! -e $ff/other/user.js ]]
[[ $(cat "$home/.ssh/id_ed25519") == private && $(cat "$home/.ssh/config.bak") == 'old ssh' ]]
[[ $(stat -c %a "$home/.ssh") == 700 && $(stat -Lc %a "$home/.ssh/config") == 600 ]]
grep -Fxq /etc/modules-load.d/uinput.conf "$home/system-plan"
if grep -Eq '/etc/(ufw|iwd)/' "$home/system-plan"; then exit 1; fi
echo 'restore, backup rotation, Firefox selection and default scope: passed'

unlink "$home/xfconf-running"
run --with-ufw --with-network --with-nebula
grep -Fxq /etc/ufw/user.rules "$home/system-plan"
grep -Fxq /etc/iwd/main.conf "$home/system-plan"
grep -Fxq 'mesh install --apply' "$home/actions"
[[ -f $xml && ! -L $xml ]]
: >"$home/actions"
snapshot >before
run --with-ufw --with-network --with-nebula
: >"$home/actions"
snapshot | diff -u before -
echo 'opt-in scope and repeat restore: passed'

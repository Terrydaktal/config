#!/usr/bin/env bash
# Exercise image publication without touching the desktop clipboard or keyboard.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
temporary=$(mktemp -d)
trap 'rm -rf -- "$temporary"' EXIT
mkdir -p "$temporary/bin" "$temporary/runtime"
for tool in ydotool kdotool wl-paste; do
	ln -s "$here/test-tools/$tool" "$temporary/bin/$tool"
done
export PATH="$temporary/bin:$PATH" XDG_RUNTIME_DIR="$temporary/runtime"
export PASTE_TEST_RECORD="$temporary/keys" PASTE_FOCUS_RECORD="$temporary/focus"
export PASTE_IMAGE_RECORD="$temporary/images" PASTE_IMAGE_FIXTURE="$temporary/image.png"
export PASTE_FOCUS_MODE=ready COPYQ_PASTE_MIME=image/png
# Independently specified 1x1 PNG, not clipboard data from the user's session.
printf '%s' 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aXioAAAAASUVORK5CYII=' |
	base64 --decode >"$PASTE_IMAGE_FIXTURE"
COPYQ_PASTE_SHA256=$(sha256sum "$PASTE_IMAGE_FIXTURE")
export COPYQ_PASTE_SHA256="${COPYQ_PASTE_SHA256%% *}"

jq -er '.[] | [.id, .mode, .exit_code, .pastes, .image_queries] | @tsv' \
	"$here/test-tools/paste-image-cases.json" >"$temporary/cases.tsv"
while IFS=$'\t' read -r case_id mode expected_status expected_pastes expected_queries; do
	export PASTE_IMAGE_MODE="$mode" WAYLAND_MODIFIER_STATE_FILE="$temporary/$mode-modifiers"
	: >"$PASTE_TEST_RECORD"
	: >"$PASTE_FOCUS_RECORD"
	: >"$PASTE_IMAGE_RECORD"
	set +e
	timeout 8s bash "$here/copyq-wayland-paste.sh" 2>"$temporary/$mode-error"
	status=$?
	set -e
	pastes=$(rg -c -- '^key --key-delay 0 29:1 47:1 47:0 29:0$' "$PASTE_TEST_RECORD" || true)
	if [[ $status -ne $expected_status || ${pastes:-0} -ne $expected_pastes ]]; then
		printf 'FAIL: %s: expected status=%s/pastes=%s, got status=%s/pastes=%s\n' \
			"$case_id" "$expected_status" "$expected_pastes" "$status" "${pastes:-0}" >&2
		exit 1
	fi
	if ((expected_pastes > 0)) && ! rg -qx "image-before-paste $expected_queries" "$PASTE_TEST_RECORD"; then
		printf 'FAIL: %s: paste did not wait for the selected image\n' "$case_id" >&2
		exit 1
	fi
	[[ -s "$PASTE_IMAGE_RECORD" ]]
	printf 'PASS: %s\n' "$case_id"
done <"$temporary/cases.tsv"

mkdir -p "$temporary/service-bin"
for tool in bash id flock timeout sleep wc sha256sum; do
	ln -s "$(command -v "$tool")" "$temporary/service-bin/$tool"
done
for tool in ydotool kdotool; do
	ln -s "$here/test-tools/$tool" "$temporary/service-bin/$tool"
done
: >"$PASTE_TEST_RECORD"
set +e
env "PATH=$temporary/service-bin" bash "$here/copyq-wayland-paste.sh" 2>"$temporary/missing-tool-error"
status=$?
set -e
[[ $status -eq 7 && ! -s "$PASTE_TEST_RECORD" ]]
printf 'PASS: PASTE-IMAGE-MISSING-READER\n'

set +e
COPYQ_PASTE_SHA256=invalid bash "$here/copyq-wayland-paste.sh" 2>"$temporary/invalid-hash-error"
status=$?
set -e
[[ $status -eq 7 && ! -s "$PASTE_TEST_RECORD" ]]
printf 'PASS: PASTE-IMAGE-INVALID-FINGERPRINT\n'

# Firefox

Profile preferences, shared AutoConfig modules, and the new-window helper.

```text
firefox/
|-- user.js
|-- 99-firefox-autoconfig.js
|-- firefox-autoconfig.cfg
|-- install-autoconfig.sh
|-- firefox-new-window-fast
|-- autoconfig/
|   |-- british-dictionary.js
|   `-- reverse-autoscroll.js
|-- autoscroll/
|   |-- ReverseAutoScrollChild.sys.mjs
|   |-- scroll-range.sys.mjs
|   `-- test_scroll_range.mjs
|-- test_autoconfig.mjs
`-- README.md
```

## Preferences

`user.js` is read at Firefox startup, not continuously watched. It configures:

- Session restoration, no bookmark bar, 16-pixel minimum tab width, disabled
  smart tab groups, and disabled Ctrl+Q quit shortcut.
- Middle-click autoscroll enabled, middle-click selection paste disabled,
  and the checked-in smooth-scroll/wheel timing preferences.
- British spellcheck (`en-GB-large`), spellchecking for single-line and
  multiline fields, and preferred web languages `en-GB, en`.
- Eight site-isolated content processes per site, custom content-blocking
  preferences, and the checked-in form/privacy preferences.
- Hardware video decoding enabled, without the commented force-enable override.
  This alone does not install NVIDIA VA-API support or prove decoding is active.
- `layout.css.devPixelsPerPx="1.0"`. The Google URL-bar placeholder is text,
  not a replacement for the new-tab page or a search-engine configuration.

The Cloudflare `network.trr.uri` specifies a resolver endpoint; this file does
not set a TRR mode that forces DNS-over-HTTPS.

## AutoConfig Modules

```text
defaults/pref/99-firefox-autoconfig.js
  -> firefox-autoconfig.cfg
     -> autoconfig/british-dictionary.js
     -> autoconfig/reverse-autoscroll.js
     -> optional applicationlauncher-audio-bridge.js
```

`99-firefox-autoconfig.js` selects the shared loader with unobscured,
unsandboxed AutoConfig. These files run privileged browser code and must come
from a trusted source. The loader isolates module failures rather than making
an optional applicationlauncher integration a requirement for browser startup.

`british-dictionary.js` removes the built-in US dictionary registration, with
startup retries, so it cannot override the British system dictionary on a
page tagged US English. The dedicated dictionary directory contains only
British dictionary files. This uses the installed Hunspell dictionary, not a
dictionary extension, and does not replace system-wide US dictionary files.

`reverse-autoscroll.js` registers the actor in `autoscroll/` to handle reversed
scroll ranges such as ChatGPT's `column-reverse` conversation. The range can
have a negative minimum and a zero maximum; zero maximum is not evidence that
the element cannot scroll. The patch preserves Firefox's native autoscroll
instead of rewriting the site's layout. It is guarded for unsupported browser
APIs and can be disabled with `config.reverseAutoscroll.enabled=false` before
restarting Firefox.

The optional audio bridge belongs to the separate applicationlauncher project.
Its installed filename is `applicationlauncher-audio-bridge.js`, not a
dictionary module. This repository's installer preserves an already installed
bridge and routes its loader through the shared AutoConfig entry point.

## Installation Order

1. Install Firefox and `hunspell-en_gb` for the intended machine.
2. Prepare `/usr/local/share/firefox-dictionaries` with `en-GB-large.aff` and
   `en-GB-large.dic` linked to `/usr/share/hunspell/en_GB-large.*`.
3. Install AutoConfig with `sudo bash firefox/install-autoconfig.sh` from the
   repository root. Its optional first argument selects a Firefox installation
   directory; the default is `/usr/lib/firefox`.
4. Link `user.js` into the intended Firefox profile and fully restart Firefox.

`bootstrap.sh` performs this provisioning, including the dictionary package
and dedicated directory. It reads
`~/.config/mozilla/firefox/profiles.ini`, preferring an installation's default
profile and otherwise the first profile path, to select the `user.js` target.
It does not configure every profile automatically. Review the selected profile
and existing files before running the full bootstrap, which also configures
unrelated system settings. Only `--capture` imports differing local preferences.

`install-autoconfig.sh` installs the shared loader, selector, and modules;
it does not install the dictionary package or create the dictionary directory.
It installs dependencies before switching the selector, preserves an existing
audio bridge, and backs up the former dictionary-only loader when present.
The profile link alone is therefore not the complete spellcheck setup.
AutoConfig is installed at browser-installation scope and can affect every
profile using that Firefox installation; `user.js` is profile-specific.

## New Windows

`firefox-new-window-fast` accepts no required input. It uses a nonblocking
runtime lock to skip overlapping requests and tries the first
`org.mozilla.firefox.*` endpoint it finds on the user D-Bus to open a new
Google window. If there is no matching endpoint or the call fails, it runs
`/usr/lib/firefox/firefox --new-window https://www.google.com/`.

[xremap](../xremap/README.md) uses this helper for Ctrl+Meta+4. It does not
change Firefox's ordinary new-tab or home-page preferences. Ctrl+4 follows
the generic [taskbar launch helper](../kwin/README.md).

## Verification

Run from the repository root; these tests do not launch Firefox:

```sh
node --test firefox/test_autoconfig.mjs firefox/autoscroll/test_scroll_range.mjs
```

After provisioning and restarting, inspect `about:config` for the dictionary
path/default, and the text field's Languages menu for the British dictionary.
`about:support` describes the browser's actual graphics and decoding state;
preference presence alone is not a graphics diagnostic.

# Mousepad

Editor preferences exported from dconf. The desktop launcher and MIME
associations are stored separately from the editor's own settings.

```text
mousepad/
|-- preferences.dconf
`-- README.md
```

## Preferences

`preferences.dconf` sets the Oblivion color scheme, `Monospace 17`, line
numbers, word wrap, four-column tabs, and spaces for indentation. It disables
the default monospace font so the explicit font is used. Session state,
recent documents, and unsaved editor contents are not exported here.

Import from the repository root:

```sh
dconf load /org/xfce/mousepad/preferences/ < mousepad/preferences.dconf
```

`bootstrap.sh` requires `dconf` and stops if it is unavailable. The import
writes only the tracked keys and does not reset the whole Mousepad subtree.
Later changes made in Mousepad go to dconf, not automatically back into this
export.

## Launching And File Types

[`../applications/org.xfce.mousepad.desktop`](../applications/org.xfce.mousepad.desktop)
launches Mousepad and its preferences on native Wayland with `GDK_BACKEND=wayland`.
Bootstrap links it at `~/.local/share/applications/org.xfce.mousepad.desktop`.

[`../kde/mimeapps.list`](../kde/mimeapps.list) makes Mousepad the default for
plain text, `application/x-zerosize`, and `application/octet-stream`, among
other types. Files without an extension are opened according to their detected
MIME type, not merely their lack of an extension. The octet-stream association
also covers files that are actually binary. This dconf export does not itself
register file associations.

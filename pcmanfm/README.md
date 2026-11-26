# PCManFM And LibFM

PCManFM window preferences and the shared LibFM file-management settings.

```text
pcmanfm/
|-- pcmanfm.conf
|-- libfm.conf
`-- README.md
```

## Configuration

`pcmanfm.conf` selects list view, hidden files, newest-modified-first sorting,
an editable path bar, Places sidebar, status bar, and new-tab/navigation/home
toolbar buttons. Tabs are not always shown. The stored window size is
1511x958. Startup/removable mounting and autorun are enabled; tabs close when
their volume is unmounted.

`libfm.conf` uses double-click activation, trash with deletion/trash
confirmation, an ask-on-drop action, and no quick execution. It selects
`xfce4-terminal` as the terminal and `peazip` as the archiver. Thumbnail
display is off; icon sizes and Places visibility are stored in this file.

## Installation And Related Settings

| File | Linked destination |
| --- | --- |
| `pcmanfm.conf` | `~/.config/pcmanfm/default/pcmanfm.conf` |
| `libfm.conf` | `~/.config/libfm/libfm.conf` |

`bootstrap.sh` migrates existing active files and creates these links.
PCManFM/LibFM can rewrite them, so close the application before replacing
configuration and review resulting repository changes.

The [Fish alias](../fish/README.md) separately starts PCManFM with
`GDK_DPI_SCALE=1.5`. Directory MIME associations live in
[`../kde/mimeapps.list`](../kde/mimeapps.list); numbered taskbar launches use
[`../kwin/launch-taskbar-app.sh`](../kwin/README.md). Neither setting is
implemented by these two preference files.

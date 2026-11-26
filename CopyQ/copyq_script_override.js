var COPYQ_TRANSIENT_MIME = 'application/x-assistant-dictation-transient';

function copyqClipboardPayloadFromCurrentData() {
    var item = {};
    var formats = dataFormats();

    for (var i = 0; i < formats.length; ++i) {
        var format = str(formats[i]);
        if (!format.startsWith('application/x-copyq-'))
            item[format] = data(format);
    }

    return item;
}

function copyqClipboardPayloadFromItem(item) {
    var payload = {};

    for (var format in item) {
        if (!format.startsWith('application/x-copyq-'))
            payload[format] = item[format];
    }

    return payload;
}

function copyqClipboardPayloadHasBytes(item) {
    for (var format in item) {
        if (item[format].length > 0)
            return true;
    }

    return false;
}

function copyqRestoreLastStoredClipboardItem() {
    if (size() === 0)
        return false;

    var item = copyqClipboardPayloadFromItem(getItem(0));
    if (!copyqClipboardPayloadHasBytes(item))
        return false;

    serverLog('Ignoring empty clipboard update and restoring the latest item');
    copy(item);
    return true;
}

var copyqDefaultOnClipboardChanged = global.onClipboardChanged;

global.onClipboardChanged = function() {
    // PRIMARY changes are selections, not explicit clipboard copies.
    if (!isClipboard()) {
        copyqDefaultOnClipboardChanged();
        return;
    }

    // Transient dictation paste payloads must not be recorded in CopyQ history.
    if (data(COPYQ_TRANSIENT_MIME).length > 0 ||
        hasClipboardFormat(COPYQ_TRANSIENT_MIME)) {
        return;
    }

    var item = copyqClipboardPayloadFromCurrentData();

    if (!copyqClipboardPayloadHasBytes(item)) {
        // A queued empty event must not replace a newer CopyQ-owned offer.
        if (hasClipboardFormat('application/x-copyq-owner'))
            return;
        if (!copyqRestoreLastStoredClipboardItem())
            updateClipboardData();
        return;
    }

    if (!hasData()) {
        // Preserve non-empty whitespace and binary data that hasData() ignores.
        updateClipboardData();
        copy(item);
        return;
    }

    if (runAutomaticCommands()) {
        saveData();
        updateClipboardData();

        // Automatic commands can transform clipboard data before it is saved.
        item = copyqClipboardPayloadFromCurrentData();
        if (copyqClipboardPayloadHasBytes(item))
            copy(item);
    } else {
        clearClipboardData();
    }
};

function runPasteWithYdotool() {
    // The native activation supplies an immutable copy of the clicked item.
    var imageMime = '';
    var imageSha256 = '';
    var imageFormats = ['image/png', 'image/jpeg', 'image/webp', 'image/bmp', 'image/gif'];
    for (var i = 0; i < imageFormats.length; ++i) {
        var image = data(imageFormats[i]);
        if (image.length > 0) {
            imageMime = imageFormats[i];
            imageSha256 = str(sha256sum(image));
            break;
        }
    }

    var runtime = str(env('XDG_RUNTIME_DIR'));
    if (!runtime)
        runtime = '/run/user/1000';

    var socket = str(env('YDOTOOL_SOCKET'));
    if (!socket)
        socket = runtime + '/.ydotool_socket';

    var helper = Dir().homePath() + '/Dev/config/CopyQ/copyq-wayland-paste.sh';

    var p = execute(
        'env',
        'YDOTOOL_SOCKET=' + socket,
        'COPYQ_PASTE_MIME=' + imageMime,
        'COPYQ_PASTE_SHA256=' + imageSha256,
        helper
    );

    if (!p)
        throw 'Failed to start copyq-wayland-paste';

    if (p.exit_code !== 0)
        throw 'copyq-wayland-paste failed: ' + str(p.stderr);
}

global.paste = function() {
    hide();
    runPasteWithYdotool();
};

global.focusPrevious = function() {
    hide();
};

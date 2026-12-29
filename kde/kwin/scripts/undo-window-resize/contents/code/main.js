const windows = new Map();
const historyLimit = 5;

function floating(window) {
    return !window.specialWindow && !window.fullScreen &&
        window.maximizeMode === 0 && !window.tile;
}

function differentFrame(a, b) {
    return a.x !== b.x || a.y !== b.y || a.width !== b.width || a.height !== b.height;
}

function rectangle(g) {
    return {x: g.x, y: g.y, width: g.width, height: g.height};
}

function remember(stack, frame) {
    stack.push(rectangle(frame));
    if (stack.length > historyLimit) {
        stack.shift();
    }
}

function recordGesture(state, current) {
    // Wayland can apply the final (or Escape-cancelled) frame after the finish
    // signal. Compare against the settled frame when the history is needed.
    if (state.pending && differentFrame(state.pending, current)) {
        remember(state.history, state.pending);
        state.redo.length = 0;
    }
    state.pending = null;
}

function onScreen(target) {
    return workspace.screens.some(function (screen) {
        const g = screen.geometry;
        return target.x < g.x + g.width && target.x + target.width > g.x &&
            target.y < g.y + g.height && target.y + target.height > g.y;
    });
}

function watch(window) {
    const id = String(window.internalId);
    if (window.specialWindow || windows.has(id)) {
        return;
    }
    const state = {start: null, resized: false, pending: null, history: [], redo: []};
    windows.set(id, state);
    window.interactiveMoveResizeStarted.connect(function () {
        if ((window.move || window.resize) && floating(window)) {
            const g = window.frameGeometry;
            recordGesture(state, g);
            state.start = rectangle(g);
            state.resized = false;
        }
    });
    window.interactiveMoveResizeStepped.connect(function (g) {
        if (state.start && window.resize) {
            state.resized = g.width !== state.start.width || g.height !== state.start.height;
        }
    });
    window.interactiveMoveResizeFinished.connect(function () {
        if (state.start && floating(window) &&
                (state.resized || differentFrame(state.start, window.frameGeometry))) {
            state.pending = state.start;
        }
        state.start = null;
    });
    window.frameGeometryChanged.connect(function () {
        // A late Escape acknowledgement must not become a move if the app
        // subsequently changes its own position before the next shortcut.
        if (state.pending && !differentFrame(state.pending, window.frameGeometry)) {
            state.pending = null;
        }
    });
}

workspace.windowAdded.connect(watch);
workspace.windowRemoved.connect(function (window) {
    windows.delete(String(window.internalId));
});
workspace.windowList().forEach(watch);

function validFrame(g) {
    return g && [g.x, g.y, g.width, g.height].every(Number.isFinite) && g.width > 0 && g.height > 0;
}

function geometryHistory(request) {
    const window = workspace.windowList().find(function (candidate) {
        return String(candidate.internalId) === request.id && candidate.pid === request.pid;
    });
    const state = window && windows.get(request.id);
    if (!state) {
        return {missing: true};
    }
    if (request.action === "capture") {
        // Snapshot a settled gesture without consuming the original window's history.
        const snapshot = {pending: state.pending, history: state.history.slice(), redo: state.redo.slice()};
        if (!window.move && !window.resize) {
            recordGesture(snapshot, window.frameGeometry);
        }
        return {history: snapshot.history, redo: snapshot.redo};
    }
    const redo = request.redo === undefined ? [] : request.redo;
    if (request.action !== "apply" || !request.source || request.source === request.id ||
            !Array.isArray(request.history) || !Array.isArray(redo) ||
            request.history.length + redo.length > historyLimit ||
            !request.history.every(validFrame) || !redo.every(validFrame)) {
        return {invalid: true};
    }
    if (!state.transferredFrom) {
        // A gesture on the replacement takes precedence over the old redo branch.
        if (!state.history.length && !state.redo.length) {
            state.redo = redo.map(rectangle);
        }
        const available = historyLimit - state.redo.length;
        state.history = available ? request.history.map(rectangle).concat(state.history).slice(-available) : [];
        state.transferredFrom = request.source;
    }
    return {applied: state.transferredFrom === request.source};
}

// KWin scripts have separate JS engines. This unbound action wakes the
// resident script only while the updater's one-shot D-Bus exchange is open.
registerShortcut("ApplicationLauncherResizeHistory", "Application Launcher resize history handoff", "", function () {
    const service = "com.terrydaktal.ApplicationLauncher.ResizeUndo";
    const path = "/ResizeUndo";
    const iface = "com.terrydaktal.ApplicationLauncher.Placement1";
    callDBus(service, path, iface, "GetResizeUndoRequest", function (payload) {
        const request = JSON.parse(payload);
        callDBus(request.reply, path, iface, "Result", request.nonce, JSON.stringify({ok: geometryHistory(request)}));
    });
});

function restoreGeometry(redo) {
    const window = workspace.activeWindow;
    if (!window || window.move || window.resize || !floating(window)) {
        return;
    }
    const state = windows.get(String(window.internalId));
    if (!state) {
        return;
    }
    recordGesture(state, window.frameGeometry);
    const source = redo ? state.redo : state.history;
    const destination = redo ? state.history : state.redo;
    while (source.length) {
        const target = source.pop();
        // A disconnected monitor must not block older, usable positions.
        if (onScreen(target) && differentFrame(target, window.frameGeometry)) {
            remember(destination, window.frameGeometry);
            window.frameGeometry = target;
            return;
        }
    }
}

registerShortcut("UndoLastWindowResize", "Undo Last Window Resize", "", function () {
    restoreGeometry(false);
});
registerShortcut("RedoLastWindowResize", "Redo Last Window Resize", "", function () {
    restoreGeometry(true);
});

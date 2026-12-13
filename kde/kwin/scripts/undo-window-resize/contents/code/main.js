const windows = new Map();
const historyLimit = 5;

function floating(window) {
    return window.resizeable && !window.specialWindow && !window.fullScreen &&
        window.maximizeMode === 0 && !window.tile;
}

function differentSize(a, b) {
    return a.width !== b.width || a.height !== b.height;
}

function rectangle(g) {
    return {x: g.x, y: g.y, width: g.width, height: g.height};
}

function recordResize(state, current) {
    // Wayland can apply the final (or Escape-cancelled) size after the finish
    // signal. Compare against the settled frame when the history is needed.
    if (state.pending && differentSize(state.pending, current)) {
        state.history.push(state.pending);
        if (state.history.length > historyLimit) {
            state.history.shift();
        }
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
    const state = {start: null, pending: null, history: []};
    windows.set(id, state);
    window.interactiveMoveResizeStarted.connect(function () {
        if (window.resize && floating(window)) {
            const g = window.frameGeometry;
            recordResize(state, g);
            state.start = rectangle(g);
        }
    });
    window.interactiveMoveResizeStepped.connect(function (g) {
        if (state.start && differentSize(state.start, g)) {
            state.pending = state.start;
            state.start = null;
        }
    });
    window.interactiveMoveResizeFinished.connect(function () {
        state.start = null;
    });
}

workspace.windowAdded.connect(watch);
workspace.windowRemoved.connect(function (window) {
    windows.delete(String(window.internalId));
});
workspace.windowList().forEach(watch);

function resizeHistory(request) {
    const window = workspace.windowList().find(function (candidate) {
        return String(candidate.internalId) === request.id && candidate.pid === request.pid;
    });
    const state = window && windows.get(request.id);
    if (!state) {
        return {missing: true};
    }
    if (request.action === "capture") {
        // Include a settled pending resize without changing the original's stack.
        const history = state.history.slice();
        if (!window.resize && state.pending && differentSize(state.pending, window.frameGeometry)) {
            history.push(state.pending);
        }
        return {history: history.slice(-historyLimit)};
    }
    if (request.action !== "apply" || request.source === request.id ||
            !Array.isArray(request.history) || request.history.length > historyLimit ||
            !request.history.every(function (g) {
                return g && [g.x, g.y, g.width, g.height].every(Number.isFinite) && g.width > 0 && g.height > 0;
            })) {
        return {invalid: true};
    }
    if (!state.transferredFrom) {
        // The replacement might already have been resized by the user.
        state.history = request.history.map(rectangle).concat(state.history).slice(-historyLimit);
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
        callDBus(request.reply, path, iface, "Result", request.nonce, JSON.stringify({ok: resizeHistory(request)}));
    });
});

registerShortcut("UndoLastWindowResize", "Undo Last Window Resize", "", function () {
    const window = workspace.activeWindow;
    if (!window || window.move || window.resize || !floating(window)) {
        return;
    }
    const state = windows.get(String(window.internalId));
    if (!state) {
        return;
    }
    recordResize(state, window.frameGeometry);
    while (state.history.length) {
        const target = state.history.pop();
        // A disconnected monitor must not block older, usable positions.
        if (onScreen(target)) {
            window.frameGeometry = target;
            return;
        }
    }
});

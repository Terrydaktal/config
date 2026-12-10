const windows = new Map();
const historyLimit = 5;

function floating(window) {
    return window.resizeable && !window.specialWindow && !window.fullScreen &&
        window.maximizeMode === 0 && !window.tile;
}

function differentSize(a, b) {
    return a.width !== b.width || a.height !== b.height;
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
            state.start = {x: g.x, y: g.y, width: g.width, height: g.height};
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

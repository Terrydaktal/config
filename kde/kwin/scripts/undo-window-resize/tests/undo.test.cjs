const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const test = require("node:test");

function signal() {
    const handlers = [];
    return {connect: fn => handlers.push(fn), emit: arg => handlers.forEach(fn => fn(arg))};
}

const original = {x: 100, y: 120, width: 300, height: 200};
const larger = {x: 75, y: 95, width: 325, height: 225};
function window(id) {
    let frame = {...original};
    return {internalId: id, pid: 100, resizeable: true, maximizeMode: 0,
        frameGeometryChanged: signal(),
        get frameGeometry() { return frame; },
        set frameGeometry(next) {
            const previous = frame;
            frame = next;
            this.frameGeometryChanged.emit(previous);
        },
        interactiveMoveResizeStarted: signal(), interactiveMoveResizeStepped: signal(),
        interactiveMoveResizeFinished: signal()};
}

function fixture() {
    const first = window("1");
    const windows = new Set([first]);
    const ws = {windowAdded: signal(), windowRemoved: signal(), windowList: () => [...windows],
        activeWindow: first, screens: [{geometry: {x: 0, y: 0, width: 1000, height: 800}}]};
    ws.windowAdded.connect(w => windows.add(w));
    ws.windowRemoved.connect(w => windows.delete(w));
    const actions = {};
    let request, result;
    vm.runInNewContext(fs.readFileSync(require.resolve("../contents/code/main.js"), "utf8"), {
        workspace: ws,
        registerShortcut(id, title, key, callback) {
            assert.equal(key, "");
            actions[id] = callback;
        },
        callDBus(service, path, iface, method, ...args) {
            assert.equal(path, "/ResizeUndo");
            if (method === "GetResizeUndoRequest") args[0](JSON.stringify(request));
            else result = JSON.parse(args[1]).ok;
        }
    });
    return {ws, first, undo: actions.UndoLastWindowResize, redo: actions.RedoLastWindowResize, handoff(value) {
        request = value;
        actions.ApplicationLauncherResizeHistory();
        return result;
    }};
}

function drag(w, geometry, cancel = false) {
    const before = w.frameGeometry;
    const kind = geometry.width === before.width && geometry.height === before.height ? "move" : "resize";
    w[kind] = true;
    w.interactiveMoveResizeStarted.emit();
    w.interactiveMoveResizeStepped.emit(geometry);
    w.frameGeometry = geometry;
    w[kind] = false;
    w.interactiveMoveResizeFinished.emit();
    if (cancel) w.frameGeometry = before; // Wayland may acknowledge Escape after finish.
}

test("undo walks backwards independently for each window", () => {
    const {ws, first, undo} = fixture();
    const second = window("2");
    ws.windowAdded.emit(second);
    drag(first, larger);
    drag(second, larger);
    drag(second, {...larger, width: 430});
    ws.activeWindow = second;
    undo();
    assert.deepEqual({...second.frameGeometry}, larger);
    undo();
    assert.deepEqual({...second.frameGeometry}, original);
    undo();
    assert.deepEqual({...second.frameGeometry}, original);
    ws.activeWindow = first;
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
});

test("undo and redo share the last five moves and resizes", () => {
    const {first, undo, redo} = fixture();
    const frames = Array.from({length: 8}, (_, i) => ({
        x: original.x - i, y: original.y - i, width: original.width + Math.floor(i / 2),
        height: original.height + i
    }));
    for (const frame of frames.slice(1)) {
        drag(first, frame);
    }
    for (const frame of frames.slice(2, 7).reverse()) {
        undo();
        assert.deepEqual({...first.frameGeometry}, frame);
    }
    undo();
    assert.deepEqual({...first.frameGeometry}, frames[2]);
    for (const frame of frames.slice(3)) {
        redo();
        assert.deepEqual({...first.frameGeometry}, frame);
    }
    redo();
    assert.deepEqual({...first.frameGeometry}, frames[7]);
    undo();
    assert.deepEqual({...first.frameGeometry}, frames[6]);
});

test("redo is per window and only a committed resize replaces its branch", () => {
    const {ws, first, undo, redo} = fixture();
    drag(first, larger);
    undo();
    const second = window("2");
    ws.windowAdded.emit(second);
    ws.activeWindow = second;
    redo();
    assert.deepEqual(second.frameGeometry, original);
    ws.activeWindow = first;
    const alternate = {...larger, width: 600};
    drag(first, alternate, true);
    redo();
    assert.deepEqual({...first.frameGeometry}, larger);
    undo();
    drag(first, alternate);
    redo();
    assert.deepEqual({...first.frameGeometry}, alternate);
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
    redo();
    assert.deepEqual({...first.frameGeometry}, alternate);
});

test("redo skips a resize on a disconnected monitor", () => {
    const {first, undo, redo} = fixture();
    drag(first, {...larger, x: 1500});
    undo();
    redo();
    assert.deepEqual({...first.frameGeometry}, original);
});

test("undo skips rectangles on a disconnected monitor", () => {
    const {first, undo} = fixture();
    drag(first, {...larger, x: 1500});
    drag(first, {...larger, width: 340});
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
});

test("idle clicks, cancelled gestures, and noninteractive moves preserve the preceding undo", () => {
    const {first, undo} = fixture();
    drag(first, larger);
    drag(first, {...larger});
    drag(first, {...larger, height: 320}, true);
    drag(first, {...larger, x: 400}, true);
    first.frameGeometry = {...larger, x: 400};
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
});

test("a resize acknowledged after finish still counts once", () => {
    const {first, undo, redo} = fixture();
    first.resize = true;
    first.interactiveMoveResizeStarted.emit();
    first.interactiveMoveResizeStepped.emit(larger);
    first.resize = false;
    first.interactiveMoveResizeFinished.emit();
    first.frameGeometry = larger;
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
    redo();
    assert.deepEqual({...first.frameGeometry}, larger);
});

test("one move with many steps has one undo, including on a fixed-size window", () => {
    const {first, undo, redo, handoff} = fixture();
    first.resizeable = false;
    first.move = true;
    first.interactiveMoveResizeStarted.emit();
    for (const x of [200, 300, 400]) {
        first.frameGeometry = {...original, x};
        first.interactiveMoveResizeStepped.emit(first.frameGeometry);
    }
    const capture = {action: "capture", id: first.internalId, pid: first.pid};
    assert.deepEqual(handoff(capture).history, []);
    undo();
    assert.equal(first.frameGeometry.x, 400);
    first.move = false;
    first.interactiveMoveResizeFinished.emit();
    assert.deepEqual(handoff(capture).history, [original]);
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
    redo();
    assert.deepEqual({...first.frameGeometry}, {...original, x: 400});
});

test("a completed move replaces redo, but a cancelled move does not", () => {
    const {first, undo, redo, handoff} = fixture();
    drag(first, larger);
    undo();
    const capture = {action: "capture", id: first.internalId, pid: first.pid};
    drag(first, {...original, y: 200}, true);
    assert.deepEqual(handoff(capture).redo, [larger]);
    drag(first, {...original, y: 250});
    assert.deepEqual(handoff(capture), {history: [original], redo: []});
    redo();
    assert.equal(first.frameGeometry.y, 250);
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
});

test("update in place preserves mixed undo and redo, including a redo-only branch", () => {
    for (const redoOnly of [false, true]) {
        const {ws, first, undo, redo, handoff} = fixture();
        const moved = {...original, y: 300};
        drag(first, moved);
        drag(first, larger);
        undo();
        if (redoOnly) undo();
        const saved = handoff({action: "capture", id: first.internalId, pid: first.pid});
        ws.windowRemoved.emit(first);
        const next = window("2");
        next.frameGeometry = {...first.frameGeometry};
        ws.windowAdded.emit(next);
        ws.activeWindow = next;
        const apply = {action: "apply", id: next.internalId, pid: next.pid, source: first.internalId, ...saved};
        assert.equal(handoff({...apply, redo: Array(6).fill(original)}).invalid, true);
        assert.equal(handoff({...apply, redo: [{...original, width: -1}]}).invalid, true);
        assert.equal(handoff(apply).applied, true);
        if (!redoOnly) undo();
        assert.deepEqual({...next.frameGeometry}, original);
        assert.equal(handoff(apply).applied, true);
        redo();
        assert.deepEqual({...next.frameGeometry}, moved);
        redo();
        assert.deepEqual({...next.frameGeometry}, larger);
    }
});

test("moving the replacement before handoff invalidates the transferred redo", () => {
    const {first, undo, redo, handoff} = fixture();
    const moved = {...original, x: 500};
    drag(first, moved);
    const result = handoff({action: "apply", id: first.internalId, pid: first.pid,
        source: "old", history: [larger], redo: [{...original, y: 50}]});
    assert.equal(result.applied, true);
    redo();
    assert.deepEqual({...first.frameGeometry}, moved);
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
    undo();
    assert.deepEqual({...first.frameGeometry}, larger);
});

test("a pending resize survives handoff by exact ID without changing either frame", () => {
    const {ws, first, undo, handoff} = fixture();
    drag(first, larger);
    const capture = {action: "capture", id: first.internalId, pid: first.pid};
    const {history} = handoff(capture);
    assert.deepEqual(history, [original]);
    assert.deepEqual(first.frameGeometry, larger);
    const replacement = window("2");
    const unrelated = window("3");
    ws.windowAdded.emit(replacement);
    ws.windowAdded.emit(unrelated);
    replacement.frameGeometry = larger;
    const apply = {action: "apply", id: replacement.internalId, pid: replacement.pid,
        source: first.internalId, history};
    assert.equal(handoff({...apply, pid: 101}).missing, true);
    assert.equal(handoff(apply).applied, true);
    assert.equal(handoff(apply).applied, true);
    assert.deepEqual(replacement.frameGeometry, larger);
    ws.activeWindow = first;
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
    ws.windowRemoved.emit(first);
    ws.activeWindow = replacement;
    undo();
    assert.deepEqual({...replacement.frameGeometry}, original);
    assert.deepEqual(handoff({action: "capture", id: unrelated.internalId, pid: unrelated.pid}).history, []);
    assert.deepEqual(handoff({action: "capture", id: replacement.internalId, pid: replacement.pid}).history, []);
});

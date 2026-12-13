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
    return {internalId: id, pid: 100, frameGeometry: {...original}, resizeable: true, maximizeMode: 0,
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
    return {ws, first, undo: actions.UndoLastWindowResize, handoff(value) {
        request = value;
        actions.ApplicationLauncherResizeHistory();
        return result;
    }};
}

function drag(w, geometry, cancel = false) {
    const before = w.frameGeometry;
    w.resize = true;
    w.interactiveMoveResizeStarted.emit();
    w.interactiveMoveResizeStepped.emit(geometry);
    w.frameGeometry = geometry;
    w.resize = false;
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

test("only the five most recent resizes are undoable", () => {
    const {first, undo} = fixture();
    const frames = Array.from({length: 8}, (_, i) => ({
        x: original.x - i, y: original.y - i, width: original.width + i,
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
});

test("undo skips rectangles on a disconnected monitor", () => {
    const {first, undo} = fixture();
    drag(first, {...larger, x: 1500});
    drag(first, {...larger, width: 340});
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
});

test("idle clicks, cancelled resizes, and moves preserve the preceding undo", () => {
    const {first, undo} = fixture();
    drag(first, larger);
    drag(first, {...larger});
    drag(first, {...larger, height: 320}, true);
    first.interactiveMoveResizeStarted.emit();
    first.frameGeometry = {...larger, x: 400};
    first.interactiveMoveResizeFinished.emit();
    undo();
    assert.deepEqual({...first.frameGeometry}, original);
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

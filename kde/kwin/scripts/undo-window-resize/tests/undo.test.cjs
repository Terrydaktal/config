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
    return {internalId: id, frameGeometry: {...original}, resizeable: true, maximizeMode: 0,
        interactiveMoveResizeStarted: signal(), interactiveMoveResizeStepped: signal(),
        interactiveMoveResizeFinished: signal()};
}

function fixture() {
    const first = window("1");
    const ws = {windowAdded: signal(), windowRemoved: signal(), windowList: () => [first],
        activeWindow: first, screens: [{geometry: {x: 0, y: 0, width: 1000, height: 800}}]};
    let undo;
    vm.runInNewContext(fs.readFileSync(require.resolve("../contents/code/main.js"), "utf8"), {
        workspace: ws,
        registerShortcut(id, title, key, callback) {
            assert.equal(id, "UndoLastWindowResize");
            assert.equal(key, "");
            undo = callback;
        }
    });
    return {ws, first, undo};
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

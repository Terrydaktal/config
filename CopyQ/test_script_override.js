// No CopyQ server, real clipboard, or input injection is used by this test.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(process.env.COPYQ_OVERRIDE_UNDER_TEST ||
    path.join(__dirname, 'copyq_script_override.js'), 'utf8');

function check(payload, expectedMime) {
    const events = [];
    const context = {
        global: { onClipboardChanged() {} },
        str: value => String(value),
        data: mime => payload[mime] || Buffer.alloc(0),
        // Reading the current clipboard would race; use the activation payload.
        clipboard() { throw new Error('Must not query the mutable clipboard'); },
        sha256sum: bytes => crypto.createHash('sha256').update(bytes).digest('hex'),
        env: () => '',
        Dir: () => ({ homePath: () => '/test-home' }),
        hide: () => events.push('hide'),
        execute: (...args) => {
            events.push(args);
            return { exit_code: 0 };
        },
    };
    vm.runInNewContext(source, context);
    context.global.paste();
    assert.equal(events[0], 'hide');
    const args = events[1];
    assert.ok(args.includes('COPYQ_PASTE_MIME=' + expectedMime));
    const digest = expectedMime ? crypto.createHash('sha256')
        .update(payload[expectedMime]).digest('hex') : '';
    assert.ok(args.includes('COPYQ_PASTE_SHA256=' + digest));
    assert.equal(args.at(-1), '/test-home/Dev/config/CopyQ/copyq-wayland-paste.sh');
}

check({ 'image/png': Buffer.from('selected screenshot bytes') }, 'image/png');
check({ 'image/jpeg': Buffer.from('selected JPEG bytes') }, 'image/jpeg');
check({ 'text/plain': Buffer.from('text after the screenshot') }, '');
check({}, '');
console.log('PASS: paste fingerprints the activation payload, not the mutable clipboard');

for (const owned of [true, false]) {
    const copies = [];
    const context = {
        global: { onClipboardChanged() {} },
        str: value => String(value),
        isClipboard: () => true,
        data: () => Buffer.alloc(0),
        dataFormats: () => [],
        hasClipboardFormat: mime => owned && mime === 'application/x-copyq-owner',
        size: () => 1,
        getItem: () => ({ 'image/png': Buffer.from('latest stored screenshot') }),
        serverLog() {},
        copy: item => copies.push(item),
        updateClipboardData() { throw new Error('Must not install the stale empty snapshot'); },
    };
    vm.runInNewContext(source, context);
    context.global.onClipboardChanged();
    assert.equal(copies.length, owned ? 0 : 1);
}
console.log('PASS: stale empty events preserve a current CopyQ offer; real empty copies still recover');

{
    const context = {
        global: { onClipboardChanged() {} },
        str: value => String(value),
        isClipboard: () => true,
        data: mime => mime === 'application/x-assistant-dictation-transient'
            ? Buffer.from('1')
            : Buffer.from('transient dictated text'),
        dataFormats: () => ['text/plain', 'application/x-assistant-dictation-transient'],
        hasClipboardFormat: mime => mime === 'application/x-assistant-dictation-transient',
        saveData() { throw new Error('Must not record transient dictation in CopyQ history'); },
        updateClipboardData() { throw new Error('Must not update clipboard data for transient dictation'); },
        copy() { throw new Error('Must not republish transient dictation'); },
        runAutomaticCommands() { throw new Error('Must not run automatic commands for transient dictation'); },
    };
    vm.runInNewContext(source, context);
    context.global.onClipboardChanged();
}
console.log('PASS: transient dictation offers are ignored without modifying CopyQ history');

if (!process.env.COPYQ_OVERRIDE_UNDER_TEST) {
    const ini = fs.readFileSync(path.join(__dirname, 'copyq-commands.ini'), 'utf8');
    const embedded = ini.split('\n').find(line => line.startsWith('1\\Command='));
    assert.equal(JSON.parse(embedded.slice('1\\Command='.length)), source);
    console.log('PASS: installed command-list override matches its source');
}

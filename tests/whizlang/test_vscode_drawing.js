// Copyright (c) 2026 Ry
// SPDX-License-Identifier: GPL-2.0-or-later
'use strict';

const assert = require('assert');
const Module = require('module');
const vm = require('vm');
let command, receive, clipboard = '', writtenEdit;
const hostMessages = [], webMessages = [];
const source = 'tile image = [\n12......\n3.......\n' + '........\n'.repeat(6) + ']';
const document = { languageId: 'whizlang', version: 1, uri: {}, getText: () => source,
    offsetAt: () => 10, positionAt: offset => offset };
const panel = { webview: { html: '', postMessage: message => hostMessages.push(message),
    onDidReceiveMessage: handler => { receive = handler; return { dispose() {} }; } }, onDidDispose() {} };
const mock = { commands: { registerCommand: (_name, fn) => { command = fn; return { dispose() {} }; } },
    window: { activeTextEditor: { document, selection: { active: {} } }, createWebviewPanel: () => panel },
    workspace: { onDidChangeTextDocument: () => ({ dispose() {} }), applyEdit: async edit => { writtenEdit = edit; return true; } },
    env: { clipboard: { writeText: async text => { clipboard = text; }, readText: async () => clipboard } },
    ViewColumn: { Beside: 2 }, Range: class { constructor(start, end) { Object.assign(this, { start, end }); } },
    WorkspaceEdit: class { constructor() { this.edits = []; } replace(_uri, range, value) { this.edits.push({ range, value }); } } };
const load = Module._load;
Module._load = function(request, ...args) { return request === 'vscode' ? mock : load.call(this, request, ...args); };
require('../../tools/vscode-whizlang/drawing').registerDrawing({ subscriptions: [] });
command();

class Element {
    constructor() { this.children = []; this.dataset = {}; this.style = {}; this.listeners = {}; this._classes = new Set(); }
    set className(value) { this._classes = new Set(value.split(' ')); }
    get classList() { return { contains: value => this._classes.has(value), toggle: (value, enabled) => enabled ? this._classes.add(value) : this._classes.delete(value) }; }
    appendChild(child) { this.children.push(child); }
    replaceChildren() { this.children = []; }
    addEventListener(type, handler) { this.listeners[type] = handler; }
    setPointerCapture() {}
}
const elements = Object.fromEntries(['grid', 'palette', 'status', 'title', 'pencil', 'select', 'copy', 'paste'].map(id => [id, new Element()]));
let hovered;
const dom = { getElementById: id => elements[id], createElement: () => new Element(), elementFromPoint: () => hovered };
const windowListeners = {};
const window = { addEventListener: (type, handler) => { windowListeners[type] = handler; } };
const script = panel.webview.html.match(/<script nonce="[^"]+">([\s\S]*?)<\/script>/)[1];
vm.runInNewContext(script, { document: dom, window, acquireVsCodeApi: () => ({ postMessage: message => webMessages.push(message) }) });
function message(data) { windowListeners.message({ data }); }
function point(row, column, type, button = 0, ctrlKey = false) {
    hovered = elements.grid.children[row * 8 + column];
    elements.grid.listeners[type]({ type, button, ctrlKey, clientX: 0, clientY: 0, pointerId: 1, preventDefault() {} });
}
(async () => {
    assert.strictEqual(webMessages.shift().type, 'ready');
    await receive({ type: 'ready' });
    message(hostMessages.pop());
    point(0, 0, 'pointerdown', 0, true); point(1, 1, 'pointermove'); point(1, 1, 'pointerup');
    assert.strictEqual(webMessages.length, 0);
    let prevented = false;
    windowListeners.keydown({ key: 'c', ctrlKey: true, preventDefault() { prevented = true; } });
    assert(prevented);
    const copied = webMessages.pop();
    assert.strictEqual(copied.text, '12\n3.');
    await receive(copied);
    assert.strictEqual(clipboard, '12\n3.');
    prevented = false;
    windowListeners.keydown({ key: 'v', ctrlKey: true, preventDefault() { prevented = true; } });
    assert(prevented);
    await receive(webMessages.pop());
    message(hostMessages.pop());
    point(7, 7, 'pointerdown');
    const clipped = webMessages.pop();
    assert.strictEqual(clipped.type, 'stroke');
    assert.strictEqual(clipped.cells.length, 1);
    assert.strictEqual(clipped.cells[0].value, '1');
    await receive(clipped);
    assert.strictEqual(writtenEdit.edits.length, 1);
    assert.strictEqual(writtenEdit.edits[0].value, '1');
    point(3, 3, 'pointerdown'); point(3, 3, 'pointerup');
    assert.strictEqual(webMessages.pop().type, 'stroke');
    message({ type: 'graphic', name: 'glyph', glyph: true, rows: Array(8).fill('........'), version: 2 });
    message({ type: 'pasteData', text: '2#\n0.' });
    point(0, 0, 'pointerdown');
    const glyph = webMessages.pop();
    assert.deepStrictEqual(Array.from(glyph.cells, cell => cell.value), ['1', '1', '0', '.']);
    message({ type: 'pasteData', text: 'bad data' });
    assert.match(elements.status.textContent, /rectangular grid/);
    console.log('VS Code drawing selection and clipboard checks passed');
})().catch(error => { console.error(error); process.exitCode = 1; });

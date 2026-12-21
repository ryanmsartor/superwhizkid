// Copyright (c) 2026 Ry
// SPDX-License-Identifier: GPL-2.0-or-later
'use strict';

const assert = require('assert');
const Module = require('module');
const disposable = () => ({ dispose() {} });
let text = 'bitmap image = [8, 2,\n  ........\n  ....,...\n]\n';
let change, selectionChange;
const buttons = [];
const decorations = new Map();
const document = { languageId: 'whizlang', uri: { scheme: 'untitled' },
    getText: () => text, positionAt: offset => offset, offsetAt: position => position };
const editor = { document, selection: { active: 0 }, setDecorations: (style, ranges) => decorations.set(style, ranges) };
const vscode = {
    commands: { registerCommand: disposable },
    languages: { createDiagnosticCollection: () => ({ clear() {}, dispose() {} }),
        registerCompletionItemProvider: disposable, registerSignatureHelpProvider: disposable,
        registerCodeActionsProvider: disposable },
    window: { activeTextEditor: editor, visibleTextEditors: [editor],
        createTextEditorDecorationType: style => Object.assign(disposable(), style),
        createStatusBarItem: () => { const button = { ...disposable(), visible: false,
            show() { this.visible = true; }, hide() { this.visible = false; } }; buttons.push(button); return button; },
        onDidChangeTextEditorSelection(handler) { selectionChange = handler; return disposable(); },
        onDidChangeActiveTextEditor: disposable, onDidChangeVisibleTextEditors: disposable },
    workspace: { onDidOpenTextDocument: disposable, onDidCloseTextDocument: disposable,
        onDidSaveTextDocument: disposable, onDidChangeConfiguration: disposable,
        onDidChangeTextDocument(handler) { change = handler; return disposable(); } },
    StatusBarAlignment: { Right: 1 }, CodeActionKind: { QuickFix: 'quickfix' },
    Range: class { constructor(start, end) { this.start = start; this.end = end; } }
};
const load = Module._load;
Module._load = function(request, ...args) { return request === 'vscode' ? vscode : load.call(this, request, ...args); };
const extension = require('../../tools/vscode-whizlang/extension');
const context = { subscriptions: [] };
extension.activate(context);
const invalid = [...decorations.keys()].find(style => style.color === '#ff3030');
assert(invalid);
assert.deepStrictEqual(decorations.get(invalid).map(range => text.slice(range.start, range.end)), [',']);
text = text.replace('....,...', '........');
change({ document });
assert.strictEqual(decorations.get(invalid).length, 0);
text = 'bitmap image = [8, 2,\n........\n....,....\n]';
change({ document });
assert.deepStrictEqual(decorations.get(invalid).map(range => text.slice(range.start, range.end)), [',']);
text = 'glyph image = [\n%1010101\n' + '00000000\n'.repeat(7) + ']';
change({ document });
assert.strictEqual(decorations.get(invalid).length, 0);
const draw = buttons.find(button => button.command === 'whizlang.drawGraphics');
assert(draw && !draw.visible);
text = 'tile image = [\n' + '........\n'.repeat(8) + ']\nu8 other = 1\n';
editor.selection.active = text.indexOf('........');
change({ document });
assert(draw.visible);
editor.selection.active = text.indexOf('u8 other');
selectionChange({ textEditor: editor });
assert(!draw.visible);
editor.selection.active = text.indexOf('........');
selectionChange({ textEditor: editor });
assert(draw.visible);
text = 'tile image = [' + Array(16).fill('$55').join(', ') + ']';
change({ document });
assert.strictEqual(decorations.get(invalid).length, 0);
assert(!draw.visible);
for (const item of context.subscriptions) item.dispose();
console.log('VS Code invalid graphics decoration checks passed');

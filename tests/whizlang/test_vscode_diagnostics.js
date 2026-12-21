// Copyright (c) 2026 Ry
// SPDX-License-Identifier: GPL-2.0-or-later
'use strict';

const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');

const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'wl-editor-test-'));
const source = path.join(directory, 'main.wl');
fs.writeFileSync(source, 'u8 value = 1\n');
let text = 'u8 value = missing\n';
let reported = new Map();
let onChange;
let completionProvider, signatureProvider, codeActionsProvider;
let workspaceRoot = process.cwd();
const disposable = () => ({ dispose() {} });
const document = { languageId: 'whizlang', uri: { scheme: 'file', fsPath: source }, getText: () => text,
    offsetAt: position => position.offset, positionAt: offset => ({ offset }) };
const vscode = {
    commands: { registerCommand: disposable },
    StatusBarAlignment: { Right: 1 },
    languages: {
        registerCompletionItemProvider(_language, provider) { completionProvider = provider; return disposable(); },
        registerCodeActionsProvider(_language, provider) { codeActionsProvider = provider; return disposable(); },
        registerSignatureHelpProvider(_language, provider) { signatureProvider = provider; return disposable(); },
        createDiagnosticCollection: () => ({
        clear() { reported = new Map(); },
        set(uri, issues) { reported.set(uri.fsPath, issues); },
        dispose() {}
    }) },
    window: { activeTextEditor: { document, selection: { active: { offset: 0 } } }, visibleTextEditors: [],
        createTextEditorDecorationType: disposable,
        createStatusBarItem: () => ({ ...disposable(), show() {}, hide() {} }),
        onDidChangeTextEditorSelection: disposable, onDidChangeVisibleTextEditors: disposable,
        onDidChangeActiveTextEditor: disposable },
    workspace: {
        textDocuments: [document],
        getWorkspaceFolder: () => ({ uri: { fsPath: workspaceRoot } }),
        getConfiguration: () => ({ get: (_key, fallback) => fallback }),
        onDidOpenTextDocument: disposable, onDidCloseTextDocument: disposable,
        onDidSaveTextDocument: disposable, onDidChangeConfiguration: disposable,
        onDidChangeTextDocument(handler) { onChange = handler; return disposable(); }
    },
    Uri: { file: fsPath => ({ fsPath, toString: () => fsPath }) },
    Range: class { constructor(...positions) { this.positions = positions; } },
    TextEdit: { replace: (range, newText) => ({ range, newText }) },
    CodeActionKind: { QuickFix: 'quickfix' },
    CodeAction: class { constructor(title, kind) { Object.assign(this, { title, kind }); } },
    WorkspaceEdit: class { set(uri, edits) { this.uri = uri; this.edits = edits; } },
    Diagnostic: class { constructor(range, message, severity) { Object.assign(this, { range, message, severity }); } },
    DiagnosticSeverity: { Error: 0, Warning: 1 },
    CompletionItem: class { constructor(label, kind) { Object.assign(this, { label, kind }); } },
    CompletionItemKind: { Constant: 1, Variable: 2, Function: 3, TypeParameter: 4, Keyword: 5, Property: 6, Snippet: 7 },
    SignatureHelp: class {},
    SignatureInformation: class { constructor(label) { this.label = label; } },
    ParameterInformation: class { constructor(label) { this.label = label; } }
};
const originalLoad = Module._load;
Module._load = function(request, ...args) { return request === 'vscode' ? vscode : originalLoad.call(this, request, ...args); };
const extension = require('../../tools/vscode-whizlang/extension.js');
const context = { subscriptions: [], extensionPath: process.cwd() };
const pause = () => new Promise(resolve => setTimeout(resolve, 1000));
(async () => {
    try {
        extension.activate(context);
        await pause();
        assert.match(reported.get(source)[0].message, /unknown name/);
        assert.strictEqual(fs.readFileSync(source, 'utf8'), 'u8 value = 1\n');
        text = 'u8 value = 1\nu16 wide = value\n';
        onChange({ document });
        await pause();
        assert.strictEqual(reported.get(source)[0].severity, 1);
        text = 'u8 value = 1\n';
        onChange({ document });
        await pause();
        assert.strictEqual(reported.size, 0);
        const helpers = path.join(directory, 'helpers.wl');
        fs.writeFileSync(helpers, 'func void wait_n_irqs(u8 count, u8 speed):\nendfunc\nfunc void wait_n_irqs(u16 count, u8 speed):\nendfunc\n');
        text = 'import ./helpers\nfunc void play(u8 count):\n t u8 speed = 1\n wait_n_irqs(other(1, 2), ';
        const token = { isCancellationRequested: false, onCancellationRequested: disposable };
        const position = { offset: text.length };
        const items = await completionProvider.provideCompletionItems(document, position, token);
        assert(items.some(item => item.label === 'wait_n_irqs'));
        assert(items.some(item => item.label === 'speed'));
        const hints = await signatureProvider.provideSignatureHelp(document, position, token);
        assert.deepStrictEqual(hints.signatures.map(signature => signature.label), ['wait_n_irqs(u8 count, u8 speed)', 'wait_n_irqs(u16 count, u8 speed)']);
        assert.strictEqual(hints.activeParameter, 1);
        for (const prefix of ['const bmp TITLE = [ 64, 24,', 'bitmap image = [64,24,']) {
            text = prefix + ']';
            const cursor = { offset: prefix.length };
            const suggestions = await completionProvider.provideCompletionItems(document, cursor, token);
            const canvas = suggestions.find(item => item.label === 'Create 64 × 24 bitmap canvas');
            assert(canvas);
            assert.strictEqual(canvas.range.positions[0], cursor);
            const rows = canvas.insertText.trim().split('\n').map(row => row.trim());
            assert.strictEqual(rows.length, 24);
            assert(rows.every(row => row === '.'.repeat(64)));
        }
        async function resize(sourceText, cursor, width, height) {
            text = sourceText;
            const results = await completionProvider.provideCompletionItems(document, { offset: cursor }, token);
            return results.find(item => item.label.startsWith(`Resize bitmap canvas to ${width} × ${height}`));
        }
        function applyResize(sourceText, item) {
            const edit = item.additionalTextEdits[0];
            return sourceText.slice(0, edit.range.positions[0].offset) + edit.newText + sourceText.slice(edit.range.positions[1].offset);
        }
        let original = 'bitmap image = [16, 3,\n    1.......\n    .......2\n]';
        let resizeItem = await resize(original, original.indexOf('16') + 2, 16, 3);
        assert(resizeItem && !resizeItem.label.includes('removes'));
        assert(await resize(original, original.indexOf('    1.......'), 16, 3));
        assert.strictEqual(applyResize(original, resizeItem), 'bitmap image = [16, 3,\n    1...............\n    .......2........\n    ................\n]');
        for (const cursor of [original.indexOf('16'), original.indexOf('1.......'), original.indexOf(']') + 1]) {
            const actions = codeActionsProvider.provideCodeActions(document, { start: { offset: cursor } });
            assert.strictEqual(actions.length, 1);
            assert.strictEqual(actions[0].title, 'Resize bitmap canvas to 16 × 3');
            assert.deepStrictEqual(actions[0].edit.edits, resizeItem.additionalTextEdits);
        }
        text = original + '\nu8 value = 0\n';
        assert.strictEqual(codeActionsProvider.provideCodeActions(document, { start: { offset: original.length + 2 } }).length, 0);
        original = 'bitmap image = [8, 1,\n    1...............\n    ................\n]';
        resizeItem = await resize(original, original.indexOf('1,') + 1, 8, 1);
        assert(resizeItem && !resizeItem.label.includes('removes'));
        assert.strictEqual(applyResize(original, resizeItem), 'bitmap image = [8, 1,\n    1.......\n]');
        original = original.replace('1...............', '1..............3');
        resizeItem = await resize(original, original.indexOf('1,') + 1, 8, 1);
        assert(resizeItem.label.includes('removes 1 drawn pixel'));
        original = 'bitmap image = [84, 1,\n' + '.'.repeat(84) + '1' + '.'.repeat(11) + '\n]';
        text = original;
        const alternatives = codeActionsProvider.provideCodeActions(document, { start: { offset: original.indexOf('84') } });
        assert.strictEqual(alternatives.length, 2);
        assert.match(alternatives[0].title, /88 × 1.*change width from 84/);
        assert(!alternatives[0].title.includes('removes'));
        assert.match(alternatives[1].title, /80 × 1.*removes 1 drawn pixel/);
        let fixed = original;
        for (const edit of [...alternatives[0].edit.edits].sort((a, b) => b.range.positions[0].offset - a.range.positions[0].offset)) {
            fixed = fixed.slice(0, edit.range.positions[0].offset) + edit.newText + fixed.slice(edit.range.positions[1].offset);
        }
        assert.strictEqual(fixed, 'bitmap image = [88, 1,\n' + '.'.repeat(84) + '1' + '.'.repeat(3) + '\n]');
        original = 'bitmap image = [16, 2,\n    ........ ; keep this comment\n]';
        assert.strictEqual(await resize(original, original.indexOf('16') + 2, 16, 2), undefined);
        original = 'bitmap image = [16, 2, $55, $AA]';
        assert.strictEqual(await resize(original, original.indexOf('16') + 2, 16, 2), undefined);
        original = 'bitmap image = [8, 1,\n    ........\n]';
        assert.strictEqual(await resize(original, original.indexOf('8') + 1, 8, 1), undefined);
        text = 'bitmap image = [8, 1,\n........\n]';
        let suggestions = await completionProvider.provideCompletionItems(document, { offset: text.indexOf('\n') }, token);
        assert(!suggestions.some(item => item.label.includes('bitmap canvas')));
        text = 'bitmap image = [7, 2,]';
        suggestions = await completionProvider.provideCompletionItems(document, { offset: text.indexOf(']') }, token);
        assert(!suggestions.some(item => item.label.includes('bitmap canvas')));
        text = '; bitmap image = [8, 2,';
        suggestions = await completionProvider.provideCompletionItems(document, { offset: text.length }, token);
        assert(!suggestions.some(item => item.label.includes('bitmap canvas')));
        text = 'import ./helpers\nfunc void play(u8 count):\n t u8 speed = 1\n wait_n_irqs(other(1, 2), ';
        text += '; ignored(,\n';
        assert.strictEqual(await signatureProvider.provideSignatureHelp(document, { offset: text.length - 1 }, token), null);
        workspaceRoot = directory;
        text = 'u8 value = missing\n';
        onChange({ document });
        await pause();
        assert.match(reported.get(source)[0].message, /unknown name/);
        const bundledItems = await completionProvider.provideCompletionItems(document, { offset: text.length }, token);
        assert(bundledItems.some(item => item.label === 'u8'));
        console.log('VS Code diagnostics lifecycle passed');
    } finally {
        for (const item of context.subscriptions) item.dispose();
        fs.rmSync(directory, { recursive: true, force: true });
    }
})().catch(error => { console.error(error); process.exitCode = 1; });

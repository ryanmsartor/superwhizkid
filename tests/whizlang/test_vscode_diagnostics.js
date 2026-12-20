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
let completionProvider, signatureProvider;
let workspaceRoot = process.cwd();
const disposable = () => ({ dispose() {} });
const document = { languageId: 'whizlang', uri: { scheme: 'file', fsPath: source }, getText: () => text,
    offsetAt: position => position.offset };
const vscode = {
    languages: {
        registerCompletionItemProvider(_language, provider) { completionProvider = provider; return disposable(); },
        registerSignatureHelpProvider(_language, provider) { signatureProvider = provider; return disposable(); },
        createDiagnosticCollection: () => ({
        clear() { reported = new Map(); },
        set(uri, issues) { reported.set(uri.fsPath, issues); },
        dispose() {}
    }) },
    window: { activeTextEditor: { document }, onDidChangeActiveTextEditor: disposable },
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
    Diagnostic: class { constructor(range, message, severity) { Object.assign(this, { range, message, severity }); } },
    DiagnosticSeverity: { Error: 0, Warning: 1 },
    CompletionItem: class { constructor(label, kind) { Object.assign(this, { label, kind }); } },
    CompletionItemKind: { Constant: 1, Variable: 2, Function: 3, TypeParameter: 4, Keyword: 5, Property: 6 },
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

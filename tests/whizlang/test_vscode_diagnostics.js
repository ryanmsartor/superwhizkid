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
const disposable = () => ({ dispose() {} });
const document = { languageId: 'whizlang', uri: { scheme: 'file', fsPath: source }, getText: () => text };
const vscode = {
    languages: { createDiagnosticCollection: () => ({
        clear() { reported = new Map(); },
        set(uri, issues) { reported.set(uri.fsPath, issues); },
        dispose() {}
    }) },
    window: { activeTextEditor: { document }, onDidChangeActiveTextEditor: disposable },
    workspace: {
        textDocuments: [document],
        getWorkspaceFolder: () => ({ uri: { fsPath: process.cwd() } }),
        getConfiguration: () => ({ get: (_key, fallback) => fallback }),
        onDidOpenTextDocument: disposable, onDidCloseTextDocument: disposable,
        onDidSaveTextDocument: disposable, onDidChangeConfiguration: disposable,
        onDidChangeTextDocument(handler) { onChange = handler; return disposable(); }
    },
    Uri: { file: fsPath => ({ fsPath, toString: () => fsPath }) },
    Range: class { constructor(...positions) { this.positions = positions; } },
    Diagnostic: class { constructor(range, message, severity) { Object.assign(this, { range, message, severity }); } },
    DiagnosticSeverity: { Error: 0, Warning: 1 }
};
const originalLoad = Module._load;
Module._load = function(request, ...args) { return request === 'vscode' ? vscode : originalLoad.call(this, request, ...args); };
const extension = require('../../tools/vscode-whizlang/extension.js');
const context = { subscriptions: [] };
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
        console.log('VS Code diagnostics lifecycle passed');
    } finally {
        for (const item of context.subscriptions) item.dispose();
        fs.rmSync(directory, { recursive: true, force: true });
    }
})().catch(error => { console.error(error); process.exitCode = 1; });

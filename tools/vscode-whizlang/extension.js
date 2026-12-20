// Copyright (c) 2026 Ry
// SPDX-License-Identifier: GPL-2.0-or-later
'use strict';

const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

function activate(context) {
    const diagnostics = vscode.languages.createDiagnosticCollection('whizlang');
    context.subscriptions.push(diagnostics);
    let timer;
    let child;
    let generation = 0;

    function schedule() {
        generation++;
        clearTimeout(timer);
        if (child) { child.kill(); child = undefined; }
        const editor = vscode.window.activeTextEditor;
        if (!editor || editor.document.languageId !== 'whizlang' || editor.document.uri.scheme !== 'file') {
            diagnostics.clear();
            return;
        }
        const document = editor.document;
        const current = generation;
        timer = setTimeout(() => validate(document, current), 400);
    }

    function validate(document, current) {
        const config = vscode.workspace.getConfiguration('whizlang', document.uri);
        const folder = vscode.workspace.getWorkspaceFolder(document.uri);
        const configured = config.get('compilerRoot', '');
        const root = configured ? path.resolve(folder ? folder.uri.fsPath : process.cwd(), configured)
            : folder && folder.uri.fsPath;
        const script = root && path.join(root, 'src', 'whizlang', 'diagnostics.py');
        function failure(message) {
            if (current !== generation) return;
            const issue = new vscode.Diagnostic(new vscode.Range(0, 0, 0, 1), message, vscode.DiagnosticSeverity.Error);
            issue.source = 'WhizLang';
            diagnostics.clear();
            diagnostics.set(document.uri, [issue]);
        }
        if (!script || !fs.existsSync(script)) {
            failure('WhizLang compiler not found. Open the project folder or set whizlang.compilerRoot.');
            return;
        }
        const sources = {};
        for (const open of vscode.workspace.textDocuments) {
            if (open.uri.scheme === 'file' && open.languageId === 'whizlang') sources[open.uri.fsPath] = open.getText();
        }
        const request = JSON.stringify({ path: document.uri.fsPath, sources });
        let output = '';
        let errors = '';
        const processHandle = spawn(config.get('pythonPath', 'python3'), [script], { cwd: root, stdio: ['pipe', 'pipe', 'pipe'] });
        child = processHandle;
        processHandle.stdout.setEncoding('utf8');
        processHandle.stderr.setEncoding('utf8');
        processHandle.stdout.on('data', data => { output += data; });
        processHandle.stderr.on('data', data => { errors += data; });
        processHandle.on('error', error => failure(`Unable to run WhizLang diagnostics: ${error.message}`));
        processHandle.stdin.on('error', () => {});
        processHandle.on('close', code => {
            if (child === processHandle) child = undefined;
            if (current !== generation) return;
            let response;
            try { response = JSON.parse(output); }
            catch (_) { failure(`WhizLang diagnostics failed: ${errors.trim() || `exit code ${code}`}`); return; }
            if (response.error) { failure(`WhizLang diagnostics failed: ${response.error}`); return; }
            const byFile = new Map();
            for (const entry of response.diagnostics) {
                const uri = vscode.Uri.file(entry.path);
                const line = Math.max(0, entry.line - 1);
                const column = Math.max(0, entry.column - 1);
                const issue = new vscode.Diagnostic(new vscode.Range(line, column, line, column + 1), entry.message,
                    entry.severity === 'warning' ? vscode.DiagnosticSeverity.Warning : vscode.DiagnosticSeverity.Error);
                issue.source = 'WhizLang';
                const key = uri.toString();
                if (!byFile.has(key)) byFile.set(key, { uri, issues: [] });
                byFile.get(key).issues.push(issue);
            }
            diagnostics.clear();
            for (const { uri, issues } of byFile.values()) diagnostics.set(uri, issues);
        });
        processHandle.stdin.end(request);
    }

    context.subscriptions.push(
        vscode.window.onDidChangeActiveTextEditor(schedule),
        vscode.workspace.onDidOpenTextDocument(schedule),
        vscode.workspace.onDidCloseTextDocument(schedule),
        vscode.workspace.onDidSaveTextDocument(schedule),
        vscode.workspace.onDidChangeTextDocument(event => { if (event.document.languageId === 'whizlang') schedule(); }),
        vscode.workspace.onDidChangeConfiguration(event => { if (event.affectsConfiguration('whizlang')) schedule(); }),
        { dispose() { clearTimeout(timer); if (child) child.kill(); } }
    );
    schedule();
}

function deactivate() {}
module.exports = { activate, deactivate };

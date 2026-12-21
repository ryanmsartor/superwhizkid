// Copyright (c) 2026 Ry
// SPDX-License-Identifier: GPL-2.0-or-later
'use strict';

const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { registerDrawing, graphics } = require('./drawing');

// Track nesting and quoted/comment text while the user is partway through a call.
function callContext(text) {
    const stack = [];
    let quote = '', comment = '', escaped = false;
    for (let i = 0; i < text.length; i++) {
        const c = text[i], next = text[i + 1];
        if (comment === 'line') { if (c === '\n') comment = ''; continue; }
        if (comment === 'block') { if (c === ')') comment = ''; continue; }
        if (quote) {
            if (escaped) escaped = false;
            else if (c === '\\') escaped = true;
            else if (c === quote) quote = '';
            continue;
        }
        if (c === ';') { comment = next === '(' ? 'block' : 'line'; if (next === '(') i++; continue; }
        if (c === '"' || c === "'") { quote = c; continue; }
        if (c === '(' || c === '[') {
            const match = c === '(' && /([a-zA-Z_][a-zA-Z_0-9]*)\s*$/.exec(text.slice(0, i));
            stack.push({ close: c === '(' ? ')' : ']', name: match && match[1], argument: 0 });
        } else if (stack.length && c === stack[stack.length - 1].close) stack.pop();
        else if (c === ',' && stack.length) stack[stack.length - 1].argument++;
    }
    if (quote || comment) return null;
    for (let i = stack.length - 1; i >= 0; i--) {
        if (stack[i].name) return stack[i];
    }
    return null;
}

// Offer a canvas only for an empty bitmap literal, never over existing data.
function bitmapCanvas(document, position) {
    const text = document.getText(), offset = document.offsetAt(position);
    const masked = text.replace(/;\([\s\S]*?\)|;[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g,
        match => match.replace(/[^\n]/g, ' '));
    const before = masked.slice(0, offset);
    const match = /\b(?:bitmap|bmp)\s+[a-z_][a-z_0-9]*(?:\s*@\s*[^=\n]+)?\s*=\s*\[\s*(\d+)(?:\s*,\s*|\s+)(\d+)(?:\s*,\s*|\s+)$/i.exec(before);
    if (!match || text.slice(match.index, offset) !== match[0] || !/^[\s]*(?:\]|$)/.test(text.slice(offset))) return null;
    const width = Number(match[1]), height = Number(match[2]);
    if (width < 8 || width > 248 || width % 8 || height < 1 || height > 255) return null;
    const newline = text.includes('\r\n') ? '\r\n' : '\n';
    const declarationLine = before.slice(before.lastIndexOf('\n', match.index - 1) + 1, match.index);
    const baseIndent = /^\s*/.exec(declarationLine)[0];
    const currentLine = before.slice(before.lastIndexOf('\n') + 1);
    const atIndent = /^[ \t]*$/.test(currentLine);
    const indent = atIndent && currentLine.length ? currentLine : baseIndent + '    ';
    const first = atIndent ? (currentLine.length ? '' : indent) : newline + indent;
    const rows = Array(height).fill('.'.repeat(width)).join(newline + indent);
    const after = text.slice(offset);
    const end = /^[ \t]*\r?\n/.test(after) ? '' : newline + baseIndent;
    const item = new vscode.CompletionItem(`Create ${width} × ${height} bitmap canvas`, vscode.CompletionItemKind.Snippet);
    item.detail = 'Fill the empty bitmap with dots';
    item.insertText = first + rows + end;
    item.range = new vscode.Range(position, position);
    item.sortText = '0000';
    return item;
}

// Resize only recognizable visual rows; retain their existing separators.
function bitmapResize(document, position, insideGraphic = false, alternative = null) {
    const text = document.getText(), offset = document.offsetAt(position);
    const masked = text.replace(/;\([\s\S]*?\)|;[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g,
        match => match.replace(/[^\n]/g, ' '));
    const header = /\b(?:bitmap|bmp)\s+[a-z_][a-z_0-9]*(?:\s*@\s*[^=\n]+)?\s*=\s*\[\s*(\d+)(?:\s*,\s*|\s+)(\d+)[ \t]*,?/gi;
    let match;
    while ((match = header.exec(masked))) {
        const dimensionStart = match.index + match[0].indexOf('[') + 1;
        if (text.slice(match.index, header.lastIndex) !== match[0]) continue;
        if (!insideGraphic && (offset < dimensionStart ||
            (offset > header.lastIndex && !/^\s*$/.test(text.slice(header.lastIndex, offset))))) continue;
        if (insideGraphic && offset < match.index) continue;
        const declaredWidth = Number(match[1]), height = Number(match[2]);
        if (alternative && declaredWidth >= 8 && declaredWidth <= 248 && declaredWidth % 8 === 0) return null;
        const width = alternative === 'lower' ? Math.min(248, Math.floor(declaredWidth / 8) * 8) :
            alternative === 'upper' ? Math.max(8, Math.ceil(declaredWidth / 8) * 8) : declaredWidth;
        const end = masked.indexOf(']', header.lastIndex);
        if (end < 0) return null;
        if (insideGraphic && offset > end + 1) continue;
        if (width < 8 || width > 248 || width % 8 || height < 1 || height > 255) return null;
        const body = text.slice(header.lastIndex, end);
        if (body !== masked.slice(header.lastIndex, end) || /[^.0123,\s]/.test(body)) return null;
        const rows = [...body.matchAll(/[.0123]+/g)];
        if (!rows.length || rows.some(row => row[0].length !== rows[0][0].length) ||
            rows[0][0].length < 8 || rows[0][0].length > 248 || rows[0][0].length % 8) return null;
        const oldWidth = rows[0][0].length, oldHeight = rows.length;
        if (oldWidth === width && oldHeight === height && width === declaredWidth) return null;
        const removed = rows.reduce((count, row, index) => count +
            [...(index >= height ? row[0] : row[0].slice(width))].filter(pixel => pixel !== '.' && pixel !== '0').length, 0);
        const separator = rows.length > 1 ? body.slice(rows[0].index + oldWidth, rows[1].index) : (() => {
            const lineStart = body.lastIndexOf('\n', rows[0].index - 1) + 1;
            const indent = body.slice(lineStart, rows[0].index);
            return (text.includes('\r\n') ? '\r\n' : '\n') + (/^[ \t]*$/.test(indent) ? indent : '    ');
        })();
        const output = [];
        for (let i = 0; i < height; i++) {
            const old = i < oldHeight ? rows[i][0] : '';
            output.push(old.slice(0, width).padEnd(width, '.'));
        }
        let replacement = output[0];
        for (let i = 1; i < output.length; i++) {
            const between = i < oldHeight ? body.slice(rows[i - 1].index + oldWidth, rows[i].index) : separator;
            replacement += between + output[i];
        }
        const first = header.lastIndex + rows[0].index;
        const last = header.lastIndex + rows[oldHeight - 1].index + oldWidth;
        if (!insideGraphic && offset >= first) return null;
        const label = `Resize bitmap canvas to ${width} × ${height}` +
            (width !== declaredWidth ? ` (change width from ${declaredWidth})` : '') + (removed ? ` (removes ${removed} drawn pixel${removed === 1 ? '' : 's'})` : '');
        const item = new vscode.CompletionItem(label, vscode.CompletionItemKind.Snippet);
        item.detail = removed ? 'Crops drawn pixels outside the new dimensions' : 'Keep existing pixels and fill new space with dots';
        item.insertText = '';
        item.range = new vscode.Range(position, position);
        item.additionalTextEdits = [vscode.TextEdit.replace(new vscode.Range(document.positionAt(first), document.positionAt(last)), replacement)];
        if (width !== declaredWidth) {
            const widthMatch = /\[\s*(\d+)/.exec(match[0]);
            const widthEnd = match.index + widthMatch.index + widthMatch[0].length;
            item.additionalTextEdits.push(vscode.TextEdit.replace(
                new vscode.Range(document.positionAt(widthEnd - match[1].length), document.positionAt(widthEnd)), String(width)));
        }
        item.sortText = '0000';
        return item;
    }
    return null;
}

function activate(context) {
    registerDrawing(context);
    const diagnostics = vscode.languages.createDiagnosticCollection('whizlang');
    context.subscriptions.push(diagnostics);
    const pixelStyles = [
        null,
        { backgroundColor: '#a8c9a0', color: '#172b19' },
        { backgroundColor: '#507e59', color: '#ffffff' },
        { backgroundColor: '#1c304b', color: '#ffffff' }
    ].map(style => style && vscode.window.createTextEditorDecorationType(style));
    const invalidPixelStyle = vscode.window.createTextEditorDecorationType({ color: '#ff3030', fontWeight: 'bold' });
    context.subscriptions.push(...pixelStyles.filter(Boolean), invalidPixelStyle);

    function decorateGraphics(editor) {
        if (!editor || editor.document.languageId !== 'whizlang') return;
        const text = editor.document.getText();
        // Hide comments and strings without changing offsets or line breaks.
        const masked = text.replace(/;\([\s\S]*?\)|;[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g,
            match => match.replace(/[^\n]/g, ' '));
        const ranges = pixelStyles.map(() => []);
        const invalidRanges = [];
        const declaration = /\b(glyph|g64|tile|t128|sprite|bitmap|bmp)\s+[a-z_][a-z_0-9]*(?:\s*@\s*[^=\n]+)?\s*=\s*\[/gi;
        let match;
        while ((match = declaration.exec(masked))) {
            const start = declaration.lastIndex;
            let depth = 1, end = start;
            while (end < masked.length && depth) {
                if (masked[end] === '[') depth++;
                else if (masked[end] === ']') depth--;
                end++;
            }
            const content = masked.slice(start, depth ? masked.length : end - 1);
            // Visual rows are runs of at least eight pixels. This leaves packed
            // numeric bytes, selectors and bitmap dimensions as normal text.
            const rows = /(?<![\w.$%#])[.0123#]{8,}(?![\w.#])/g;
            let row;
            const glyph = /^(glyph|g64)$/i.test(match[1]);
            const bitmap = /^(bitmap|bmp)$/i.test(match[1]);
            const dimensions = bitmap && /^\s*(\d+)\s*,?\s+(\d+)\s*,?/.exec(content);
            const width = bitmap ? dimensions && Number(dimensions[1]) : /^sprite$/i.test(match[1]) ? 16 : 8;
            const height = bitmap ? dimensions && Number(dimensions[2]) : /^sprite$/i.test(match[1]) ? 16 : 8;
            const prefix = dimensions ? dimensions[0].length : 0;
            const allowed = glyph ? /^[01.#]+$/ : /^[0123.]+$/;
            const candidates = [];
            for (const line of content.slice(prefix).matchAll(/[^\r\n]+/g)) {
                const trimmed = line[0].trim();
                const value = trimmed.length === width + 1 && trimmed.endsWith(',') ? trimmed.slice(0, -1) : trimmed;
                if (value.length >= width - 1 && value.length <= width + 1 && !/\s/.test(value))
                    candidates.push({ value, offset: start + prefix + line.index + line[0].indexOf(trimmed) });
            }
            const valid = candidates.filter(candidate => candidate.value.length === width && allowed.test(candidate.value)).length;
            const packedGlyph = glyph && candidates.length === 8 && candidates.every(candidate => {
                const value = candidate.value;
                return (/^\d+$/.test(value) && Number(value) <= 255) ||
                    (/^%[01]+$/.test(value) && parseInt(value.slice(1), 2) <= 255) ||
                    (/^\$[0-9a-f]+$/i.test(value) && parseInt(value.slice(1), 16) <= 255);
            });
            if (width >= 8 && width <= 248 && width % 8 === 0 && height >= 1 && height <= 255 &&
                candidates.length === height && !packedGlyph && (valid || (height === 1 && [...candidates[0].value].filter(char => allowed.test(char)).length >= width - 1))) {
                for (const candidate of candidates) for (let i = 0; i < candidate.value.length; i++) {
                    if (!allowed.test(candidate.value[i])) invalidRanges.push(new vscode.Range(
                        editor.document.positionAt(candidate.offset + i), editor.document.positionAt(candidate.offset + i + 1)));
                }
            }
            while ((row = rows.exec(content))) {
                for (let i = 0; i < row[0].length; i++) {
                    const char = row[0][i];
                    const shade = char === '.' || char === '0' ? 0 : char === '#' ? 3 : glyph && char === '1' ? 3 : Number(char);
                    const offset = start + row.index + i;
                    if (shade) ranges[shade].push(new vscode.Range(editor.document.positionAt(offset), editor.document.positionAt(offset + 1)));
                }
            }
            declaration.lastIndex = end;
        }
        pixelStyles.forEach((style, i) => { if (style) editor.setDecorations(style, ranges[i]); });
        editor.setDecorations(invalidPixelStyle, invalidRanges);
    }
    const graphicsButton = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 90);
    graphicsButton.command = 'whizlang.toggleGraphicsFont';
    graphicsButton.text = '$(symbol-color) WL Grid';
    graphicsButton.tooltip = 'Toggle square character spacing for WhizLang graphics';
    const drawButton = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 89);
    drawButton.command = 'whizlang.drawGraphics';
    drawButton.text = '$(edit) WL Draw';
    drawButton.tooltip = 'Draw the graphics declaration at the cursor';
    context.subscriptions.push(graphicsButton, drawButton);

    function updateDrawButton() {
        const editor = vscode.window.activeTextEditor;
        if (editor && editor.document.languageId === 'whizlang') {
            const offset = editor.document.offsetAt(editor.selection.active);
            if (graphics(editor.document.getText()).some(item => offset >= item.start && offset < item.end)) {
                drawButton.show();
                return;
            }
        }
        drawButton.hide();
    }
    const graphicsKey = 'whizlang.graphicsFont.previous';
    const graphicsSettings = { fontFamily: "'DejaVu Sans Mono', 'Liberation Mono', monospace", fontSize: 14, lineHeight: 14, letterSpacing: 6, fontLigatures: false };
    async function toggleGraphicsFont() {
        const editor = vscode.window.activeTextEditor;
        const scope = { languageId: 'whizlang', uri: editor && editor.document.uri };
        const config = vscode.workspace.getConfiguration('editor', scope);
        const workspace = !!(editor && vscode.workspace.getWorkspaceFolder(editor.document.uri));
        const state = workspace ? context.workspaceState : context.globalState;
        const target = workspace ? vscode.ConfigurationTarget.Workspace : vscode.ConfigurationTarget.Global;
        const saved = state.get(graphicsKey);
        if (!saved) {
            const original = {};
            for (const key of Object.keys(graphicsSettings)) {
                const details = config.inspect(key);
                const value = workspace ? details.workspaceLanguageValue : details.globalLanguageValue;
                original[key] = value === undefined ? null : value;
            }
            await state.update(graphicsKey, original);
            for (const [key, value] of Object.entries(graphicsSettings)) await config.update(key, value, target, true);
        } else {
            for (const [key, value] of Object.entries(saved)) {
                const details = config.inspect(key);
                const current = workspace ? details.workspaceLanguageValue : details.globalLanguageValue;
                if (current === graphicsSettings[key]) await config.update(key, value === null ? undefined : value, target, true);
            }
            await state.update(graphicsKey, undefined);
        }
    }
    context.subscriptions.push(vscode.commands.registerCommand('whizlang.toggleGraphicsFont', toggleGraphicsFont));
    let timer;
    let child;
    let generation = 0;

    function compilerRoot(document, config) {
        const folder = vscode.workspace.getWorkspaceFolder(document.uri);
        const workspace = folder && folder.uri.fsPath;
        const configured = config.get('compilerRoot', '');
        if (configured) return path.resolve(workspace || process.cwd(), configured);
        if (workspace && fs.existsSync(path.join(workspace, 'src', 'whizlang', 'diagnostics.py'))) return workspace;
        if (context.extensionPath && fs.existsSync(path.join(context.extensionPath, 'src', 'whizlang', 'diagnostics.py'))) return context.extensionPath;
        return workspace;
    }

    function requestIndex(document, position, token) {
        if (document.uri.scheme !== 'file') return Promise.resolve(null);
        const config = vscode.workspace.getConfiguration('whizlang', document.uri);
        const root = compilerRoot(document, config);
        const script = root && path.join(root, 'src', 'whizlang', 'diagnostics.py');
        if (!script || !fs.existsSync(script) || token.isCancellationRequested) return Promise.resolve(null);
        const sources = {};
        for (const open of vscode.workspace.textDocuments) {
            if (open.uri.scheme === 'file' && open.languageId === 'whizlang') sources[open.uri.fsPath] = open.getText();
        }
        const version = document.version;
        return new Promise(resolve => {
            const processHandle = spawn(config.get('pythonPath', 'python3'), [script], { cwd: root, stdio: ['pipe', 'pipe', 'pipe'] });
            let output = '', finished = false;
            let cancellation = { dispose() {} };
            cancellation = token.onCancellationRequested(() => { processHandle.kill(); finish(null); });
            function finish(value) { if (!finished) { finished = true; cancellation.dispose(); resolve(value); } }
            processHandle.stdout.setEncoding('utf8');
            processHandle.stdout.on('data', chunk => { output += chunk; });
            processHandle.stderr.resume();
            processHandle.on('error', () => finish(null));
            processHandle.stdin.on('error', () => {});
            processHandle.on('close', code => {
                if (code !== 0 || token.isCancellationRequested || document.version !== version) { finish(null); return; }
                try { finish(JSON.parse(output)); } catch (_) { finish(null); }
            });
            processHandle.stdin.end(JSON.stringify({ action: 'index', path: document.uri.fsPath, sources,
                offset: document.offsetAt(position) }));
        });
    }

    const completionProvider = {
        async provideCompletionItems(document, position, token, completionContext) {
            const resize = bitmapResize(document, position);
            if (resize) return [resize];
            const canvas = bitmapCanvas(document, position);
            if (canvas) return [canvas];
            if (completionContext && /^[0-9]$/.test(completionContext.triggerCharacter || '')) return [];
            const data = await requestIndex(document, position, token);
            if (!data || !data.symbols) return [];
            const items = [], seen = new Set();
            function add(name, kind, detail) {
                const key = name.toLowerCase();
                if (seen.has(key)) return;
                seen.add(key);
                const item = new vscode.CompletionItem(name, kind);
                item.detail = detail;
                items.push(item);
            }
            for (const symbol of [...data.symbols].reverse()) {
                add(symbol.name, symbol.kind === 'constant' ? vscode.CompletionItemKind.Constant : vscode.CompletionItemKind.Variable, symbol.detail);
            }
            for (const func of data.functions) add(func.name, vscode.CompletionItemKind.Function, `${func.name}(${func.parameters.join(', ')})`);
            for (const type of data.types) add(type, vscode.CompletionItemKind.TypeParameter, 'WhizLang type');
            for (const keyword of data.keywords) add(keyword, vscode.CompletionItemKind.Keyword, 'WhizLang keyword');
            for (const accessor of data.accessors) add(accessor, vscode.CompletionItemKind.Property, 'WhizLang accessor');
            return items;
        }
    };

    const bitmapActions = {
        provideCodeActions(document, range) {
            const resize = bitmapResize(document, range.start, true);
            const choices = resize ? [resize] : ['lower', 'upper'].map(choice => bitmapResize(document, range.start, true, choice)).filter(Boolean);
            choices.sort((a, b) => Number(a.label.includes(' (removes ')) - Number(b.label.includes(' (removes ')));
            return choices.map(choice => {
                const action = new vscode.CodeAction(choice.label, vscode.CodeActionKind.QuickFix);
                action.edit = new vscode.WorkspaceEdit();
                action.edit.set(document.uri, choice.additionalTextEdits);
                return action;
            });
        }
    };

    const signatureProvider = {
        async provideSignatureHelp(document, position, token) {
            const contextAtCursor = callContext(document.getText().slice(0, document.offsetAt(position)));
            if (!contextAtCursor) return null;
            const data = await requestIndex(document, position, token);
            if (!data || !data.functions) return null;
            const matches = data.functions.filter(func => func.name.toLowerCase() === contextAtCursor.name.toLowerCase());
            if (!matches.length) return null;
            const help = new vscode.SignatureHelp();
            help.signatures = matches.map(func => {
                const signature = new vscode.SignatureInformation(`${func.name}(${func.parameters.join(', ')})`);
                signature.parameters = func.parameters.map(param => new vscode.ParameterInformation(param));
                return signature;
            });
            const suitable = matches.findIndex(func => func.parameters.length > contextAtCursor.argument);
            help.activeSignature = Math.max(0, suitable);
            help.activeParameter = Math.min(contextAtCursor.argument, Math.max(0, matches[help.activeSignature].parameters.length - 1));
            return help;
        }
    };

    function schedule() {
        generation++;
        clearTimeout(timer);
        if (child) { child.kill(); child = undefined; }
        const editor = vscode.window.activeTextEditor;
        for (const visible of vscode.window.visibleTextEditors) decorateGraphics(visible);
        if (editor && editor.document.languageId === 'whizlang') graphicsButton.show();
        else graphicsButton.hide();
        updateDrawButton();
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
        const root = compilerRoot(document, config);
        const script = root && path.join(root, 'src', 'whizlang', 'diagnostics.py');
        function failure(message) {
            if (current !== generation) return;
            const issue = new vscode.Diagnostic(new vscode.Range(0, 0, 0, 1), message, vscode.DiagnosticSeverity.Error);
            issue.source = 'WhizLang';
            diagnostics.clear();
            diagnostics.set(document.uri, [issue]);
        }
        if (!script || !fs.existsSync(script)) {
            failure('WhizLang compiler not found. Install the bundled extension or set whizlang.compilerRoot.');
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
        vscode.languages.registerCompletionItemProvider('whizlang', completionProvider, '[', ',', ...'0123456789'),
        vscode.languages.registerCodeActionsProvider('whizlang', bitmapActions, { providedCodeActionKinds: [vscode.CodeActionKind.QuickFix] }),
        vscode.languages.registerSignatureHelpProvider('whizlang', signatureProvider, '(', ','),
        vscode.window.onDidChangeActiveTextEditor(schedule),
        vscode.window.onDidChangeTextEditorSelection(event => {
            if (event.textEditor === vscode.window.activeTextEditor) updateDrawButton();
        }),
        vscode.workspace.onDidOpenTextDocument(schedule),
        vscode.workspace.onDidCloseTextDocument(schedule),
        vscode.workspace.onDidSaveTextDocument(schedule),
        vscode.workspace.onDidChangeTextDocument(event => { if (event.document.languageId === 'whizlang') schedule(); }),
        vscode.window.onDidChangeVisibleTextEditors(editors => { for (const editor of editors) decorateGraphics(editor); }),
        vscode.workspace.onDidChangeConfiguration(event => { if (event.affectsConfiguration('whizlang')) schedule(); }),
        { dispose() { clearTimeout(timer); if (child) child.kill(); } }
    );
    schedule();
}

function deactivate() {}
module.exports = { activate, deactivate };

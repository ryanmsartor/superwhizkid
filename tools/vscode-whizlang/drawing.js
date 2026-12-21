// Copyright (c) 2026 Ry
// SPDX-License-Identifier: GPL-2.0-or-later
'use strict';

const vscode = require('vscode');
const crypto = require('crypto');

// Keep offsets intact when ignoring comments and strings.
function graphics(text) {
    const masked = text.replace(/;\([\s\S]*?\)|;[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g,
        match => match.replace(/[^\n]/g, ' '));
    const result = [];
    const declaration = /\b(glyph|g64|tile|t128|sprite|bitmap|bmp)\s+([a-z_][a-z_0-9]*)(?:\s*@\s*[^=\n]+)?\s*=\s*\[/gi;
    let match;
    while ((match = declaration.exec(masked))) {
        const start = match.index, contentStart = declaration.lastIndex;
        let depth = 1, end = contentStart;
        while (end < masked.length && depth) {
            if (masked[end] === '[') depth++;
            else if (masked[end] === ']') depth--;
            end++;
        }
        const content = masked.slice(contentStart, depth ? masked.length : end - 1);
        const glyph = /^(glyph|g64)$/i.test(match[1]);
        const bitmap = /^(bitmap|bmp)$/i.test(match[1]);
        const sprite = /^sprite$/i.test(match[1]);
        // Accept complete visual literals only, so packed bytes cannot be edited as pixels.
        let body = content, width = sprite ? 16 : 8, height = sprite ? 16 : 8, prefix = 0;
        if (bitmap) {
            const dimensions = /^\s*(\d+)\s*,?\s+(\d+)\s*,?/.exec(content);
            if (!dimensions) { declaration.lastIndex = end; continue; }
            width = Number(dimensions[1]); height = Number(dimensions[2]);
            prefix = dimensions[0].length; body = content.slice(prefix);
        }
        const tokens = [...body.matchAll(/[^\s,]+/g)];
        const allowed = glyph ? /^[.01#]+$/ : /^[.0123]+$/;
        if (!depth && width >= 8 && width <= 248 && width % 8 === 0 && height >= 1 && height <= 255 &&
            tokens.length === height && tokens.every(token => token[0].length === width && allowed.test(token[0]))) {
            result.push({ start, end, name: match[2], type: match[1], glyph,
                rows: tokens.map(token => ({ offset: contentStart + prefix + token.index, text: token[0] })) });
        }
        declaration.lastIndex = end;
    }
    return result;
}

function registerDrawing(context) {
    context.subscriptions.push(vscode.commands.registerCommand('whizlang.drawGraphics', () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor || editor.document.languageId !== 'whizlang') {
            vscode.window.showInformationMessage('Open a WhizLang file and place the cursor inside a visual graphics declaration.');
            return;
        }
        const document = editor.document, position = document.offsetAt(editor.selection.active);
        let graphic = graphics(document.getText()).find(item => position >= item.start && position < item.end);
        if (!graphic) {
            vscode.window.showInformationMessage('Place the cursor inside a complete visual tile, sprite, bitmap, or glyph declaration.');
            return;
        }
        let anchor = graphic.start;
        const panel = vscode.window.createWebviewPanel('whizlangDrawing', `Draw ${graphic.name}`,
            vscode.ViewColumn.Beside, { enableScripts: true });
        const nonce = crypto.randomBytes(16).toString('hex');
        panel.webview.html = html(nonce);
        function refresh() {
            const found = graphics(document.getText()).find(item => item.start === anchor &&
                item.name === graphic.name && item.type === graphic.type);
            if (!found) {
                panel.webview.postMessage({ type: 'unavailable' });
                return;
            }
            graphic = found;
            panel.webview.postMessage({ type: 'graphic', name: graphic.name, glyph: graphic.glyph,
                rows: graphic.rows.map(row => row.text), version: document.version });
        }
        const change = vscode.workspace.onDidChangeTextDocument(event => {
            if (event.document !== document) return;
            for (const edit of [...event.contentChanges].sort((a, b) => b.rangeOffset - a.rangeOffset)) {
                if (edit.rangeOffset + edit.rangeLength <= anchor) anchor += edit.text.length - edit.rangeLength;
                else if (edit.rangeOffset < anchor) anchor = -1;
            }
            refresh();
        });
        const receive = panel.webview.onDidReceiveMessage(async message => {
            if (message.type === 'ready') { refresh(); return; }
            if (message.type === 'copy' && typeof message.text === 'string' && message.text.length <= 64000 &&
                /^[.0123#\r\n]+$/.test(message.text)) {
                try { await vscode.env.clipboard.writeText(message.text); panel.webview.postMessage({ type: 'copied' }); }
                catch (_) { panel.webview.postMessage({ type: 'clipboardError' }); }
                return;
            }
            if (message.type === 'paste') {
                try { panel.webview.postMessage({ type: 'pasteData', text: await vscode.env.clipboard.readText() }); }
                catch (_) { panel.webview.postMessage({ type: 'clipboardError' }); }
                return;
            }
            if (message.type !== 'stroke' || message.version !== document.version || !Array.isArray(message.cells)) {
                refresh(); return;
            }
            const edit = new vscode.WorkspaceEdit(), seen = new Set();
            for (const cell of message.cells) {
                if (!Number.isInteger(cell.row) || !Number.isInteger(cell.column) ||
                    cell.row < 0 || cell.row >= graphic.rows.length || cell.column < 0 ||
                    cell.column >= graphic.rows[cell.row].text.length ||
                    !['.', '0', '1', '2', '3'].includes(cell.value) ||
                    (graphic.glyph && !['.', '0', '1'].includes(cell.value))) continue;
                const offset = graphic.rows[cell.row].offset + cell.column;
                if (seen.has(offset)) continue;
                seen.add(offset);
                edit.replace(document.uri, new vscode.Range(document.positionAt(offset), document.positionAt(offset + 1)), cell.value);
            }
            if (seen.size && !await vscode.workspace.applyEdit(edit)) refresh();
        });
        panel.onDidDispose(() => { change.dispose(); receive.dispose(); });
    }));
}

function html(nonce) {
    return `<!DOCTYPE html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-${nonce}'">
<style>
body { font-family: var(--vscode-font-family); color: var(--vscode-foreground); }
#palette { display: flex; gap: 6px; align-items: center; margin: 12px 0; }
button { color: var(--vscode-button-foreground); background: var(--vscode-button-background); border: 2px solid transparent; padding: 5px 10px; cursor: pointer; }
button.selected { border-color: var(--vscode-focusBorder); }
#grid { --pixel-size: 19px; display: inline-grid; gap: 1px; background: var(--vscode-panel-border); user-select: none; touch-action: none; }
.cell { width: var(--pixel-size); height: var(--pixel-size); display: grid; place-items: center; font: 12px monospace; background: var(--vscode-editor-background); color: var(--vscode-editor-foreground); cursor: crosshair; }
.cell.selected { outline: 2px solid var(--vscode-focusBorder); outline-offset: -2px; }
#tools { display: flex; gap: 6px; margin: 12px 0; }
.v1 { background: #a8c9a0; color: #172b19; } .v2 { background: #507e59; color: white; } .v3 { background: #1c304b; color: white; }
</style></head><body><h2 id="title">Drawing</h2><div>Scroll to select a value. Left-drag to draw; right-drag to erase; Ctrl+drag to select.</div>
<div id="palette"></div><div id="tools"><button id="pencil">Pencil</button><button id="select">Select</button><button id="copy">Copy</button><button id="paste">Paste</button></div><div id="status" aria-live="polite"></div><div id="grid"></div>
<script nonce="${nonce}">
const vscode = acquireVsCodeApi(), grid = document.getElementById('grid'), palette = document.getElementById('palette');
let selected = 1, data = null, stroke = null, tool = 'pencil', selection = null, selecting = null, pasteRows = null;
const status = document.getElementById('status');
function setTool(value) {
 tool = value; document.getElementById('pencil').classList.toggle('selected', value === 'pencil');
 document.getElementById('select').classList.toggle('selected', value === 'select');
 document.getElementById('paste').classList.toggle('selected', value === 'paste');
 status.textContent = value === 'select' ? 'Drag to select a rectangle, then copy it.' : value === 'paste' ? 'Click the destination for the copied rectangle.' : data && data.glyph ? 'Glyphs use 0 and 1.' : '';
}
function showSelection() {
 for (const cell of grid.children) {
  const row = Number(cell.dataset.row), column = Number(cell.dataset.column);
  cell.classList.toggle('selected', !!selection && row >= selection.top && row <= selection.bottom && column >= selection.left && column <= selection.right);
 }
}
function selectTo(event) {
 const cell = document.elementFromPoint(event.clientX, event.clientY); if (!selecting || !cell || !cell.classList.contains('cell')) return;
 const row = Number(cell.dataset.row), column = Number(cell.dataset.column);
 selection = { top: Math.min(selecting.row, row), bottom: Math.max(selecting.row, row), left: Math.min(selecting.column, column), right: Math.max(selecting.column, column) };
 showSelection();
}
function copySelection() {
 if (!data || !selection) { status.textContent = 'Select a rectangle to copy first.'; return; }
 const rows = data.rows.slice(selection.top, selection.bottom + 1).map(row => row.slice(selection.left, selection.right + 1));
 vscode.postMessage({ type: 'copy', text: rows.join('\\n') });
}
function requestPaste() { if (data) vscode.postMessage({ type: 'paste' }); }
document.getElementById('pencil').onclick = () => setTool('pencil');
document.getElementById('select').onclick = () => setTool('select');
document.getElementById('copy').onclick = copySelection;
document.getElementById('paste').onclick = requestPaste;
window.addEventListener('keydown', event => {
 if (!(event.ctrlKey || event.metaKey) || event.altKey) return;
 if (event.key.toLowerCase() === 'c') { event.preventDefault(); copySelection(); }
 else if (event.key.toLowerCase() === 'v') { event.preventDefault(); requestPaste(); }
});
function choose(value) { selected = value; for (const button of palette.children) button.classList.toggle('selected', Number(button.dataset.value) === value); }
function render(message) {
 data = message; stroke = null; selecting = null; document.getElementById('title').textContent = 'Drawing ' + message.name;
 if (selection && (selection.bottom >= data.rows.length || selection.right >= data.rows[0].length)) selection = null;
 setTool(tool);
 palette.replaceChildren(); for (let i = 0; i <= (message.glyph ? 1 : 3); i++) { const button = document.createElement('button'); button.textContent = i; button.dataset.value = i; button.onclick = () => choose(i); palette.appendChild(button); }
 choose(Math.min(selected, message.glyph ? 1 : 3)); grid.replaceChildren(); grid.style.gridTemplateColumns = 'repeat(' + message.rows[0].length + ', var(--pixel-size))';
 message.rows.forEach((row, y) => [...row].forEach((value, x) => { const cell = document.createElement('div'); cell.dataset.row = y; cell.dataset.column = x; setCell(cell, value); grid.appendChild(cell); }));
 showSelection();
}
function setCell(cell, value) { cell.textContent = value; const shade = value === '#' || (data.glyph && value === '1') ? 3 : Number(value) || 0; cell.className = 'cell' + (shade ? ' v' + shade : ''); }
function paint(event) {
 const cell = document.elementFromPoint(event.clientX, event.clientY); if (!stroke || !cell || !cell.classList.contains('cell')) return;
 const row = Number(cell.dataset.row), column = Number(cell.dataset.column), value = stroke.value;
 let x = stroke.last ? stroke.last.column : column, y = stroke.last ? stroke.last.row : row;
 const dx = Math.abs(column - x), dy = Math.abs(row - y), sx = x < column ? 1 : -1, sy = y < row ? 1 : -1; let error = dx - dy;
 while (true) { const target = grid.children[y * data.rows[0].length + x]; stroke.cells.set(y + ':' + x, { row: y, column: x, value }); setCell(target, value); if (x === column && y === row) break; const twice = 2 * error; if (twice > -dy) { error -= dy; x += sx; } if (twice < dx) { error += dx; y += sy; } }
 stroke.last = { row, column };
}
grid.addEventListener('contextmenu', event => event.preventDefault());
grid.addEventListener('wheel', event => { if (!data) return; event.preventDefault(); const count = data.glyph ? 2 : 4; choose((selected + (event.deltaY > 0 ? 1 : -1) + count) % count); }, { passive: false });
grid.addEventListener('pointerdown', event => {
 if (!data || (event.button !== 0 && event.button !== 2)) return; event.preventDefault();
 const cell = document.elementFromPoint(event.clientX, event.clientY); if (!cell || !cell.classList.contains('cell')) return;
 const row = Number(cell.dataset.row), column = Number(cell.dataset.column);
 if (event.button === 0 && (event.ctrlKey || event.metaKey || tool === 'select')) {
  grid.setPointerCapture(event.pointerId); selecting = { row, column }; selectTo(event); return;
 }
 if (event.button === 0 && tool === 'paste' && pasteRows) {
  const cells = []; pasteRows.forEach((line, y) => [...line].forEach((char, x) => {
   if (row + y >= data.rows.length || column + x >= data.rows[0].length) return;
   const value = data.glyph ? (char === '.' || char === '0' ? char : '1') : char === '#' ? '3' : char;
   cells.push({ row: row + y, column: column + x, value });
  }));
  vscode.postMessage({ type: 'stroke', version: data.version, cells }); setTool('pencil'); return;
 }
 grid.setPointerCapture(event.pointerId);
 stroke = { value: event.button === 2 ? '.' : String(selected), version: data.version, cells: new Map() }; paint(event);
});
grid.addEventListener('pointermove', event => { if (selecting) selectTo(event); else if (stroke) paint(event); });
function finish(event) { if (selecting) { selecting = null; if (event.type === 'pointercancel') { selection = null; showSelection(); } return; } if (!stroke) return; const current = stroke; stroke = null; if (event.type === 'pointercancel') { vscode.postMessage({type: 'ready'}); return; } vscode.postMessage({ type: 'stroke', version: current.version, cells: [...current.cells.values()] }); }
grid.addEventListener('pointerup', finish); grid.addEventListener('pointercancel', finish);
window.addEventListener('message', event => {
 const message = event.data;
 if (message.type === 'graphic') render(message);
 else if (message.type === 'copied') status.textContent = 'Selection copied. Choose Paste and click a destination.';
 else if (message.type === 'clipboardError') status.textContent = 'Could not access the clipboard.';
 else if (message.type === 'pasteData') {
  const text = typeof message.text === 'string' ? message.text.replace(/\\r\\n/g, '\\n').replace(/\\n$/, '') : '';
  const rows = text.split('\\n');
  if (!text || text.length > 64000 || rows.length > 255 || rows[0].length > 248 || !rows.every(row => row.length === rows[0].length && /^[.0123#]+$/.test(row))) {
   status.textContent = 'Clipboard must contain a rectangular grid of pixels.'; return;
  }
  pasteRows = rows; setTool('paste');
 } else if (message.type === 'unavailable') { data = null; stroke = null; selecting = null; selection = null; grid.replaceChildren(); palette.replaceChildren(); status.textContent = 'This visual declaration is no longer available.'; }
});
setTool('pencil');
vscode.postMessage({type: 'ready'});
</script></body></html>`;
}

module.exports = { registerDrawing, graphics };

// Tiny textarea editing layer for the dependency-free reader workbench.
'use strict';

function codeEdit(value, start, end, key, shiftKey) {
  if (key === 'Enter') {
    const lineStart = value.lastIndexOf('\n', start - 1) + 1;
    const before = value.slice(lineStart, start);
    const indent = (before.match(/^[ \t]*/) || [''])[0];
    const extra = /[{:][ \t]*$/.test(before) ? '    ' : '';
    const text = `\n${indent}${extra}`;
    return { from: start, to: end, text, start: start + text.length, end: start + text.length };
  }
  if (key !== 'Tab') return null;

  if (start === end && !shiftKey) {
    return { from: start, to: end, text: '    ', start: start + 4, end: start + 4 };
  }

  const blockStart = value.lastIndexOf('\n', start - 1) + 1;
  if (start === end) {
    const line = value.slice(blockStart);
    const match = line.match(/^(?: {1,4}|\t)/);
    if (!match) return { from: start, to: end, text: '', start, end };
    const removed = match[0].length;
    return {
      from: blockStart,
      to: blockStart + removed,
      text: '',
      start: Math.max(blockStart, start - removed),
      end: Math.max(blockStart, end - removed),
    };
  }

  const lastSelected = value[end - 1] === '\n' ? end - 1 : end;
  const newline = value.indexOf('\n', lastSelected);
  const blockEnd = newline < 0 ? value.length : newline;
  const lines = value.slice(blockStart, blockEnd).split('\n');
  const text = shiftKey
    ? lines.map(line => line.replace(/^(?: {1,4}|\t)/, '')).join('\n')
    : lines.map(line => `    ${line}`).join('\n');
  return {
    from: blockStart,
    to: blockEnd,
    text,
    start: blockStart,
    end: blockStart + text.length,
  };
}

function installCodeEditor(editor, onChange) {
  editor.addEventListener('keydown', event => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const edit = codeEdit(
      editor.value, editor.selectionStart, editor.selectionEnd, event.key, event.shiftKey,
    );
    if (!edit) return;
    event.preventDefault();
    editor.setRangeText(edit.text, edit.from, edit.to, 'start');
    editor.setSelectionRange(edit.start, edit.end);
    if (onChange) onChange();
  });
}

const LANG_WORDS = /^(?:include|reader|func|var|struct|enum|if|else|while|for|break|continue|return|nil|true|false|bool|void|i64|i32|i16|i8|u64|u32|u16|u8|f64|f32)$/;

/** Color code as HTML. Only Lang itself has its words colored; any other language gets strings and numbers. */
function colorCode(text, lang) {
  const escape = part => part.replace(/[&<>]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[char]);
  const pattern = lang ? /\/\/[^\n]*|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?|#?[A-Za-z_]\w*|\d[\w.]*/g : /"(?:\\.|[^"\\\n])*"?|[A-Za-z_]\w*|\d[\w.]*/g;
  let html = '', at = 0;
  for (const match of text.matchAll(pattern)) {
    const part = match[0], first = part[0];
    const kind = part.startsWith('//') ? 'c' : first === '"' || first === "'" ? 's' : first === '#' ? 'g' : /\d/.test(first) ? 'n' : lang && LANG_WORDS.test(part) ? 'k' : '';
    html += escape(text.slice(at, match.index)) + (kind ? `<span class="${kind}">${escape(part)}</span>` : escape(part));
    at = match.index + part.length;
  }
  return html + escape(text.slice(at));
}

/** A colored copy of the lines on screen, with their numbers, sits behind a see-through textarea. */
function installCodeColors(editor, lang) {
  const copy = document.createElement('pre'), numbers = document.createElement('pre');
  numbers.className = 'nums';
  for (const node of [numbers, copy]) { node.setAttribute('aria-hidden', 'true'); editor.before(node); }
  editor.codeColors = { copy, numbers, lang, lines: [''], first: 0, last: 0, mark: null };
  editor.addEventListener('scroll', () => followCode(editor));
  new ResizeObserver(() => followCode(editor)).observe(editor);
}

/** Keep the copy on top of the text, coloring more lines only when the scroll needs them. */
function followCode(editor, changed = false) {
  const colors = editor.codeColors, { copy, numbers, lines, mark } = colors;
  const height = parseFloat(getComputedStyle(editor).lineHeight), spare = 40;
  const top = Math.floor(editor.scrollTop / height), bottom = Math.min(lines.length, Math.ceil((editor.scrollTop + editor.clientHeight) / height));
  if (changed || top < colors.first || bottom > colors.last) {
    const first = colors.first = Math.max(0, top - spare), last = colors.last = Math.min(lines.length, bottom + spare);
    const text = lines.slice(first, last).join('\n');
    const before = first ? lines.slice(0, first).join('\n').length + 1 : 0;
    const [from, to] = (mark || [0, 0]).map(at => Math.min(text.length, Math.max(0, at - before)));
    copy.innerHTML = `${colorCode(text.slice(0, from), colors.lang)}${to > from ? `<span class="err">${colorCode(text.slice(from, to), colors.lang)}</span>` : ''}${colorCode(text.slice(to), colors.lang)}\n`;
    numbers.textContent = editor.value ? Array.from({ length: last - first }, (_, i) => first + i + 1).join('\n') : '';
  }
  const down = colors.first * height - editor.scrollTop;
  copy.style.transform = `translate(${-editor.scrollLeft}px, ${down}px)`;
  numbers.style.transform = `translateY(${down}px)`;
  // Text scrolled sideways must not run under the line numbers.
  copy.style.clipPath = editor.scrollLeft ? `inset(0 0 0 calc(${editor.scrollLeft}px + 3.2rem))` : '';
}

/** Repaint after the text changes. `mark` is the [start, end) of a mistake. */
function paintCode(editor, mark = null) {
  const colors = editor.codeColors;
  if (!colors) return;
  if (colors.text === editor.value && !mark && !colors.mark) return;
  Object.assign(colors, { text: editor.value, lines: editor.value.split('\n'), mark });
  followCode(editor, true);
}

if (typeof module !== 'undefined') module.exports = { codeEdit, installCodeEditor, colorCode, installCodeColors, paintCode };

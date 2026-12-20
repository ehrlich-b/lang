#!/usr/bin/env node
'use strict';

const assert = require('assert');
const { codeEdit, colorCode } = require('../web/editor.js');

function apply(value, start, end, key, shiftKey = false) {
  const edit = codeEdit(value, start, end, key, shiftKey);
  assert(edit, `expected ${key} to be handled`);
  return {
    value: value.slice(0, edit.from) + edit.text + value.slice(edit.to),
    start: edit.start,
    end: edit.end,
  };
}

assert.deepStrictEqual(apply('x', 0, 0, 'Tab'), { value: '    x', start: 4, end: 4 });
assert.strictEqual(apply('a\nb', 0, 3, 'Tab').value, '    a\n    b');
assert.strictEqual(apply('    a\n\tb', 0, 8, 'Tab', true).value, 'a\nb');
assert.deepStrictEqual(
  apply('if ready {', 10, 10, 'Enter'),
  { value: 'if ready {\n    ', start: 15, end: 15 },
);
assert.strictEqual(apply('    if ready:', 13, 13, 'Enter').value, '    if ready:\n        ');
assert.strictEqual(codeEdit('x', 0, 0, 'Escape', false), null);

// Coloring must never change the text or let code through as HTML.
const strip = html => html.replace(/<[^>]*>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
for (const text of ['', 'if a < b && c > 1 { return "<b>&amp;"; } // <i>', "#parser{ x = 'answer' v:number }", '"never closed', "don't stop", 'café 🧭 42']) {
  for (const lang of [true, false]) {
    const html = colorCode(text, lang);
    if (strip(html) !== text) throw new Error(`coloring changed ${JSON.stringify(text)}: ${html}`);
    if (/<(?!span class="[a-z]+">|\/span>)/.test(html)) throw new Error(`code escaped into HTML: ${html}`);
  }
}
if (!colorCode('return 1', true).includes('<span class="k">return</span>')) throw new Error('Lang words are not colored');
if (colorCode('return 1', false).includes('class="k"')) throw new Error("another language's words were colored as Lang");

console.log('PASS editor_e2e');

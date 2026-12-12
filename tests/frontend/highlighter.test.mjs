// node --test tests/frontend/highlighter.test.mjs  (pure parts only; no DOM)
import test from "node:test";
import assert from "node:assert/strict";
import { normalise, snap } from "../../frontend/js/highlighter.js";

const len = (n) => ({ 3: 10, 4: 20 })[n] ?? 0;

test("forward selection on one line", () => {
  assert.deepEqual(normalise({ startLine: 3, startOffset: 2, endLine: 3, endOffset: 7 }, len),
    { line_start: 3, line_end: 3, start_utf16: 2, end_utf16: 7 });
});

test("backwards selection is flipped", () => {
  assert.deepEqual(normalise({ startLine: 4, startOffset: 5, endLine: 3, endOffset: 1 }, len),
    { line_start: 3, line_end: 4, start_utf16: 1, end_utf16: 5 });
});

test("offsets are clamped to the line", () => {
  assert.deepEqual(normalise({ startLine: 3, startOffset: -4, endLine: 3, endOffset: 99 }, len),
    { line_start: 3, line_end: 3, start_utf16: 0, end_utf16: 10 });
});

test("empty selection gives null", () => {
  assert.equal(normalise({ startLine: 3, startOffset: 4, endLine: 3, endOffset: 4 }, len), null);
});

test("surrogate pairs are never split", () => {
  const s = "QA 👩 x"; // the emoji is two UTF-16 units at 3..4
  assert.equal(snap(s, 4), 5);
  assert.equal(snap(s, 3), 3);
  assert.equal(snap(s, 0), 0);
  assert.equal(snap(s, s.length), s.length);
});

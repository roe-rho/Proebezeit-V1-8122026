// Highlighter: a text selection in the transcript -> line numbers + UTF-16 offsets (DECISION_LOG
// M2, G6). The browser never sends the selected text; the server slices it from its own copy.
//
// Each transcript line is one element `.lt[data-n]` holding exactly one text node, so DOM range
// offsets are already UTF-16 code-unit offsets into that line.

export function lineOf(node) {
  const el = node && (node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement);
  return el ? el.closest("[data-n]") : null;
}

// Pure part (unit-tested with node --test): clamp a selection given as
// {startLine, startOffset, endLine, endOffset} against line lengths (UTF-16 units).
export function normalise(sel, lengthOf) {
  let { startLine, startOffset, endLine, endOffset } = sel;
  if (startLine > endLine || (startLine === endLine && startOffset > endOffset)) {
    [startLine, startOffset, endLine, endOffset] = [endLine, endOffset, startLine, startOffset];
  }
  startOffset = Math.max(0, Math.min(startOffset, lengthOf(startLine)));
  endOffset = Math.max(0, Math.min(endOffset, lengthOf(endLine)));
  if (startLine === endLine && endOffset <= startOffset) return null;
  return { line_start: startLine, line_end: endLine, start_utf16: startOffset, end_utf16: endOffset };
}

// A surrogate pair must not be split (the server would answer E_OFFSET). Move an offset that
// falls between a high and a low surrogate to the end of the pair.
export function snap(text, offset) {
  if (offset > 0 && offset < text.length) {
    const hi = text.charCodeAt(offset - 1);
    const lo = text.charCodeAt(offset);
    if (hi >= 0xd800 && hi <= 0xdbff && lo >= 0xdc00 && lo <= 0xdfff) return offset + 1;
  }
  return offset;
}

// DOM part: read the current selection inside `root`. Returns null when nothing usable is selected.
export function readSelection(root) {
  const sel = window.getSelection();
  if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return null;
  const range = sel.getRangeAt(0);
  if (!root.contains(range.commonAncestorContainer)) return null;
  const lines = [...root.querySelectorAll(".lt[data-n]")];
  const inRange = lines.filter((el) => range.intersectsNode(el));
  if (!inRange.length) return null;
  const first = inRange[0], last = inRange[inRange.length - 1];
  const startEl = lineOf(range.startContainer);
  const endEl = lineOf(range.endContainer);
  const startOffset = startEl === first && range.startContainer.nodeType === Node.TEXT_NODE ? range.startOffset : 0;
  const endOffset = endEl === last && range.endContainer.nodeType === Node.TEXT_NODE
    ? range.endOffset : last.textContent.length;
  const byN = new Map(lines.map((el) => [Number(el.dataset.n), el.textContent]));
  const out = normalise(
    { startLine: Number(first.dataset.n), startOffset, endLine: Number(last.dataset.n), endOffset },
    (n) => (byN.get(n) || "").length,
  );
  if (!out) return null;
  out.start_utf16 = snap(byN.get(out.line_start), out.start_utf16);
  out.end_utf16 = snap(byN.get(out.line_end), out.end_utf16);
  out.preview = range.toString().replace(/\s+/g, " ").trim().slice(0, 120); // shown locally only
  out.rect = range.getBoundingClientRect();
  return out;
}

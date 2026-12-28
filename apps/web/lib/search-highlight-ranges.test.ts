import assert from "node:assert/strict";
import test from "node:test";
import { findSearchHighlightRanges } from "./search-highlight-ranges.ts";

test("matches Polish names without diacritics and keeps original text offsets", () => {
  assert.deepEqual(findSearchHighlightRanges("Św. Tomasz z Akwinu", "sw tomasz"), [
    { start: 0, end: 2 },
    { start: 4, end: 10 },
  ]);
});

test("returns distinct ranges for repeated matches", () => {
  assert.deepEqual(findSearchHighlightRanges("Jan Jantzen", "jan"), [
    { start: 0, end: 3 },
    { start: 4, end: 7 },
  ]);
});

test("preserves UTF-16 offsets when supplementary characters precede a match", () => {
  assert.deepEqual(findSearchHighlightRanges("🙂 Józef", "jozef"), [{ start: 3, end: 8 }]);
});

test("ignores short or empty query terms", () => {
  assert.deepEqual(findSearchHighlightRanges("Święty Jan", "a i"), []);
  assert.deepEqual(findSearchHighlightRanges("Święty Jan", "   "), []);
});

import assert from "node:assert/strict";
import test from "node:test";

import { isSitemapOrderIndexable, isSitemapProfileIndexable } from "./sitemap-policy.ts";

test("sitemap includes only profiles with non-blank public text eligibility", () => {
  assert.equal(isSitemapProfileIndexable({ slug: "empty", indexable: false }), false);
  assert.equal(isSitemapProfileIndexable({ slug: "missing-eligibility" }), false);
  assert.equal(isSitemapProfileIndexable({ indexable: true }), false);
  assert.equal(isSitemapProfileIndexable({ slug: "valuable", indexable: true }), true);
});

test("sitemap includes religious orders only when descriptive content exists", () => {
  assert.equal(isSitemapOrderIndexable({ slug: "empty", description: "   " }), false);
  assert.equal(isSitemapOrderIndexable({ slug: "no-text" }), false);
  assert.equal(isSitemapOrderIndexable({ slug: "with-history", history: "Historia zakonu" }), true);
});

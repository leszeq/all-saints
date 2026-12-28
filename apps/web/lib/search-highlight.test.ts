import assert from "node:assert/strict";
import test from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { highlightSearchText } from "./search-highlight.ts";

test("renders matching text as a mark and escapes untrusted source text", () => {
  const markup = renderToStaticMarkup(highlightSearchText("<script>Jan</script>", "jan"));

  assert.match(markup, /^&lt;script&gt;<mark class="[^"]+">Jan<\/mark>&lt;\/script&gt;$/);
  assert.doesNotMatch(markup, /<script>/);
});

test("returns the original text when the query has no safe highlight range", () => {
  assert.equal(
    renderToStaticMarkup(highlightSearchText("<img src=x onerror=alert(1)>", "x")),
    "&lt;img src=x onerror=alert(1)&gt;",
  );
});

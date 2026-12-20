import assert from "node:assert/strict";
import test from "node:test";
import {
  buildPersonProfileHref,
  buildPersonSourcesPageHref,
  getDirectoryReturnHref,
} from "./person-profile-navigation.ts";

test("keeps directory filters as a safe local return path", () => {
  const directoryHref = "/swieci?search=Nemesia&type=saint&page=2";

  assert.equal(getDirectoryReturnHref(directoryHref), directoryHref);
  assert.equal(
    buildPersonProfileHref("nemesia-valle", directoryHref),
    "/swieci/nemesia-valle?return_to=%2Fswieci%3Fsearch%3DNemesia%26type%3Dsaint%26page%3D2",
  );
  assert.equal(
    buildPersonSourcesPageHref("/swieci/nemesia-valle", 2, directoryHref),
    "/swieci/nemesia-valle?sources_page=2&return_to=%2Fswieci%3Fsearch%3DNemesia%26type%3Dsaint%26page%3D2",
  );
});

test("rejects external or unrelated return targets", () => {
  assert.equal(getDirectoryReturnHref("https://evil.example/"), "/swieci");
  assert.equal(getDirectoryReturnHref("//evil.example/swieci?search=unsafe"), "/swieci");
  assert.equal(getDirectoryReturnHref("/admin?tab=users"), "/swieci");
  assert.equal(getDirectoryReturnHref(["/swieci?gender=female"]), "/swieci?gender=female");
});

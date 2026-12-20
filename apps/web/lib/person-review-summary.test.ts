import assert from "node:assert/strict";
import test from "node:test";

import { getPublicationReviewBadge } from "./person-review-summary.ts";

test("shows a publication badge only when an audited review date exists", () => {
  assert.equal(getPublicationReviewBadge(null, "Opublikowano", "pl-PL"), null);
  assert.equal(getPublicationReviewBadge(undefined, "Opublikowano", "pl-PL"), null);
  assert.equal(getPublicationReviewBadge("niepoprawna data", "Opublikowano", "pl-PL"), null);

  const badge = getPublicationReviewBadge(
    "2026-12-20T11:00:00.000Z",
    "Opublikowano",
    "pl-PL",
  );
  assert.ok(badge);
  assert.equal(badge.label, "Opublikowano");
  assert.match(badge.date, /2026/);
});

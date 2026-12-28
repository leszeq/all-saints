import { createElement, type ReactNode } from "react";
import { findSearchHighlightRanges } from "./search-highlight-ranges.ts";

/** Render search matches as escaped React children, preserving the source text. */
export function highlightSearchText(value: string, query: string): ReactNode {
  const ranges = findSearchHighlightRanges(value, query);
  if (!ranges.length) return value;

  const children: ReactNode[] = [];
  let cursor = 0;
  ranges.forEach((range) => {
    if (range.start > cursor) children.push(value.slice(cursor, range.start));
    children.push(
      createElement(
        "mark",
        {
          key: `${range.start}-${range.end}`,
          className: "rounded-sm bg-gold-200 px-0.5 text-inherit",
        },
        value.slice(range.start, range.end),
      ),
    );
    cursor = range.end;
  });
  if (cursor < value.length) children.push(value.slice(cursor));
  return children;
}

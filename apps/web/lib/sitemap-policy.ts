export interface SitemapProfileCandidate {
  slug?: unknown;
  indexable?: unknown;
}

export interface SitemapOrderCandidate {
  slug?: unknown;
  description?: unknown;
  mission?: unknown;
  history?: unknown;
}

function hasSubstantiveText(value: unknown): boolean {
  return typeof value === "string" && value.trim().length > 0;
}

export function isSitemapProfileIndexable(person: SitemapProfileCandidate): boolean {
  return typeof person.slug === "string" && person.slug.length > 0 && person.indexable === true;
}

export function isSitemapOrderIndexable(order: SitemapOrderCandidate): boolean {
  return (
    typeof order.slug === "string" &&
    order.slug.length > 0 &&
    [order.description, order.mission, order.history].some(hasSubstantiveText)
  );
}

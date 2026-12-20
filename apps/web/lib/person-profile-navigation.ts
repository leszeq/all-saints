const INTERNAL_ORIGIN = "https://person-navigation.invalid";
const DIRECTORY_PATH = "/swieci";

export function getDirectoryReturnHref(value: unknown): string {
  const candidateValue = Array.isArray(value) ? value[0] : value;
  if (typeof candidateValue !== "string") return DIRECTORY_PATH;

  try {
    const candidate = new URL(candidateValue, INTERNAL_ORIGIN);
    if (candidate.origin !== INTERNAL_ORIGIN || candidate.pathname !== DIRECTORY_PATH) {
      return DIRECTORY_PATH;
    }
    return `${candidate.pathname}${candidate.search}`;
  } catch {
    return DIRECTORY_PATH;
  }
}

export function buildPersonProfileHref(slug: string, directoryHref: string): string {
  const returnTo = getDirectoryReturnHref(directoryHref);
  return `/swieci/${encodeURIComponent(slug)}?return_to=${encodeURIComponent(returnTo)}`;
}

export function buildPersonSourcesPageHref(
  profilePath: string,
  page: number,
  returnTo?: string,
): string {
  const params = new URLSearchParams({ sources_page: String(page) });
  if (returnTo) params.set("return_to", getDirectoryReturnHref(returnTo));
  return `${profilePath}?${params.toString()}`;
}

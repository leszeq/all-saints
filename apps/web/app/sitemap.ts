import type { MetadataRoute } from "next";
import { unstable_cache } from "next/cache";
import { fetchOrders, fetchPublicPersonIndex } from "@/lib/api";
import { absoluteSiteUrl } from "@/lib/site-url";
import { isSitemapOrderIndexable, isSitemapProfileIndexable } from "@/lib/sitemap-policy";

// Render the sitemap response on request while caching its expensive API data.
// Production relies on the durable outbox; local development keeps a short TTL
// so the sitemap also converges when a Celery worker is not running.
export const dynamic = "force-dynamic";
export const revalidate = 0;
const SITEMAP_DATA_TTL_SECONDS = process.env.NODE_ENV === "development" ? 5 : 3600;

type SitemapPerson = {
  slug?: string;
  updated_at?: string;
  indexable?: boolean;
};

type SitemapOrder = {
  slug?: string;
  updated_at?: string;
  description?: string | null;
  mission?: string | null;
  history?: string | null;
};

type PersonPage = {
  items?: SitemapPerson[];
  next_cursor?: string | null;
};

function lastModified(value?: string): Date | undefined {
  if (!value) return undefined;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

async function fetchAllPersons(): Promise<SitemapPerson[]> {
  const people: SitemapPerson[] = [];
  let cursor: string | undefined;

  do {
    const result = (await fetchPublicPersonIndex({
      cursor,
      limit: 100,
    })) as PersonPage;
    people.push(...(result.items ?? []));
    cursor = result.next_cursor ?? undefined;
  } while (cursor);

  return people;
}

const getCachedSitemapData = unstable_cache(
  async () => {
    const [people, orders] = await Promise.all([
      fetchAllPersons(),
      fetchOrders() as Promise<SitemapOrder[]>,
    ]);
    return { people, orders };
  },
  ["public-sitemap-data-v1"],
  { tags: ["public-sitemap"], revalidate: SITEMAP_DATA_TTL_SECONDS },
);

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const staticEntries: MetadataRoute.Sitemap = [
    { url: absoluteSiteUrl("/"), changeFrequency: "weekly", priority: 1 },
    { url: absoluteSiteUrl("/swieci"), changeFrequency: "daily", priority: 0.9 },
    { url: absoluteSiteUrl("/zakony"), changeFrequency: "weekly", priority: 0.7 },
    { url: absoluteSiteUrl("/kalendarz"), changeFrequency: "daily", priority: 0.7 },
  ];

  try {
    const { people, orders } = await getCachedSitemapData();

    return [
      ...staticEntries,
      ...people
        .filter((person): person is SitemapPerson & { slug: string } =>
          isSitemapProfileIndexable(person),
        )
        .map((person) => ({
          url: absoluteSiteUrl(`/swieci/${encodeURIComponent(person.slug)}`),
          lastModified: lastModified(person.updated_at),
          changeFrequency: "monthly" as const,
          priority: 0.8,
        })),
      ...orders
        .filter((order): order is SitemapOrder & { slug: string } => isSitemapOrderIndexable(order))
        .map((order) => ({
          url: absoluteSiteUrl(`/zakony/${encodeURIComponent(order.slug)}`),
          lastModified: lastModified(order.updated_at),
          changeFrequency: "monthly" as const,
          priority: 0.6,
        })),
    ];
  } catch {
    // Keep the crawler entry point available during an API/database outage.
    return staticEntries;
  }
}

import { expect, test, type APIRequestContext } from "@playwright/test";

const apiUrl = process.env.E2E_API_URL ?? "http://localhost:8000/api/v1";
const webUrl = process.env.E2E_WEB_URL ?? "http://localhost:3001";
const adminUrl = process.env.E2E_ADMIN_URL ?? "http://localhost:3000";
const password = process.env.E2E_PASSWORD ?? "DemoE2E123!";

const accounts = {
  admin: process.env.E2E_ADMIN_EMAIL ?? "admin.test@encyklopedia.pl",
  editor: process.env.E2E_EDITOR_EMAIL ?? "redaktor.test@encyklopedia.pl",
  reviewer: process.env.E2E_REVIEWER_EMAIL ?? "recenzent.test@encyklopedia.pl",
};

type PublicIndexItem = {
  id: string;
  slug: string;
  indexable?: boolean;
};

type LoginResponse = {
  access_token: string;
};

type CreatedPerson = {
  id: string;
  slug: string;
};

function sitemapLocations(xml: string): string[] {
  return Array.from(xml.matchAll(/<loc>([^<]+)<\/loc>/g), ([, value]) =>
    value
      .replace(/&amp;/g, "&")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">"),
  );
}

async function getFirstPublicPerson(request: APIRequestContext): Promise<PublicIndexItem> {
  let cursor: string | null = null;
  do {
    const response = await request.get(`${apiUrl}/public-index/persons`, {
      params: { limit: 100, ...(cursor ? { cursor } : {}) },
    });
    expect(response.status(), "public index API powinien być dostępny").toBe(200);
    const payload = (await response.json()) as {
      items?: PublicIndexItem[];
      next_cursor?: string | null;
    };
    const person = payload.items?.find((item) => item.indexable === true);
    if (person) return person;
    cursor = payload.next_cursor ?? null;
  } while (cursor);
  throw new Error("Brak opublikowanego, merytorycznego profilu w publicznym indeksie");
}

async function loginAs(request: APIRequestContext, email: string): Promise<string> {
  const response = await request.post(`${apiUrl}/auth/login`, {
    data: { email, password },
  });
  expect(response.ok(), `Logowanie konta testowego ${email}`).toBeTruthy();
  const payload = (await response.json()) as LoginResponse;
  return payload.access_token;
}

function authorization(token: string) {
  return { Authorization: `Bearer ${token}` };
}

async function sitemapHasProfile(request: APIRequestContext, slug: string): Promise<boolean> {
  const response = await request.get(`${webUrl}/sitemap.xml`);
  expect(response.status(), "sitemap powinien być dostępny").toBe(200);
  const locations = sitemapLocations(await response.text());
  const profilePath = `/swieci/${encodeURIComponent(slug)}`;
  return locations.some((location) => new URL(location).pathname === profilePath);
}

test("crawler endpoints expose one canonical public profile URL", async ({ page, request }) => {
  const [robotsResponse, sitemapResponse, person] = await Promise.all([
    request.get(`${webUrl}/robots.txt`),
    request.get(`${webUrl}/sitemap.xml`),
    getFirstPublicPerson(request),
  ]);

  expect(robotsResponse.status()).toBe(200);
  expect(await robotsResponse.text()).toMatch(/Sitemap:\s*\S+\/sitemap\.xml/i);

  expect(sitemapResponse.status()).toBe(200);
  const sitemap = sitemapLocations(await sitemapResponse.text());
  const profilePath = `/swieci/${encodeURIComponent(person.slug)}`;
  const profileLocation = sitemap.find((location) => new URL(location).pathname === profilePath);
  expect(profileLocation, "sitemap powinien zawierać profil z publicznego indeksu").toBeTruthy();

  const canonicalResponse = await request.get(`${webUrl}${profilePath}`, {
    maxRedirects: 0,
  });
  expect(canonicalResponse.status()).toBe(200);
  const canonicalHtml = await canonicalResponse.text();
  const csp = canonicalResponse.headers()["content-security-policy-report-only"];
  expect(csp, "publiczna strona powinna wysyłać CSP w trybie report-only").toContain("script-src");
  const nonce = csp?.match(/'nonce-([^']+)'/)?.[1];
  expect(nonce, "CSP powinno mieć świeży nonce").toBeTruthy();
  expect(canonicalHtml).toContain(`nonce="${nonce}"`);
  const canonicalHref = canonicalHtml.match(/<link rel="canonical" href="([^"]+)"/i)?.[1];
  expect(canonicalHref, "profil powinien mieć link canonical").toBeTruthy();
  expect(new URL(canonicalHref!, webUrl).pathname).toBe(profilePath);

  const uuidResponse = await page.goto(`${webUrl}/swieci/${person.id}`);
  expect(uuidResponse?.status()).toBe(200);
  await expect(page).toHaveURL(new URL(profilePath, webUrl).toString());

  const contents = page.getByRole("navigation", { name: "Na tej stronie" });
  await expect(contents).toBeVisible();
  const brokenAnchors = await contents.locator('a[href^="#"]').evaluateAll((anchors) =>
    anchors
      .map((anchor) => (anchor as HTMLAnchorElement).getAttribute("href")?.slice(1) ?? "")
      .filter((id) => !id || !document.getElementById(id)?.textContent?.trim()),
  );
  expect(brokenAnchors, "TOC should link only to rendered, nonempty profile sections").toEqual([]);
});

test("panel administratora wysyła CSP w trybie report-only", async ({ request }) => {
  const response = await request.get(`${adminUrl}/login`);
  expect(response.status()).toBe(200);
  const policy = response.headers()["content-security-policy-report-only"];
  expect(policy).toContain("script-src");
  expect(policy).toContain("object-src 'none'");
});

test("publikacja i usunięcie odświeżają sitemapę; profil bez źródeł nie pokazuje weryfikacji", async ({ request, page }) => {
  const editorToken = await loginAs(request, accounts.editor);
  const reviewerToken = await loginAs(request, accounts.reviewer);
  const uniqueSuffix = `${Date.now()}-${test.info().workerIndex}`;
  let person: CreatedPerson | null = null;

  try {
    const createResponse = await request.post(`${apiUrl}/persons`, {
      headers: authorization(editorToken),
      data: {
        canonical_name: `Św. Sitemap E2E ${uniqueSuffix}`,
        person_type: "saint",
        status: "draft",
        gender: "unknown",
        summary_pl: "Profil techniczny do sprawdzenia odświeżania sitemap.",
        biography_pl: "Profil techniczny do sprawdzenia cyklu publikacji i usunięcia.",
      },
    });
    expect(createResponse.status()).toBe(201);
    person = (await createResponse.json()) as CreatedPerson;

    await expect.poll(() => sitemapHasProfile(request, person!.slug)).toBe(false);

    const reviewResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(editorToken),
        data: { target_status: "review", expected_version: 1 },
      },
    );
    expect(reviewResponse.status()).toBe(200);

    const sourceResponse = await request.post(`${apiUrl}/sources/person-links/${person.id}/web`, {
      headers: authorization(editorToken),
      data: {
        title: "Źródło testowego profilu sitemap",
        url: `https://example.test/sitemap/${uniqueSuffix}`,
        is_primary: true,
      },
    });
    expect(sourceResponse.status()).toBe(201);
    const sourceLink = (await sourceResponse.json()) as { id: string };

    const publishResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(reviewerToken),
        data: { target_status: "published", expected_version: 3 },
      },
    );
    expect(publishResponse.status()).toBe(200);

    await expect.poll(() => sitemapHasProfile(request, person!.slug)).toBe(true);

    const adminToken = await loginAs(request, accounts.admin);
    const sourceDeleteResponse = await request.delete(
      `${apiUrl}/sources/person-links/${person.id}/${sourceLink.id}`,
      { headers: authorization(adminToken) },
    );
    expect(sourceDeleteResponse.status()).toBe(204);

    const publicPersonResponse = await request.get(`${apiUrl}/persons/${person.slug}`);
    expect(publicPersonResponse.status()).toBe(200);
    expect((await publicPersonResponse.json()).sources).toEqual([]);
    await page.goto(`${webUrl}/swieci/${person.slug}`);
    await expect(page.getByText("Zweryfikowany", { exact: true })).toHaveCount(0);

    const deleteResponse = await request.delete(`${apiUrl}/persons/${person.id}`, {
      headers: authorization(adminToken),
    });
    expect(deleteResponse.status()).toBe(204);
    const deletedSlug = person.slug;
    person = null;

    await expect.poll(() => sitemapHasProfile(request, deletedSlug)).toBe(false);
  } finally {
    if (person) {
      const adminToken = await loginAs(request, accounts.admin);
      const cleanupResponse = await request.delete(`${apiUrl}/persons/${person.id}`, {
        headers: authorization(adminToken),
      });
      expect(cleanupResponse.status()).toBe(204);
    }
  }
});

test("mobile profile reaches sources in two taps and returns with directory filters", async ({ request, page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const editorToken = await loginAs(request, accounts.editor);
  const reviewerToken = await loginAs(request, accounts.reviewer);
  const uniqueSuffix = `${Date.now()}-${test.info().workerIndex}`;
  const canonicalName = `Św. Mobilny profil ${uniqueSuffix}`;
  let person: CreatedPerson | null = null;

  try {
    const createResponse = await request.post(`${apiUrl}/persons`, {
      headers: authorization(editorToken),
      data: {
        canonical_name: canonicalName,
        person_type: "saint",
        status: "draft",
        gender: "unknown",
        summary_pl: "Profil mobilny do sprawdzenia drogi do źródeł.",
        biography_pl: "Krótki tekst testowy z bibliografią.",
      },
    });
    expect(createResponse.status()).toBe(201);
    person = (await createResponse.json()) as CreatedPerson;

    const reviewResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(editorToken),
        data: { target_status: "review", expected_version: 1 },
      },
    );
    expect(reviewResponse.status()).toBe(200);

    const sourceResponse = await request.post(`${apiUrl}/sources/person-links/${person.id}/web`, {
      headers: authorization(editorToken),
      data: {
        title: `Źródło mobilnego profilu ${uniqueSuffix}`,
        url: `https://example.test/mobile-profile/${uniqueSuffix}`,
        is_primary: true,
      },
    });
    expect(sourceResponse.status()).toBe(201);

    const publishResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(reviewerToken),
        data: { target_status: "published", expected_version: 3 },
      },
    );
    expect(publishResponse.status()).toBe(200);

    const directoryUrl = new URL(`${webUrl}/swieci`);
    directoryUrl.searchParams.set("search", canonicalName);
    directoryUrl.searchParams.set("type", "saint");
    await page.goto(directoryUrl.toString());
    const encodedSlug = encodeURIComponent(person.slug);
    const result = page.locator(`a[href^="/swieci/${encodedSlug}?return_to="]`);
    await expect(result).toHaveCount(1);

    // First tap opens the profile; the TOC link is the second tap to sources.
    await result.click();
    const contents = page.getByRole("navigation", { name: "Na tej stronie" });
    for (const absentSection of [
      "Uznanie Kościoła",
      "Patronaty",
      "Zakony i zgromadzenia",
      "Modlitwa",
      "Atrybuty ikonograficzne",
    ]) {
      await expect(contents.getByRole("link", { name: absentSection })).toHaveCount(0);
    }
    await contents.getByRole("link", { name: "Źródła i bibliografia" }).click();
    await expect(page.locator("#bibliografia")).toBeInViewport();
    await expect(page.locator("#bibliografia")).toContainText(`Źródło mobilnego profilu ${uniqueSuffix}`);

    const backLink = page.getByRole("link", { name: "Wróć do katalogu" });
    const backHref = new URL((await backLink.getAttribute("href")) ?? "/", webUrl);
    expect(backHref.pathname).toBe("/swieci");
    expect(backHref.searchParams.get("search")).toBe(canonicalName);
    expect(backHref.searchParams.get("type")).toBe("saint");
    await Promise.all([
      page.waitForURL((url) => url.pathname === "/swieci"),
      backLink.click(),
    ]);
    const returnedUrl = new URL(page.url());
    expect(returnedUrl.pathname).toBe("/swieci");
    expect(returnedUrl.searchParams.get("search")).toBe(canonicalName);
    expect(returnedUrl.searchParams.get("type")).toBe("saint");
    await expect(result).toBeVisible();
  } finally {
    if (person) {
      const adminToken = await loginAs(request, accounts.admin);
      const cleanupResponse = await request.delete(`${apiUrl}/persons/${person.id}`, {
        headers: authorization(adminToken),
      });
      expect(cleanupResponse.status()).toBe(204);
    }
  }
});

test("profil osadza jeden bezpieczny i parsowalny blok JSON-LD", async ({ page, request }) => {
  const editorToken = await loginAs(request, accounts.editor);
  const reviewerToken = await loginAs(request, accounts.reviewer);
  const uniqueSuffix = `${Date.now()}-${test.info().workerIndex}`;
  const maliciousSummary =
    `Opis profilu ${uniqueSuffix} </script><script>window.jsonLdProbe=(window.jsonLdProbe||0)+1</script>`;
  let person: CreatedPerson | null = null;

  await page.addInitScript(() => {
    (window as Window & { jsonLdProbe?: number }).jsonLdProbe = 0;
  });

  try {
    const createResponse = await request.post(`${apiUrl}/persons`, {
      headers: authorization(editorToken),
      data: {
        canonical_name: `Św. JSON-LD E2E ${uniqueSuffix}`,
        person_type: "saint",
        status: "draft",
        gender: "unknown",
        summary_pl: maliciousSummary,
        biography_pl: "Profil techniczny do sprawdzenia bezpiecznego JSON-LD.",
      },
    });
    expect(createResponse.status()).toBe(201);
    person = (await createResponse.json()) as CreatedPerson;

    const reviewResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(editorToken),
        data: { target_status: "review", expected_version: 1 },
      },
    );
    expect(reviewResponse.status()).toBe(200);

    const sourceResponse = await request.post(`${apiUrl}/sources/person-links/${person.id}/web`, {
      headers: authorization(editorToken),
      data: {
        title: "Źródło testowego profilu JSON-LD",
        url: `https://example.test/json-ld/${uniqueSuffix}`,
        is_primary: true,
      },
    });
    expect(sourceResponse.status()).toBe(201);

    const publishResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(reviewerToken),
        data: { target_status: "published", expected_version: 3 },
      },
    );
    expect(publishResponse.status()).toBe(200);

    await page.goto(`${webUrl}/swieci/${person.slug}`);
    const jsonLdScript = page.locator('script[type="application/ld+json"]');
    await expect(jsonLdScript).toHaveCount(1);

    const serialized = await jsonLdScript.textContent();
    expect(serialized).toBeTruthy();
    expect(serialized).not.toContain("</script>");
    const parsed = JSON.parse(serialized ?? "null") as {
      "@graph"?: Array<{ description?: string }>;
    };
    expect(parsed["@graph"]?.[0]?.description).toBe(maliciousSummary);
    expect(await page.evaluate(() => (window as Window & { jsonLdProbe?: number }).jsonLdProbe)).toBe(0);
  } finally {
    if (person) {
      const adminToken = await loginAs(request, accounts.admin);
      const cleanupResponse = await request.delete(`${apiUrl}/persons/${person.id}`, {
        headers: authorization(adminToken),
      });
      expect(cleanupResponse.status()).toBe(204);
    }
  }
});

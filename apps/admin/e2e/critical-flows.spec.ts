import { expect, test, type APIRequestContext } from "@playwright/test";

const apiUrl = process.env.E2E_API_URL ?? "http://localhost:8000/api/v1";
const webUrl = process.env.E2E_WEB_URL ?? "http://localhost:3001";
const password = process.env.E2E_PASSWORD ?? "DemoE2E123!";

const accounts = {
  admin: process.env.E2E_ADMIN_EMAIL ?? "admin.test@encyklopedia.pl",
  editor: process.env.E2E_EDITOR_EMAIL ?? "redaktor.test@encyklopedia.pl",
  reviewer: process.env.E2E_REVIEWER_EMAIL ?? "recenzent.test@encyklopedia.pl",
};

type LoginResponse = {
  access_token: string;
};

type CreatedPerson = {
  id: string;
  slug: string;
  canonical_name: string;
};

type CalendarMonthEntry = {
  date: string;
  person: {
    slug: string;
    canonical_name: string;
  };
  calendar: {
    code: string;
  };
};

async function loginAs(request: APIRequestContext, email: string) {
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

test("redaktor loguje się do panelu administracyjnego", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Adres e-mail").fill(accounts.editor);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: "Zaloguj się" }).click();

  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("heading", { name: "Pulpit redakcyjny" })).toBeVisible();
});

test("topbar prowadzi do listy osób bez pustych kontrolek", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Adres e-mail").fill(accounts.editor);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: "Zaloguj się" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  const peopleLink = page.getByRole("link", { name: "Otwórz listę osób i świętych" });
  await expect(peopleLink).toHaveAttribute("href", "/dashboard/persons");
  await expect(peopleLink).toContainText("Osoby i święci");
  await expect(page.getByRole("button", { name: "Powiadomienia" })).toHaveCount(0);

  await peopleLink.click();
  await expect(page).toHaveURL(/\/dashboard\/persons$/);
});

test("błędy walidacji logowania są powiązane z polami", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Zaloguj się" }).click();

  const email = page.getByLabel("Adres e-mail");
  const passwordInput = page.locator("#password");
  await expect(email).toHaveAttribute("aria-invalid", "true");
  await expect(email).toHaveAttribute("aria-describedby", "login-email-error");
  await expect(page.locator("#login-email-error")).toHaveRole("alert");
  await expect(passwordInput).toHaveAttribute("aria-invalid", "true");
  await expect(passwordInput).toHaveAttribute("aria-describedby", "login-password-error");
  await expect(page.locator("#login-password-error")).toHaveRole("alert");
});

test("formularz osoby kieruje fokus na pierwsze pole z błędem", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Adres e-mail").fill(accounts.editor);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: "Zaloguj się" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  await page.goto("/dashboard/persons/new");
  await page.getByRole("button", { name: "Utwórz osobę" }).click();

  const canonicalName = page.locator("#person-field-canonical_name");
  await expect(canonicalName).toBeFocused();
  await expect(canonicalName).toHaveAttribute("aria-describedby", "person-field-canonical_name-error");
});

test("lista i formularz osób zachowują semantykę przy 200 procentach zoomu", async ({ page }) => {
  // Połowa szerokości desktopowego viewportu odwzorowuje CSS viewport przy 200% zoomu.
  await page.setViewportSize({ width: 640, height: 900 });
  await page.goto("/login");
  await page.getByLabel("Adres e-mail").fill(accounts.editor);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: "Zaloguj się" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  await page.goto("/dashboard/persons");
  const list = page.getByRole("table", { name: "Lista osób i świętych" });
  await expect(list).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Szukaj osób po imieniu lub nazwie" })).toBeVisible();

  const listWidths = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    body: document.body.scrollWidth,
  }));
  const tableScroller = list.locator("xpath=..");
  const tableScrollWidths = await tableScroller.evaluate((element) => ({
    client: element.clientWidth,
    scroll: element.scrollWidth,
  }));
  expect(listWidths.body).toBeLessThanOrEqual(listWidths.viewport + 1);
  expect(tableScrollWidths.scroll).toBeGreaterThan(tableScrollWidths.client);

  await page.goto("/dashboard/persons/new");
  const form = page.locator("form");
  const canonicalName = page.getByRole("textbox", { name: "Imię kanoniczne (PL) *" });
  await expect(form).toHaveCount(1);
  await expect(canonicalName).toBeVisible();

  await page.getByRole("button", { name: "Utwórz osobę" }).click();
  await expect(canonicalName).toHaveAttribute("aria-invalid", "true");
  await expect(canonicalName).toHaveAttribute("aria-describedby", "person-field-canonical_name-error");
  const canonicalNameError = page.locator("#person-field-canonical_name-error");
  await expect(canonicalNameError).toHaveRole("alert");
  await expect(canonicalNameError).toBeVisible();
});

test("szkic staje się publiczny dopiero po pełnym workflow", async ({ page, request }) => {
  const editorToken = await loginAs(request, accounts.editor);
  const reviewerToken = await loginAs(request, accounts.reviewer);
  const uniqueSuffix = `${Date.now()}-${test.info().workerIndex}`;
  let person: CreatedPerson | null = null;

  try {
    const createResponse = await request.post(`${apiUrl}/persons`, {
      headers: authorization(editorToken),
      data: {
        canonical_name: `Św. Test E2E ${uniqueSuffix}`,
        person_type: "saint",
        status: "draft",
        gender: "unknown",
        summary_pl: "Zweryfikowane streszczenie testowego rekordu end-to-end.",
        biography_pl: "Zweryfikowany biogram testowego rekordu end-to-end.",
      },
    });
    expect(createResponse.status()).toBe(201);
    person = (await createResponse.json()) as CreatedPerson;

    const hiddenApiResponse = await request.get(`${apiUrl}/persons/${person.slug}`);
    expect(hiddenApiResponse.status()).toBe(404);

    await page.goto(`${webUrl}/swieci/${person.slug}`);
    await expect(page.getByRole("heading", { name: "Nie znaleziono strony" })).toBeVisible();

    const bookResponse = await request.post(`${apiUrl}/sources/bibliography`, {
      headers: authorization(editorToken),
      data: {
        source_type: "book",
        title: `Kronika życia testowego profilu ${uniqueSuffix}`,
        authors: "Autor testowy",
        publisher: "Wydawnictwo E2E",
        year: 2020,
      },
    });
    expect(bookResponse.status()).toBe(201);
    const book = (await bookResponse.json()) as { id: string };

    const bookAssignmentResponse = await request.post(`${apiUrl}/sources/person-links/${person.id}`, {
      headers: authorization(editorToken),
      data: { bibliography_id: book.id, is_primary: true },
    });
    expect(bookAssignmentResponse.status()).toBe(201);

    const archiveResponse = await request.post(`${apiUrl}/sources/historical-sources`, {
      headers: authorization(editorToken),
      data: {
        title: `Akta procesu testowego ${uniqueSuffix}`,
        source_type: "manuscript",
        repository: "Archiwum E2E",
        call_number: `AE-${uniqueSuffix}`,
        date_range: "1230–1235",
        digitization_url: `https://example.test/archive/${uniqueSuffix}`,
        is_digitized: true,
      },
    });
    expect(archiveResponse.status()).toBe(201);
    const archive = (await archiveResponse.json()) as { id: string };

    const archiveAssignmentResponse = await request.post(`${apiUrl}/sources/person-links/${person.id}`, {
      headers: authorization(editorToken),
      data: { historical_source_id: archive.id },
    });
    expect(archiveAssignmentResponse.status()).toBe(201);

    const reviewResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(editorToken),
        data: { target_status: "review", expected_version: 3 },
      },
    );
    expect(reviewResponse.status()).toBe(200);
    expect((await reviewResponse.json()).status).toBe("review");

    const publishResponse = await request.post(
      `${apiUrl}/editorial/queue/${person.id}/transition`,
      {
        headers: authorization(reviewerToken),
        data: { target_status: "published", expected_version: 4 },
      },
    );
    expect(publishResponse.status()).toBe(200);
    expect((await publishResponse.json()).status).toBe("published");

    const publishedPageResponse = await page.goto(`${webUrl}/swieci/${person.slug}`);
    expect(publishedPageResponse?.status()).toBe(200);
    await expect(page.getByRole("heading", { name: person.canonical_name })).toBeVisible();
    const bibliography = page.locator("#bibliografia");
    await expect(bibliography.getByRole("heading", { name: "Źródła i bibliografia" })).toBeVisible();
    await expect(bibliography.getByRole("heading", { name: `Kronika życia testowego profilu ${uniqueSuffix}` })).toBeVisible();
    await expect(bibliography.getByText("Autor testowy · Wydawnictwo E2E · 2020")).toBeVisible();
    await expect(bibliography.getByText("Brak odsyłacza online. Źródło można odszukać na podstawie opisu bibliograficznego.")).toBeVisible();
    await expect(bibliography.getByRole("heading", { name: `Akta procesu testowego ${uniqueSuffix}` })).toBeVisible();
    await expect(bibliography.getByText("Archiwum E2E")).toBeVisible();
    await expect(bibliography.getByText(`AE-${uniqueSuffix}`)).toBeVisible();
    await expect(bibliography.getByText("1230–1235")).toBeVisible();
    await expect(bibliography.getByRole("link", { name: /Zobacz wersję cyfrową/ })).toHaveAttribute(
      "href",
      `https://example.test/archive/${uniqueSuffix}`,
    );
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

test("profil prowadzi do dnia i zachowuje wybrany kalendarz", async ({ page, request }) => {
  const year = new Date().getUTCFullYear();
  const monthResponse = await request.get(
    `${apiUrl}/calendar/month/${year}/8?calendar_code=roman_pl&include_universal=true&include_martyrology=true`,
  );
  expect(monthResponse.ok()).toBeTruthy();
  const month = (await monthResponse.json()) as {
    days: Array<{
      date: string;
      entries: Array<{
        person: CalendarMonthEntry["person"] | null;
        calendar: CalendarMonthEntry["calendar"];
      }>;
    }>;
  };
  const candidate = month.days
    .flatMap((day) =>
      day.entries
        .filter((entry): entry is { person: CalendarMonthEntry["person"]; calendar: CalendarMonthEntry["calendar"] } => Boolean(entry.person))
        .map((entry) => ({ date: day.date, ...entry })),
    )[0];
  expect(candidate, "Sierpniowy fixture musi zawierać osobę z wpisem kalendarzowym").toBeTruthy();
  if (!candidate) return;

  await page.goto(`${webUrl}/swieci/${candidate.person.slug}`);
  await expect(page.getByRole("heading", { name: candidate.person.canonical_name, exact: true })).toBeVisible();

  const dayPath = `/kalendarz/${candidate.date}?calendar=${encodeURIComponent(candidate.calendar.code)}`;
  const dayLink = page.locator(`#wspomnienia a[href="${dayPath}"]`);
  await expect(dayLink).toHaveCount(1);
  await dayLink.click();
  await expect(page).toHaveURL(new URL(dayPath, webUrl).toString());

  const profileLink = page.locator(`a[href="/swieci/${candidate.person.slug}"]`).first();
  await expect(profileLink).toBeVisible();
  await profileLink.click();
  await expect(page).toHaveURL(new URL(`/swieci/${candidate.person.slug}`, webUrl).toString());
  await expect(page.getByRole("heading", { name: candidate.person.canonical_name, exact: true })).toBeVisible();
});

test("redaktor może przesłać obraz, a podgląd redakcyjny pozostaje prywatny", async ({ request }) => {
  const editorToken = await loginAs(request, accounts.editor);
  const png = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
    "base64",
  );

  const uploadResponse = await request.post(`${apiUrl}/sources/images/upload`, {
    headers: authorization(editorToken),
    multipart: {
      file: {
        name: "avatar-e2e.png",
        mimeType: "image/png",
        buffer: png,
      },
    },
  });

  expect(uploadResponse.status()).toBe(201);
  const uploaded = (await uploadResponse.json()) as {
    url: string;
    thumbnail_url: string;
    storage_key: string;
    mime_type: string;
    width_px: number;
    height_px: number;
  };
  expect(uploaded).toMatchObject({
    mime_type: "image/webp",
    width_px: 1,
    height_px: 1,
  });

  for (const imageUrl of [uploaded.url, uploaded.thumbnail_url]) {
    const privateImageUrl = imageUrl.replace("/images/files/", "/images/private-files/");
    const imageResponse = await request.get(privateImageUrl, {
      headers: authorization(editorToken),
    });
    expect(imageResponse.status()).toBe(200);
    expect(imageResponse.headers()["content-type"]).toContain("image/webp");
    expect((await imageResponse.body()).byteLength).toBeGreaterThan(0);

    const publicResponse = await request.get(imageUrl);
    expect(publicResponse.status()).toBe(404);
  }
});

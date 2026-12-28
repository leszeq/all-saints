import { expect, test } from "@playwright/test";

const apiUrl = process.env.E2E_API_URL ?? "http://localhost:8000/api/v1";
const webUrl = process.env.E2E_WEB_URL ?? "http://localhost:3001";

type PublicOrder = { id: string; slug: string };
type Occupation = { id: string; name_pl: string };
type PersonResults = { total: number };

test("katalog łączy Dominikanów z okresem i zachowuje filtry w historii", async ({ page, request }) => {
  const orderResponse = await request.get(`${apiUrl}/orders`, {
    params: { search: "Dominikanie", per_page: 100 },
  });
  expect(orderResponse.ok()).toBeTruthy();
  const orders = (await orderResponse.json()) as PublicOrder[];
  const dominicans = orders.find((order) => order.slug === "dominikanie");
  expect(dominicans, "Import referencyjny powinien udostępnić zakon dominikański").toBeDefined();
  if (!dominicans) return;

  const expectedResponse = await request.get(`${apiUrl}/persons`, {
    params: {
      order_id: dominicans.id,
      period: "medieval",
      per_page: 18,
      locale: "pl",
    },
  });
  expect(expectedResponse.ok()).toBeTruthy();
  const expected = (await expectedResponse.json()) as PersonResults;

  await page.goto(`${webUrl}/swieci`);
  await page.locator('select[name="order_id"]').selectOption(dominicans.id);
  await page.locator('input[name="period"][value="medieval"]').locator("xpath=..")
    .click();
  await page.getByRole("button", { name: "Filtruj" }).click();

  await expect(page).toHaveURL(/order_id=.*period=medieval|period=medieval.*order_id=/);
  await expect(page.locator('select[name="order_id"]')).toHaveValue(dominicans.id);
  await expect(page.locator('input[name="period"][value="medieval"]')).toBeChecked();
  await expect(page.locator("[data-analytics-result-count]")).toHaveAttribute(
    "data-analytics-result-count",
    String(expected.total),
  );

  await page.goBack();
  await expect(page).toHaveURL(`${webUrl}/swieci`);
  await page.goForward();
  await expect(page).toHaveURL(/order_id=.*period=medieval|period=medieval.*order_id=/);
  await expect(page.locator('select[name="order_id"]')).toHaveValue(dominicans.id);
});

test("patronat z zawodem zachowuje przecięcie, a nieistniejąca kombinacja pokazuje zero", async ({
  page,
  request,
}) => {
  const occupationsResponse = await request.get(`${apiUrl}/taxonomy/occupations`, {
    params: { per_page: 100 },
  });
  expect(occupationsResponse.ok()).toBeTruthy();
  const occupations = (await occupationsResponse.json()) as Occupation[];
  expect(occupations.length, "Seed testowy powinien wystawić zawody do selektora").toBeGreaterThan(0);
  const occupation = occupations[0];
  if (!occupation) return;
  const occupationId = occupation.id;
  const occupationLabel = occupation.name_pl;
  const combinedParams = new URLSearchParams({
    patronage: "health",
    occupation_id: occupationId,
  });
  const combinedResponse = await request.get(`${apiUrl}/persons`, {
    params: { patronage: "health", occupation_id: occupationId, per_page: 18, locale: "pl" },
  });
  expect(combinedResponse.ok()).toBeTruthy();
  const combined = (await combinedResponse.json()) as PersonResults;

  await page.goto(`${webUrl}/swieci?${combinedParams.toString()}`);
  await expect(page.locator('input[name="patronage"][value="health"]')).toBeChecked();
  await expect(page.getByRole("link", { name: "Usuń filtr: W chorobie" })).toBeVisible();
  await expect(page.locator("[data-analytics-result-count]")).toHaveAttribute(
    "data-analytics-result-count",
    String(combined.total),
  );

  await page.getByRole("link", { name: `Usuń filtr: ${occupationLabel}` }).click();
  await expect(page).toHaveURL(/patronage=health/);
  await expect(page).not.toHaveURL(/occupation_id=/);

  const noResultsParams = new URLSearchParams({
    patronage: "health",
    occupation_id: crypto.randomUUID(),
  });
  const noResultsResponse = await request.get(`${apiUrl}/persons`, {
    params: {
      patronage: "health",
      occupation_id: noResultsParams.get("occupation_id") ?? "",
      per_page: 18,
      locale: "pl",
    },
  });
  expect(noResultsResponse.ok()).toBeTruthy();
  expect(((await noResultsResponse.json()) as PersonResults).total).toBe(0);

  await page.goto(`${webUrl}/swieci?${noResultsParams.toString()}`);
  await expect(page.getByText("Brak wyników", { exact: true })).toBeVisible();
  await expect(page.locator("[data-analytics-result-count]")).toHaveAttribute(
    "data-analytics-result-count",
    "0",
  );
});

test("puste wyszukiwanie pokazuje przykłady i pozwala skorygować zapytanie", async ({
  page,
  request,
}) => {
  const search = `e2efilenotfound${crypto.randomUUID().replaceAll("-", "")}`;
  const apiResponse = await request.get(`${apiUrl}/persons`, {
    params: { search, per_page: 18, locale: "pl" },
  });
  expect(apiResponse.ok()).toBeTruthy();
  expect(((await apiResponse.json()) as PersonResults).total).toBe(0);

  await page.goto(`${webUrl}/swieci?search=${encodeURIComponent(search)}`);
  await expect(page.getByText("Brak wyników", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Jan Paweł II" })).toBeVisible();
  await page.getByRole("link", { name: "Wyczyść wyszukiwanie" }).click();
  await expect(page).toHaveURL(`${webUrl}/swieci`);
});

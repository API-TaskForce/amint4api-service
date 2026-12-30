import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const YAML = `associated_saas: Otter Maps
type: api_first
url: https://otter.example.com
syntax_version: 0.3
date: 2026-12-01
currency: USD
consumption_units: [calls]
capacity:
  quota_calls: {value: 10, unit: calls, period: {value: 1, unit: DAY}}
plans:
  basic: {price: 3.5, period: {value: 1, unit: MONTH}, quota: quota_calls, seats: "<b>two</b>"}
strange_block: {note: kept}
`;

/** No automatic error of accessibility, in light and dark mode (SC-005). */
async function accessible(page: Page, part = "html") {
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    await page.waitForTimeout(250);
    const { violations } = await new AxeBuilder({ page })
      .include(part)
      .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ; ")}`)).toEqual([]);
  }
}

async function register(page: Page) {
  const name = `e2e_${Date.now().toString(36)}${Math.floor(Math.random() * 1000)}`;
  await page.goto("/register");
  await page.getByLabel("User name").fill(name);
  await page.getByLabel("Email").fill(`${name}@example.com`);
  await page.getByLabel("Password").fill("a long password");
  await accessible(page);
  await page.getByRole("button", { name: "Create the account" }).click();
  await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
  return name;
}

test("a reviewer reaches the evidence of a value without an account", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/What every API/);
  await page.getByRole("searchbox").fill("pigeon");
  await expect(page).toHaveURL(/q=pigeon/); // it can be shared
  await accessible(page);
  await page.getByRole("link", { name: /Pigeon Mail/ }).click();
  await expect(page.getByText("Generated draft").first()).toBeVisible();
  await expect(page.getByText("$0.10")).toBeVisible(); // what extracting it cost

  await page.getByRole("button", { name: "100 emails / month" }).click();
  const panel = page.getByRole("dialog");
  await expect(panel).toContainText("Free: 100 emails every month");
  await expect(panel.getByRole("link")).toHaveAttribute("href", "https://pigeon.example.com/pricing");
  await accessible(page);
  await page.keyboard.press("Escape");
  await expect(panel).toBeHidden();

  // Six plans that only change in a number are one card.
  const slider = page.getByRole("slider");
  await expect(slider).toHaveAttribute("aria-valuetext", "cloud 1m");
  await slider.fill("5");
  await expect(page.getByRole("button", { name: "€600" })).toBeVisible();

  await page.getByRole("button", { name: "See them" }).click();
  await expect(page.getByRole("heading", { name: "Free emails" })).toBeVisible();
  await accessible(page);
  await page.getByRole("tab", { name: "Other terms" }).click();
  await expect(page.getByText("Answers in one day")).toBeVisible();
  await page.getByRole("tab", { name: "ACM2YAML" }).click();
  await expect(page.locator("pre")).toContainText("associated_saas: Pigeon Mail");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Get the Datasheet" }).click();
  expect((await download).suggestedFilename()).toBe("pigeon-mail-v1.yaml");
});

test("what is private or does not exist is the same page", async ({ page }) => {
  await page.goto("/datasheets/00000000-0000-0000-0000-000000000000");
  await expect(page.getByRole("heading", { name: "There is nothing here" })).toBeVisible();
  await accessible(page);
  await page.goto("/extract");
  await expect(page).toHaveURL(/login\?next=%2Fextract/);
  await accessible(page);
});

test("a user has a catalogue, and a visitor only sees what is public", async ({ page, browser }) => {
  const name = await register(page);
  await accessible(page);

  await page.getByRole("button", { name: "Upload" }).click();
  await page.getByLabel("Text of the Datasheet").fill(YAML.replace("api_first", "nothing"));
  await page.getByRole("button", { name: "Upload the Datasheet" }).click();
  await expect(page.getByRole("alert")).toContainText("`type` must be one of");
  await page
    .locator('input[type="file"]')
    .setInputFiles({ name: "otter.yaml", mimeType: "text/yaml", buffer: Buffer.from(YAML) });
  await page.getByRole("button", { name: "Upload the Datasheet" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Otter Maps" })).toBeVisible();
  await expect(page.getByText("<b>two</b>")).toBeVisible(); // text, and not HTML
  await expect(page.getByText("$3.50")).toHaveCount(3);
  await page.getByRole("tab", { name: "Other terms" }).click();
  await expect(page.getByText("kept")).toBeVisible();
  const address = page.url().split("?")[0]!;

  await page.getByRole("button", { name: "Collections", exact: true }).click();
  await page.getByRole("button", { name: "New collection" }).click();
  await page.getByLabel("Name", { exact: true }).fill("My maps");
  await page.locator("label", { has: page.getByRole("radio", { name: "map" }) }).click();
  await page.getByRole("radio", { name: /Public/ }).check();
  await accessible(page);
  await page.getByRole("button", { name: "Create the collection" }).click();
  await expect(page.getByRole("checkbox", { name: "My maps" })).toBeChecked();
  await page.getByRole("button", { name: "Done" }).click();

  const visitor = await (await browser.newContext()).newPage();
  await visitor.goto(address);
  await expect(visitor.getByRole("heading", { name: "There is nothing here" })).toBeVisible();
  await visitor.goto(`/users/${name}`);
  await visitor.getByRole("link", { name: /My maps/ }).click();
  await expect(visitor.getByText("There are no public Datasheets in it.")).toBeVisible();

  await page.getByRole("button", { name: "Publish" }).click();
  await expect(page.getByRole("dialog")).toContainText("Everybody will see it");
  await page.getByRole("dialog").getByRole("button", { name: "Publish" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0); // it has a button with the same name
  await expect(page.getByRole("button", { name: "Make private" })).toBeVisible();
  await visitor.reload();
  await expect(visitor.getByRole("link", { name: /Otter Maps/ })).toBeVisible();
  await accessible(visitor);

  await page.getByRole("button", { name: "Make private" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Make private" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Publish" })).toBeVisible();
  await page.goto(`/users/${name}`);
  await expect(page.getByRole("link", { name: /^Otter Maps/ })).toBeVisible();
  await page.getByRole("button", { name: "View as visitor" }).click();
  await expect(page.getByText("There are no public Datasheets.")).toBeVisible();
  await expect(page.getByRole("link", { name: /My maps/ })).toBeVisible();

  await page.goto(address);
  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete the Datasheet" }).click();
  await expect(page.getByText("You have no Datasheets yet.")).toBeVisible();
});

test("without a key, extracting leads to the settings, and the account can be deleted", async ({ page }) => {
  const name = await register(page);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Extract" }).click();
  await accessible(page);
  await page.getByRole("link", { name: "Add your key" }).click();
  await expect(page.getByText("Coming soon")).toHaveCount(2);
  await accessible(page);

  await page.getByLabel("Name of the new key").fill("A script");
  await page.getByRole("button", { name: "Create the key" }).click();
  await expect(page.getByText(/^a4a_/)).toBeVisible();
  await page.reload();
  await expect(page.getByText("A script", { exact: false }).last()).toBeVisible();
  await expect(page.getByText(/^a4a_/)).toHaveCount(0); // never again

  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "There is nothing here" })).toBeVisible();
  await page.goto("/settings");
  await page.getByRole("button", { name: "Delete the account" }).click();
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page.getByRole("link", { name: "Log in" })).toBeVisible();
  await page.goto(`/users/${name}`);
  await expect(page.getByRole("heading", { name: "There is nothing here" })).toBeVisible();
});

test("a visitor starts an extraction in the first page and goes on after making an account", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Extract a new one" }).click();
  const address = page.getByRole("textbox", { name: "Pricing page of the API" });
  await address.fill("nothing");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toContainText("not a web address");
  await accessible(page);
  await address.fill("otter.example.com/pricing");
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("What you wrote is kept")).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("extraction-draft"))).toContain(
    "https://otter.example.com/pricing",
  );
  await page.getByRole("link", { name: "Create an account" }).click();
  await expect(page).toHaveURL(/register\?next=%2Fextract/);
});

test("the bar stays, and no extension can change the colour of its links", async ({ page }) => {
  await page.goto("/");
  const link = page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Collections" });
  // Some extensions put this in every page, before its own styles.
  await page.evaluate(() => {
    const style = document.createElement("style");
    style.textContent = "a { color: #000 }";
    document.head.prepend(style);
  });
  await expect(link).toHaveCSS("color", "rgb(255, 255, 255)");
  await page.mouse.wheel(0, 900);
  await expect(link).toBeInViewport();
  await expect(link).not.toHaveCSS("color", "rgb(255, 255, 255)");
  // Only the bar: what it covers a little while the page moves would count as too small.
  await accessible(page, "header");
});

test("the login does not send to another site", async ({ page }) => {
  await register(page);
  await page.context().clearCookies();
  for (const next of ["https://evil.example.com", "//evil.example.com", "/\\evil.example.com"]) {
    await page.goto(`/login?next=${encodeURIComponent(next)}`);
    await expect(page.getByRole("link", { name: "Create an account" })).toHaveAttribute("href", "/register");
  }
});

test("it works on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  for (const address of ["/", "/collections", "/login"]) {
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(
      0,
    );
  }
  await page.goto("/");
  await page.getByRole("button", { name: "Open the menu" }).click();
  await accessible(page);
  await page.getByRole("link", { name: "Collections", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Collections" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Open the menu" })).toBeVisible();
  await page.goto("/?q=pigeon");
  await page.getByRole("link", { name: /Pigeon Mail/ }).click();
  await expect(page.getByRole("slider")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});

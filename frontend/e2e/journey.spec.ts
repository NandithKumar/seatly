import { test, expect, Page } from "@playwright/test";

async function demo(page: Page, role = "attendee") {
  await page.goto("/");
  await page.getByRole("button", { name: "Demo " + role }).click();
  await expect(
    page.getByRole("heading", { name: "Explore events" }),
  ).toBeVisible();
}

test("registration, sign out and real login survive a reload", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Full name").fill("Tara Rose");
  await page.getByLabel("Email address").fill("tara@example.com");
  await page.getByLabel("Password", { exact: true }).fill("strong-passphrase");
  await page
    .locator("form")
    .getByRole("button", { name: "Create account" })
    .click();
  await page.getByLabel("Account menu").click();
  await page.getByText("Sign out").click();
  await page.getByLabel("Email address").fill("tara@example.com");
  await page.getByLabel("Password", { exact: true }).fill("strong-passphrase");
  await page.locator("form").getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByLabel("Account menu")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Account menu")).toBeVisible();
  await expect(page.getByText("Manage events")).toHaveCount(0);
});

test("filter, review a quote, reserve, download calendar event and cancel", async ({
  page,
}) => {
  await demo(page);
  await page.getByPlaceholder("Search events, venues...").fill("Echoes");
  const card = page.locator("article").filter({ hasText: "Echoes Live" });
  await expect(page.locator("article")).toHaveCount(1);
  await card.getByRole("button", { name: "Book", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Increase tickets").click();
  await expect(dialog).toContainText("₹1,598");
  await dialog.getByText("Confirm booking").click();
  await expect(dialog).toContainText("Booking confirmed");
  await dialog.getByText("View my bookings").click();
  await expect(
    page.getByRole("heading", { name: "My bookings" }),
  ).toBeVisible();
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    page.getByText("Add to calendar").click(),
  ]);
  expect(file.suggestedFilename()).toMatch(/\.ics$/);
  await page.getByRole("button", { name: "Cancel booking" }).click();
  await dialog.getByText("Yes, cancel").click();
  await expect(page.locator("article")).toContainText("Cancelled");
  await expect(
    page.getByRole("button", { name: "Cancel booking" }),
  ).toHaveCount(0);
  await page.getByRole("link", { name: "Discover" }).click();
  await expect(card).toContainText("18 seats left");
});

test("admin publishes, edits, releases seats and removes an event", async ({
  page,
}) => {
  await demo(page, "admin");
  await page.getByRole("link", { name: "Manage events" }).click();
  await page.getByRole("button", { name: "New event" }).click();
  const dialog = page.getByRole("dialog");
  for (const [label, value] of Object.entries({
    "Event code": "OPEN-MIC",
    "Event name": "Open Mic",
    Venue: "Cafe, Pune",
    Category: "Comedy",
    "Starts at": "2036-06-12T20:00",
    "Ticket price": "150",
    "Available seats": "0",
  })) {
    await dialog.getByLabel(label).fill(value);
  }
  await dialog.getByText("Create event").click();
  const row = page.locator("article").filter({ hasText: "OPEN-MIC" });
  await expect(row).toContainText("Open Mic");
  await row.getByLabel("Edit event").click();
  await dialog.getByLabel("Event name").fill("Friday Open Mic");
  await dialog.getByText("Save changes").click();
  await expect(row).toContainText("Friday Open Mic");
  await row.getByLabel("Add seats").click();
  await dialog.getByLabel("Seats to add").fill("50");
  await dialog.getByRole("button", { name: "Add seats" }).click();
  await expect(row).toContainText("50 available");
  await row.getByLabel("Delete event").click();
  await dialog.getByRole("button", { name: "Delete event" }).click();
  await expect(row).toHaveCount(0);
});

test("mobile filters, saved favourites, no results and sold-out state", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await demo(page);
  await page.getByRole("button", { name: "Theatre", exact: true }).click();
  const card = page
    .locator("article")
    .filter({ hasText: "The Last Monologue" });
  await expect(card.getByRole("button", { name: "Sold out" })).toBeDisabled();
  await card.getByLabel("Save The Last Monologue").click();
  await page.getByRole("button", { name: "Filters", exact: true }).click();
  await page.getByLabel("Saved only").check();
  await page.getByText("Apply filters").click();
  await expect(page.locator("article")).toHaveCount(1);
  await page.getByPlaceholder("Search events, venues...").fill("xyzxyz");
  await expect(page.getByText("No matching events")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).first().click();
  await expect(page.locator("article")).toHaveCount(12);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});

test("an open checkout disables at start time without another click", async ({
  page,
}) => {
  await page.clock.install();
  await demo(page);
  const event = page.locator("article").filter({ hasText: "Echoes Live" });
  const at = Date.parse(
    (await event.locator("time").getAttribute("datetime"))!,
  );
  await page.clock.setSystemTime(at - 1800);
  await event.getByRole("button", { name: "Book", exact: true }).click();
  const button = page.getByRole("button", { name: "Confirm booking" });
  await expect(button).toBeEnabled();
  await page.clock.fastForward(1900);
  await expect(button).toBeDisabled({ timeout: 1800 });
  await expect(page.getByRole("dialog")).toContainText("has started");
});

test("an organizer changing a price cannot silently change an open quote", async ({
  page,
  request,
}) => {
  await demo(page);
  const event = page.locator("article").filter({ hasText: "Prism Soundscape" });
  await event.getByRole("button", { name: "Book", exact: true }).click();
  const { access_token } = await (
    await request.post("/api/auth/login", {
      data: { email: "host@example.com", password: "Seatly-demo1" },
    })
  ).json();
  const headers = { Authorization: "Bearer " + access_token };
  const [show] = await (
    await request.get("/api/events/search?name=Prism", { headers })
  ).json();
  const edit = await request.put("/api/events/" + show.id, {
    headers,
    data: { ticket_price: show.ticket_price + 10 },
  });
  expect(edit.ok()).toBeTruthy();
  await page.getByText("Confirm booking").click();
  await expect(page.getByRole("alert")).toContainText("Ticket price changed");
  await page.getByLabel("Close dialog").click();
  await expect(event).toContainText("₹1,209");
});

test("admin can isolate the confirmed value of one event", async ({ page }) => {
  await demo(page, "admin");
  await page.getByRole("link", { name: "Manage events" }).click();
  await page.getByPlaceholder("Search events, venues...").fill("Echoes");
  const totals = page.getByLabel("Event totals");
  await expect(totals).toContainText("Upcoming events1");
  await expect(totals).toContainText("Seats available18");
  await expect(totals).toContainText("Booking value₹0");
});

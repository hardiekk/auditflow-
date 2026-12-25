import { expect, test } from "@playwright/test";

test("Stage 1 operational workflow: demo seed, global search, AI assistant, custody & timeline", async ({
  page,
}) => {
  const email = `stage1_${Date.now()}@example.com`;

  await page.goto("/register");
  await page.getByPlaceholder("Asha Verma").fill("Stage1 Operator");
  await page.getByPlaceholder("asha@globaltrade.in").fill(email);
  await page.getByPlaceholder("Minimum 8 characters").fill("StrongPass123!");
  await page.getByPlaceholder("Global Trade Logistics").fill("Stage1 Freight Ltd");
  await page.getByRole("button", { name: "Create Workspace" }).click();
  await page.waitForURL("**/dashboard", { timeout: 15_000 });

  // Load Demo Dataset from empty state
  await page.getByRole("button", { name: "Load Demo Dataset" }).first().click();
  await expect(page.getByText("DEMO-LOG-1001").first()).toBeVisible({ timeout: 15_000 });

  // Open AI Assistant drawer and verify natural greeting + grounded delayed shipment + follow-up
  await page.getByRole("button", { name: /AI Assistant/i }).click();
  const drawer = page.getByRole("complementary", { name: "AuditFlow AI Assistant" });
  await expect(drawer).toBeVisible();
  await drawer.getByLabel("Ask AI Assistant").fill("Hello");
  await drawer.getByRole("button", { name: "Send question" }).click();
  await expect(drawer.getByText(/OpenRouter|Deterministic|AI unavailable/i).first()).toBeVisible({
    timeout: 15_000,
  });

  await drawer.getByRole("button", { name: "Which shipments are delayed?" }).click();
  await expect(drawer.getByText(/Confirmed (records|Facts):|DEMO-LOG-1001/i).first()).toBeVisible({
    timeout: 20_000,
  });
  await page.getByRole("button", { name: "Close AI Assistant" }).click();

  // Global search
  await page.getByLabel("Global search").fill("DEMO-LOG-1001");
  await expect(page.getByText("Bharat Precision").first()).toBeVisible({ timeout: 10_000 });

  // Visit Custody & Timeline pages
  await page.goto("/custody");
  await expect(page.getByText("Chain-of-Custody Intelligence")).toBeVisible();
  await expect(page.getByText("DEMO-LOG-1001").first()).toBeVisible();

  await page.goto("/timeline");
  await expect(page.getByText("Delivery & Shipment Timeline")).toBeVisible();
  await expect(page.getByText("DEMO-LOG-1001").first()).toBeVisible();
});


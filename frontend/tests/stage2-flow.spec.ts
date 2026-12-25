import { expect, test } from "@playwright/test";

test("Stage 2 operational intelligence: Control Tower, Routing, Tracking, Fleet, Warehouses & Delays", async ({
  page,
}) => {
  const email = `stage2_${Date.now()}@example.com`;

  await page.goto("/register");
  await page.getByPlaceholder("Asha Verma").fill("Stage2 Operator");
  await page.getByPlaceholder("asha@globaltrade.in").fill(email);
  await page.getByPlaceholder("Minimum 8 characters").fill("StrongPass123!");
  await page.getByPlaceholder("Global Trade Logistics").fill("Stage2 Control Corp");
  await page.getByRole("button", { name: "Create Workspace" }).click();
  await page.waitForURL("**/dashboard", { timeout: 15_000 });

  await page.getByRole("button", { name: "Load Demo Dataset" }).first().click();
  await expect(page.getByText("DEMO-LOG-1001").first()).toBeVisible({ timeout: 15_000 });

  await page.goto("/control-tower");
  await expect(page.getByText("Logistics Control Tower")).toBeVisible();
  await expect(page.getByText("DEMO-LOG-1001").first()).toBeVisible();

  await page.goto("/routes");
  await expect(page.getByText("Route Planning & Optimization")).toBeVisible();
  await page.getByRole("button", { name: "Compare Optimal Routes" }).click();
  await expect(page.getByText(/Fastest Corridor/i).first()).toBeVisible({ timeout: 10_000 });

  await page.goto("/transport");
  await expect(page.getByText("Transport, Fleet & Subcontracting Transparency")).toBeVisible();
  await expect(page.getByText("MH-04-AF-9012")).toBeVisible();

  await page.goto("/warehouses");
  await expect(page.getByText("Warehouse Intelligence & Dock Operations")).toBeVisible();
  await expect(page.getByText("Mumbai JNPT Port Warehouse (Demo)").first()).toBeVisible();

  await page.goto("/delays");
  await expect(page.getByText("Dock-to-Delivery Delay Intelligence")).toBeVisible();
  await expect(page.getByText("Port customs inspection queue")).toBeVisible();
});


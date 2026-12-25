import { expect, test } from "@playwright/test";

test("Stages 3-5 end-to-end UI: Freight Audit, Expenses, Financial Closure, Risk, IoT, Workflows, Copilot, Collab, Sustainability, Twin & Integrations", async ({
  page,
}) => {
  test.setTimeout(90_000);
  const email = `master_e2e_${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByPlaceholder("Asha Verma").fill("Master Operator");
  await page.getByPlaceholder("asha@globaltrade.in").fill(email);
  await page.getByPlaceholder("Minimum 8 characters").fill("StrongPass123!");
  await page.getByPlaceholder("Global Trade Logistics").fill("Master Supply Chain Corp");
  await page.getByRole("button", { name: "Create Workspace" }).click();
  await page.waitForURL("**/dashboard", { timeout: 15_000 });

  // Seed demo shipment (DEMO-LOG-1001 etc.)
  await page.getByRole("button", { name: "Load Demo Dataset" }).first().click();
  await expect(page.getByText("DEMO-LOG-1001").first()).toBeVisible({ timeout: 15_000 });

  // Stage 3: Freight Audit, Expenses, Financial Closure
  await page.goto("/freight-audit");
  await expect(page.getByText("Freight Audit & Rate Cards")).toBeVisible();
  await page.getByPlaceholder("Rate card name (e.g. West Corridor Contract)").fill("West Corridor Contract");
  await page.getByPlaceholder("Code (e.g. RC-WEST-01)").fill("RC-WEST-01");
  await page.getByRole("button", { name: "Create Rate Card" }).click();
  await expect(page.getByText(/RC-WEST-01 \(v1\)/)).toBeVisible({ timeout: 10_000 });

  await page.goto("/expenses");
  await expect(page.getByText("Expense Leakage Intelligence")).toBeVisible();

  await page.goto("/financial-closure");
  await expect(page.getByText("Shipment-to-Cash Closure")).toBeVisible();
  await expect(page.getByRole("link", { name: "DEMO-LOG-1001" }).first()).toBeVisible({ timeout: 10_000 });

  // Stage 4: Risk, Cargo & IoT, Workflows & Agents, Dedicated Copilot Workspace
  await page.goto("/risk");
  await expect(page.getByText("Review Indicator Policy:")).toBeVisible();
  await expect(page.getByRole("link", { name: "DEMO-LOG-1001" }).first()).toBeVisible({ timeout: 10_000 });

  await page.goto("/cargo-monitoring");
  await expect(page.getByText("IoT, Cold-Chain & Cargo Monitoring")).toBeVisible();
  await page.getByPlaceholder("Sensor UID (e.g. SENS-COLD-01)").fill("SENS-COLD-01");
  await page.getByRole("button", { name: "Register Sensor" }).click();
  await expect(page.getByText("SENS-COLD-01").first()).toBeVisible({ timeout: 10_000 });

  await page.goto("/workflows");
  await expect(page.getByText("Workflows & Controlled AI Agents")).toBeVisible();

  await page.goto("/copilot");
  await expect(page.getByRole("heading", { name: "AI Copilot Workspace" })).toBeVisible();

  // Stage 5: Collaborative Freight, Sustainability, Integrations, Digital Twin
  await page.goto("/collaborative-freight");
  await expect(page.getByRole("heading", { name: "Collaborative Freight & Marketplace" })).toBeVisible();

  await page.goto("/sustainability");
  await expect(page.getByRole("heading", { name: "Sustainability & Reverse Logistics" })).toBeVisible();

  await page.goto("/integrations");
  await expect(
    page.getByRole("heading", { name: "Enterprise Integrations & Infrastructure Readiness" })
  ).toBeVisible();
  await expect(page.getByText("OpenRouter AI Gateway")).toBeVisible();
  await page.getByRole("button", { name: "Test Live Connection" }).first().click();
  await expect(page.getByText("LIVE").first()).toBeVisible({ timeout: 10_000 });

  // Digital Twin link from shipment detail
  await page.goto("/shipments");
  await page.getByText("DEMO-LOG-1001").first().click();
  await page.getByRole("link", { name: "Digital Twin" }).click();
  await expect(page.getByText(/Digital Shipment Twin/)).toBeVisible({ timeout: 10_000 });
});


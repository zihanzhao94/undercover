import { expect, test } from "@playwright/test";
import { decide } from "./api";

test("a decided claim shows its decision, payout, reason and section", async ({
  page,
  request,
}) => {
  const reason = "A crew problem delayed the flight home by 19 hours.";
  await decide(request, "CLM-1001", {
    decision: "approve",
    payout: 420,
    reason,
    section: 3,
  });
  await page.goto("/");
  await page.getByRole("button", { name: "CLM-1001" }).click();

  await expect(page.getByText(/My flight home from Rome/)).toBeVisible();
  await expect(page.getByText("Airport hotel, one night")).toBeVisible();
  await expect(
    page.getByText("Meridian Air cancellation notice"),
  ).toBeVisible();

  const decision = page.getByRole("region", { name: "Decision" });
  await expect(decision.getByText("Approved")).toBeVisible();
  await expect(decision.getByText("$420.00", { exact: true })).toBeVisible();
  await expect(decision.getByText(reason)).toBeVisible();
  await expect(decision.getByText("Section 3: Trip Delay")).toBeVisible();
  await expect(
    decision.getByText(/We pay when your carrier delays you/),
  ).toBeVisible();
});

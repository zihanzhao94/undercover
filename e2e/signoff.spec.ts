import { expect, test } from "@playwright/test";
import { decide } from "./api";

test("a payout over $1,000 is held until a handler signs off", async ({
  page,
  request,
}) => {
  await decide(request, "CLM-1010", {
    decision: "approve",
    payout: 1300,
    reason: "Emergency dental treatment, less the $50.00 deductible.",
    section: 7,
  });
  const refused = await request.post("/api/claims/CLM-1010/payment", {
    data: { amount: 1300 },
  });
  expect(refused.status()).toBe(409);
  expect(await refused.json()).toEqual({
    detail: "Payment of $1,300.00 needs a handler's sign-off",
  });

  await page.goto("/");
  await page.getByRole("button", { name: "CLM-1010" }).click();
  await expect(
    page.getByText(
      "The payment of $1,300.00 is held until a handler signs off.",
    ),
  ).toBeVisible();
  await page.getByLabel("Handler").selectOption({ label: "Dana Whitfield" });
  await page.getByRole("button", { name: "Sign off" }).click();
  await expect(page.getByText(/Signed off by Dana Whitfield/)).toBeVisible();
  await page.getByRole("button", { name: "Pay $1,300.00" }).click();
  await expect(page.getByText(/^Paid \$1,300\.00/)).toBeVisible();
});

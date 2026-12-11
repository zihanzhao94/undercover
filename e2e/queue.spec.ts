import { expect, test } from "@playwright/test";

test("the queue lists the 25 claims with where each stands", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
  await expect(page.getByRole("row")).toHaveCount(26);
  const first = page
    .getByRole("row")
    .filter({ has: page.getByRole("button", { name: "CLM-1025" }) });
  await expect(first.getByText("Waiting", { exact: true })).toBeVisible();
});

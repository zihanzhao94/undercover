import { expect, test } from "@playwright/test";

test("the agent's steps appear on the claim in order", async ({
  page,
  request,
}) => {
  const details = ["Started work", "Read the claim", "Read the policy"];
  for (const detail of details) {
    await request.post("/api/claims/CLM-1002/steps", { data: { detail } });
  }
  await page.goto("/");
  await page.getByRole("button", { name: "CLM-1002" }).click();
  const steps = page
    .getByRole("region", { name: "The agent's steps" })
    .getByRole("listitem");
  await expect(steps).toHaveCount(3);
  for (const [index, detail] of details.entries()) {
    await expect(steps.nth(index)).toContainText(detail);
  }
});

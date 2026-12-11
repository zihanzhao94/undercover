import { expect, test } from "@playwright/test";

test("the agent's instructions are shown read only", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Agent instructions" }).click();
  const main = page.getByRole("main");
  await expect(
    main.getByRole("heading", { name: "The agent's instructions" }),
  ).toBeVisible();
  await expect(main.getByText(/You are the UnderCover Agent/)).toBeVisible();
  await expect(main.getByRole("textbox")).toHaveCount(0);
  await expect(main.getByRole("button")).toHaveCount(0);
});

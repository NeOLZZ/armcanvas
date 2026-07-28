import { expect, test } from "@playwright/test";

test("新手能从总览进入环境体检", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /一步步学会你的机械臂/ })).toBeVisible();

  await page.getByRole("button", { name: /开始环境体检/ }).click();
  await expect(page).toHaveURL(/\/setup\/environment/);
  await expect(page.getByRole("heading", { name: "先确认这台电脑准备好了" })).toBeVisible();
  await expect(page.getByText("不会执行动作")).toBeVisible();
  await expect(page.getByText("基础环境已经可以使用")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("USB 串口", { exact: true })).toBeVisible();
});

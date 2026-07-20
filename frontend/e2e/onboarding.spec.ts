import { expect, test } from "@playwright/test";

test("新手能从总览进入只读环境体检", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /一步步学会你的机械臂/ })).toBeVisible();

  await page.getByRole("button", { name: /开始环境体检/ }).click();
  await expect(page).toHaveURL(/\/setup\/environment/);
  await expect(page.getByRole("heading", { name: "先确认这台电脑准备好了" })).toBeVisible();
  await expect(page.getByText("只读模式")).toBeVisible();
  await expect(page.getByText("基础环境已经可以使用")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("USB 串口", { exact: true })).toBeVisible();
});

test("Mock 长任务在页面刷新后继续并重新订阅", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "启动安全演示" }).click();
  await expect(page).toHaveURL(/\/tasks\?job=/);
  await expect(page.getByRole("heading", { name: "任务中心" })).toBeVisible();
  await expect(page.getByText("hardware_access = false", { exact: false })).toBeVisible();

  await page.reload();
  await expect(page.getByRole("heading", { name: "任务中心" })).toBeVisible();
  await expect(
    page.getByText("Mock 全流程已完成，没有访问真实硬件", { exact: true }),
  ).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("已完成").first()).toBeVisible();
});

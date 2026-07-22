import { expect, test } from "@playwright/test";

test("Phase 2 硬件向导在权限不足时保持安全锁定", async ({ page }) => {
  await page.goto("/setup/hardware");

  await expect(page.getByRole("heading", { name: /先确认供电/ })).toBeVisible();
  await expect(page.getByText("Leader · 5V", { exact: true })).toBeVisible();
  await expect(page.getByText("Follower · 5V", { exact: true })).toBeVisible();
  await expect(page.getByText("Standard 标准版", { exact: true })).toBeVisible();
  await expect(page.getByText("保存硬件配置不会打开串口", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: /保存并进入舵机初始化/ })).toBeDisabled();
});

test("校准页不会在没有硬件配置时暴露真实动作", async ({ page }) => {
  await page.goto("/setup/calibration");

  await expect(page.getByText("还没有硬件配置")).toBeVisible();
  await expect(page.getByRole("button", { name: "开始", exact: true })).toHaveCount(4);
  for (const button of await page.getByRole("button", { name: "开始", exact: true }).all()) {
    await expect(button).toBeDisabled();
  }
});

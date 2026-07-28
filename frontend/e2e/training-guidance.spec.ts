import { expect, test } from "@playwright/test";

test("没有质检数据时训练页解释阻塞原因", async ({ page }) => {
  await page.goto("/training");

  await expect(page.getByRole("heading", { name: /先跑通 ACT/ })).toBeVisible();
  await expect(page.getByText("还没有可训练数据")).toBeVisible();
  await expect(page.getByRole("button", { name: /保存配方并开始训练/ })).toBeDisabled();
});

test("没有模型时推理页引导先训练", async ({ page }) => {
  await page.goto("/inference");

  await expect(page.getByRole("heading", { name: /用训练好的模型驱动机械臂/ })).toBeVisible();
  await expect(page.getByText("还没有可用于推理的模型")).toBeVisible();
  await expect(page.getByRole("button", { name: /创建推理任务并进入最终确认/ })).toBeDisabled();
});

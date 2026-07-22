import { expect, test } from "@playwright/test";

test("没有硬件配置时采集向导不给新手暴露真实动作", async ({ page }) => {
  await page.goto("/capture");

  await expect(page.getByRole("heading", { name: /把一次示范/ })).toBeVisible();
  await expect(page.getByText("还没有硬件配置")).toBeVisible();
  await expect(page.getByRole("button", { name: /保存采集配方/ })).toBeDisabled();
  await expect(page.getByRole("button", { name: /开始新数据集采集/ })).toBeDisabled();
});

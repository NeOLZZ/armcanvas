import { expect, test } from "@playwright/test";

test("新手能在设置页理解平台、USB 与诊断包", async ({ page }) => {
  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "平台、存储和 USB 风险集中检查" })).toBeVisible();
  await expect(page.getByText("USB 带宽与 USBFS")).toBeVisible();
  await expect(page.getByRole("button", { name: "生成诊断包" })).toBeVisible();
});

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import App from "./App";
import { mockApiFetch } from "./test/fixtures";

function renderRoute(route: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[route]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("中文新手主路径", () => {
  it("在总览明确展示环境体检和真实硬件入口", async () => {
    vi.stubGlobal("fetch", mockApiFetch());
    renderRoute("/");

    expect(await screen.findByRole("heading", { name: /一步步学会你的机械臂/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /开始环境体检/ })).toBeVisible();
    expect(screen.getByRole("button", { name: "配置真实硬件" })).toBeVisible();
    expect(await screen.findByText("基础环境已就绪")).toBeVisible();
  });

  it("环境体检解释检查边界并给出中文修复建议", async () => {
    vi.stubGlobal("fetch", mockApiFetch());
    renderRoute("/setup/environment");

    expect(await screen.findByRole("heading", { name: "先确认这台电脑准备好了" })).toBeVisible();
    expect(screen.getByText("不会执行动作")).toBeVisible();
    expect(await screen.findByText("有 2 个串口当前不可读写")).toBeVisible();
    expect(screen.getByText("将当前用户加入 dialout 组，重新登录后再试")).toBeVisible();
    expect(screen.getByText("/dev/ttyACM0")).toBeVisible();
  });

  it("硬件设置先展示电压和物理安全确认", async () => {
    vi.stubGlobal("fetch", mockApiFetch());
    renderRoute("/setup/hardware");

    expect(await screen.findByRole("heading", { name: /先确认供电/ })).toBeVisible();
    expect(screen.getByText("Leader · 5V")).toBeVisible();
    expect(screen.getByText("Follower · 12V")).toBeVisible();
    expect(screen.getByText("SO-101 Pro")).toBeVisible();
    expect(await screen.findByText("当前用户不在 dialout 组")).toBeVisible();
    expect(screen.getByRole("button", { name: /保存并进入舵机初始化/ })).toBeDisabled();
  });

  it("侧栏只展示简洁的 ArmCanvas 品牌名", async () => {
    vi.stubGlobal("fetch", mockApiFetch());
    renderRoute("/");

    expect(await screen.findByLabelText("返回 ArmCanvas 总览")).toHaveTextContent("ArmCanvas");
    expect(screen.queryByText("机械臂学习工作台")).not.toBeInTheDocument();
  });

  it("没有硬件配置时校准页给出明确回退入口", async () => {
    vi.stubGlobal("fetch", mockApiFetch());
    renderRoute("/setup/calibration");

    expect(await screen.findByText("还没有硬件配置")).toBeVisible();
    expect(screen.getByRole("button", { name: /前往硬件设置/ })).toBeVisible();
  });

  it("没有硬件配置时采集页直接告诉新手先做什么", async () => {
    vi.stubGlobal("fetch", mockApiFetch());
    renderRoute("/capture");

    expect(await screen.findByRole("heading", { name: /把一次示范/ })).toBeVisible();
    expect(await screen.findByText("还没有硬件配置")).toBeVisible();
    expect(screen.getByRole("button", { name: /保存采集配方/ })).toBeDisabled();
  });
});

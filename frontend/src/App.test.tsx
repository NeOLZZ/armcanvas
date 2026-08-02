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

const savedProfile = {
  id: "profile-1",
  name: "实验室 SO-101",
  model: "so101" as const,
  kit_variant: "pro" as const,
  leader_port: "/dev/ttyACM1",
  follower_port: "/dev/ttyACM0",
  leader_serial_number: "leader-serial",
  follower_serial_number: "follower-serial",
  leader_voltage: 5 as const,
  follower_voltage: 12 as const,
  safety_confirmations: {
    workspace_clear: true,
    power_wiring_checked: true,
    voltage_checked: true,
    emergency_stop_ready: true,
  },
  created_at: "2026-07-28T12:00:00Z",
  updated_at: "2026-07-28T12:00:00Z",
  reused: false,
  equivalent_profile_ids: ["profile-1", "older-profile"],
};

function mockSavedHardwareFetch() {
  const fallback = mockApiFetch();
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    let body: object | undefined;
    if (url.endsWith("/hardware/profiles")) {
      body = { items: [savedProfile] };
    } else if (url.endsWith("/hardware/profiles/profile-1/preflight")) {
      body = {
        profile: savedProfile,
        resolved_ports: { leader: "/dev/ttyACM1", follower: "/dev/ttyACM0" },
        ready: true,
        hardware_writes_enabled: true,
        blockers: [],
        warnings: [],
      };
    } else if (url.endsWith("/hardware/profiles/profile-1/progress")) {
      body = {
        profile_id: savedProfile.id,
        checkpoints: [
          { operation: "setup_motors", role: "leader", completed: true, latest_job: null, calibration_file: null },
          { operation: "setup_motors", role: "follower", completed: false, latest_job: null, calibration_file: null },
          {
            operation: "calibrate",
            role: "leader",
            completed: true,
            latest_job: { state: "interrupted" },
            calibration_file: {
              role: "leader",
              saved_at: "2026-07-28T14:32:24Z",
              source_profile_id: "older-profile",
              checksum_sha256: "abc",
              recovered_from_equivalent_profile: true,
            },
          },
          { operation: "calibrate", role: "follower", completed: false, latest_job: null, calibration_file: null },
          { operation: "teleoperate", role: null, completed: false, latest_job: null, calibration_file: null },
        ],
      };
    }
    if (!body) return fallback(input);
    return new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });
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
    expect(screen.getByRole("button", { name: /保存或复用配置并继续/ })).toBeDisabled();
  });

  it("重启后优先提供已保存硬件配置入口", async () => {
    vi.stubGlobal("fetch", mockSavedHardwareFetch());
    renderRoute("/setup/hardware");

    expect(await screen.findByText("检测到已保存的硬件配置")).toBeVisible();
    expect(screen.getByText(/leader-serial/)).toBeVisible();
    expect(screen.getByRole("button", { name: /改名/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /继续使用/ })).toBeVisible();
  });

  it("失败的重新尝试不会覆盖有效校准提示", async () => {
    vi.stubGlobal("fetch", mockSavedHardwareFetch());
    renderRoute("/setup/calibration?profile=profile-1");

    expect(await screen.findByText("有效校准文件已保存")).toBeVisible();
    expect(screen.getByText(/程序重启后继续有效/)).toBeVisible();
    expect(screen.getByText(/最近一次重新尝试未完成/)).toBeVisible();
    expect(screen.queryByText(/标准校准/)).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /数值校准/ }).length).toBeGreaterThan(0);
  });

  it("侧栏只展示简洁的 ArmCanvas 品牌名", async () => {
    vi.stubGlobal("fetch", mockApiFetch());
    renderRoute("/");

    expect(await screen.findByLabelText("返回 ArmCanvas 总览")).toHaveTextContent("ArmCanvas");
    expect(screen.queryByText("机械臂学习工作台")).not.toBeInTheDocument();
    expect(screen.queryByText("任务中心")).not.toBeInTheDocument();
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

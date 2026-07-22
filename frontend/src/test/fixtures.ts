export const dashboardFixture = {
  phase: "phase_2",
  phase_title: "SO-101 硬件设置、校准与遥操作",
  safe_mode: true,
  stages: [
    { key: "environment", title: "环境体检", description: "确认运行环境", status: "available" },
    { key: "hardware", title: "硬件设置", description: "确认版本与电压", status: "current" },
  ],
  job_counts: {},
  recent_jobs: [],
};

export const reportFixture = {
  schema_version: 1,
  generated_at: "2026-07-20T16:00:00Z",
  system: { platform: "Linux", machine: "x86_64", python: "3.12.13" },
  paths: { data: "/tmp/data", cache: "/tmp/cache", config: "/tmp/config" },
  checks: [
    {
      code: "python.version",
      title: "Python 版本",
      status: "pass",
      summary: "当前 Python 3.12.13，满足要求",
      details: {},
      suggested_actions: [],
    },
    {
      code: "devices.serial_permissions",
      title: "串口权限",
      status: "warning",
      summary: "有 2 个串口当前不可读写",
      details: { inaccessible: ["/dev/ttyACM0", "/dev/ttyACM1"] },
      suggested_actions: ["将当前用户加入 dialout 组，重新登录后再试"],
    },
  ],
  devices: {
    serial: [
      {
        path: "/dev/ttyACM0",
        accessible: false,
        description: "USB Single Serial",
        hardware_id: "USB VID:PID=1A86:55D3",
        serial_number: "mock-serial",
      },
    ],
    cameras: [{ path: "/dev/video0", name: "USB Camera", accessible: true, stable_path: null }],
    camera_test: null,
  },
  lerobot_capabilities: null,
};

export function mockApiFetch() {
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    let body: object;
    if (url.endsWith("/health")) {
      body = { status: "ok", service: "armcanvas-api", version: "0.1.0" };
    } else if (url.endsWith("/dashboard")) {
      body = dashboardFixture;
    } else if (url.endsWith("/system/checks")) {
      body = reportFixture;
    } else if (url.endsWith("/system/info")) {
      body = {
        app_name: "ArmCanvas",
        app_version: "0.1.0",
        api_version: "v1",
        mode: "mock",
        hardware_writes_enabled: false,
        paths: { data: "/tmp/data", cache: "/tmp/cache", config: "/tmp/config", database: "test" },
        network: { bind_host: "127.0.0.1", local_only: true, allowed_origins: ["http://127.0.0.1:5173"], authentication_enabled: false },
      };
    } else if (url.endsWith("/hardware/serial")) {
      body = {
        items: reportFixture.devices.serial,
        permission_group: "dialout",
        current_user_has_permission: false,
      };
    } else if (url.endsWith("/hardware/profiles")) {
      body = { items: [] };
    } else {
      body = { items: [], total: 0 };
    }
    return new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });
}

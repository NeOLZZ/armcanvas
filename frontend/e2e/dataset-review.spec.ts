import { expect, test } from "@playwright/test";

test("新手能标记 episode 并理解派生与回放门槛", async ({ page }) => {
  const datasetId = "11111111-1111-4111-8111-111111111111";
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    let body: object = { items: [], total: 0 };
    if (url.pathname.endsWith("/health")) body = { status: "ok", service: "armcanvas-api", version: "0.1.0" };
    if (url.pathname.endsWith("/system/info")) body = { app_name: "ArmCanvas", app_version: "0.1.0", api_version: "v1", mode: "mock", hardware_writes_enabled: false, paths: { data: "/tmp", cache: "/tmp", config: "/tmp", database: "test" } };
    if (url.pathname.endsWith(`/datasets/${datasetId}`)) body = { schema_version: 1, id: datasetId, repo_id: "tester/pick-reviewed", root: "/tmp/dataset", task: "抓起方块", profile_id: "profile-1", recipe_id: "recipe-1", status: "ready", num_episodes: 1, num_frames: 90, size_bytes: 1024, created_at: "2026-07-22T00:00:00Z", updated_at: "2026-07-22T00:00:00Z", camera_bindings: [], last_session_planned_episodes: 1, last_session_saved_episodes: 1 };
    if (url.pathname.endsWith(`/datasets/${datasetId}/episodes`)) body = { dataset_id: datasetId, fps: 30, review_counts: { keep: 0, discard: 0, pending: 1 }, items: [{ episode_index: 0, length: 90, duration_s: 3, tasks: ["抓起方块"], label: "pending", note: "", video_streams: [] }] };
    if (url.pathname.endsWith(`/datasets/${datasetId}/episodes/0/timeline`)) body = { dataset_id: datasetId, episode_index: 0, fps: 30, total_frames: 90, sampled_frames: 2, state_names: ["shoulder_pan.pos"], action_names: ["shoulder_pan.pos"], samples: [{ t: 0, state: [0], action: [1] }, { t: 3, state: [10], action: [11] }] };
    if (url.pathname.endsWith(`/datasets/${datasetId}/schema`)) body = { dataset_id: datasetId, profile_id: "profile-1", compatible: true, checks: [{ code: "action.schema", title: "动作关节 schema", passed: true, summary: "六关节名称和顺序一致" }] };
    if (url.pathname.endsWith(`/datasets/${datasetId}/replay-preflight`)) body = { dataset_id: datasetId, profile_id: "profile-1", compatible: false, checks: [{ code: "calibration.follower", title: "Follower 校准记录", passed: false, summary: "尚无成功校准记录" }] };
    if (url.pathname.endsWith("/hardware/profiles")) body = { items: [{ id: "profile-1", name: "教学机械臂", model: "so101", kit_variant: "standard", leader_port: "/dev/ttyACM0", follower_port: "/dev/ttyACM1", leader_voltage: 5, follower_voltage: 5, safety_confirmations: { workspace_clear: true, power_wiring_checked: true, voltage_checked: true, emergency_stop_ready: true }, created_at: "2026-07-22T00:00:00Z", updated_at: "2026-07-22T00:00:00Z" }] };
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });

  await page.goto(`/datasets/${datasetId}/review`);

  await expect(page.getByRole("heading", { name: "逐段看懂数据，再决定是否用于训练" })).toBeVisible();
  await expect(page.getByText("这一段没有可播放的视频流")).toBeVisible();
  await expect(page.getByRole("button", { name: /标记保留/ })).toBeVisible();
  await expect(page.getByText("尚无成功校准记录")).toBeVisible();
  await expect(page.getByRole("button", { name: /进入起始姿态检查/ })).toBeDisabled();
});

# ArmCanvas 前端

纯中文、面向 LeRobot 新手的 React Web 应用。前端只调用版本化 ArmCanvas API，不接触
`lerobot-*` 命令，也不直接访问串口。相机预览由后端 MJPEG 端点提供。

页面覆盖硬件/供电、舵机初始化/校准、多相机、遥操作、采集、质检/回放、训练、模型、评估与平台诊断。真实动作的安全门在后端，不依赖隐藏前端按钮。

```bash
npm install
npm run dev
```

默认连接 `http://127.0.0.1:8000/api/v1`。如需更换后端地址，复制 `.env.example` 为
`.env.local` 后修改 `VITE_API_BASE_URL`。

常用检查：

```bash
npm run api:generate
npm run typecheck
npm run lint
npm run test
npm run test:e2e
```

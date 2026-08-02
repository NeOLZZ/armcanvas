import { Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "./components/AppShell";
import { DashboardPage } from "./pages/DashboardPage";
import { EnvironmentPage } from "./pages/EnvironmentPage";
import { HardwareSetupPage } from "./pages/HardwareSetupPage";
import { CalibrationPage } from "./pages/CalibrationPage";
import { MotorSetupSessionPage } from "./pages/MotorSetupSessionPage";
import { NumericCalibrationPage } from "./pages/NumericCalibrationPage";
import { CameraSetupPage } from "./pages/CameraSetupPage";
import { CapturePage } from "./pages/CapturePage";
import { CaptureSessionPage } from "./pages/CaptureSessionPage";
import { DatasetsPage } from "./pages/DatasetsPage";
import { DatasetReviewPage } from "./pages/DatasetReviewPage";
import { ReplaySessionPage } from "./pages/ReplaySessionPage";
import { TrainingPage } from "./pages/TrainingPage";
import { TrainingSessionPage } from "./pages/TrainingSessionPage";
import { ModelsPage } from "./pages/ModelsPage";
import { InferencePage } from "./pages/InferencePage";
import { InferenceSessionPage } from "./pages/InferenceSessionPage";
import { TeleoperationPage } from "./pages/TeleoperationPage";
import { TeleoperationSessionPage } from "./pages/TeleoperationSessionPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/setup" element={<Navigate to="/setup/environment" replace />} />
        <Route path="/setup/environment" element={<EnvironmentPage />} />
        <Route path="/setup/hardware" element={<HardwareSetupPage />} />
        <Route path="/setup/calibration" element={<CalibrationPage />} />
        <Route path="/setup/motors/session" element={<MotorSetupSessionPage />} />
        <Route path="/setup/calibration/numeric" element={<NumericCalibrationPage />} />
        <Route path="/setup/camera" element={<CameraSetupPage />} />
        <Route path="/operate" element={<TeleoperationPage />} />
        <Route path="/operate/session" element={<TeleoperationSessionPage />} />
        <Route path="/capture" element={<CapturePage />} />
        <Route path="/capture/session" element={<CaptureSessionPage />} />
        <Route path="/datasets" element={<DatasetsPage />} />
        <Route path="/datasets/:datasetId/review" element={<DatasetReviewPage />} />
        <Route path="/replay/session" element={<ReplaySessionPage />} />
        <Route path="/training" element={<TrainingPage />} />
        <Route path="/training/session" element={<TrainingSessionPage />} />
        <Route path="/models" element={<ModelsPage />} />
        <Route path="/inference" element={<InferencePage />} />
        <Route path="/inference/session" element={<InferenceSessionPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </AppShell>
  );
}

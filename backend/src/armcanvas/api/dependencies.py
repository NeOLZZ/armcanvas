from __future__ import annotations

from fastapi import Request

from armcanvas.cameras.preview import CameraPreviewService
from armcanvas.datasets.index import DatasetIndex
from armcanvas.datasets.inspection import DatasetInspectionService
from armcanvas.hardware.calibration_store import CalibrationStore
from armcanvas.inference.index import InferenceIndex
from armcanvas.jobs.runner import JobCoordinator
from armcanvas.persistence.camera_repository import CameraConfigRepository
from armcanvas.persistence.capture_repository import CaptureRecipeRepository
from armcanvas.persistence.hardware_repository import HardwareProfileRepository
from armcanvas.persistence.repository import JobRepository
from armcanvas.persistence.training_repository import TrainingRecipeRepository
from armcanvas.settings import Settings
from armcanvas.training.model_index import ModelIndex


def get_repository(request: Request) -> JobRepository:
    return request.app.state.repository


def get_coordinator(request: Request) -> JobCoordinator:
    return request.app.state.coordinator


def get_hardware_repository(request: Request) -> HardwareProfileRepository:
    return request.app.state.hardware_repository


def get_calibration_store(request: Request) -> CalibrationStore:
    return request.app.state.calibration_store


def get_camera_repository(request: Request) -> CameraConfigRepository:
    return request.app.state.camera_repository


def get_camera_preview(request: Request) -> CameraPreviewService:
    return request.app.state.camera_preview


def get_capture_repository(request: Request) -> CaptureRecipeRepository:
    return request.app.state.capture_repository


def get_dataset_index(request: Request) -> DatasetIndex:
    return request.app.state.dataset_index


def get_dataset_inspection(request: Request) -> DatasetInspectionService:
    return request.app.state.dataset_inspection


def get_training_repository(request: Request) -> TrainingRecipeRepository:
    return request.app.state.training_repository


def get_model_index(request: Request) -> ModelIndex:
    return request.app.state.model_index


def get_inference_index(request: Request) -> InferenceIndex:
    return request.app.state.inference_index


def get_settings(request: Request) -> Settings:
    return request.app.state.settings

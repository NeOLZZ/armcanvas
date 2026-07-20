from __future__ import annotations

from fastapi import Request

from armcanvas.jobs.runner import JobCoordinator
from armcanvas.persistence.hardware_repository import HardwareProfileRepository
from armcanvas.persistence.repository import JobRepository
from armcanvas.settings import Settings


def get_repository(request: Request) -> JobRepository:
    return request.app.state.repository


def get_coordinator(request: Request) -> JobCoordinator:
    return request.app.state.coordinator


def get_hardware_repository(request: Request) -> HardwareProfileRepository:
    return request.app.state.hardware_repository


def get_settings(request: Request) -> Settings:
    return request.app.state.settings

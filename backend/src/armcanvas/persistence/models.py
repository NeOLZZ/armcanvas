from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class JobModel(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kind: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(120))
    state: Mapped[str] = mapped_column(String(32), index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str] = mapped_column(Text)
    resource_keys_json: Mapped[str] = mapped_column(Text, default="[]")
    parameters_json: Mapped[str] = mapped_column(Text, default="{}")
    log_path: Mapped[str] = mapped_column(Text)
    event_sequence: Mapped[int] = mapped_column(Integer, default=0)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    error_code: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    events: Mapped[list[JobEventModel]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="JobEventModel.sequence",
    )


class JobEventModel(Base):
    __tablename__ = "job_events"
    __table_args__ = (UniqueConstraint("job_id", "sequence", name="uq_job_event_sequence"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(64))
    level: Mapped[str] = mapped_column(String(16), default="info")
    message: Mapped[str] = mapped_column(Text)
    progress: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    job: Mapped[JobModel] = relationship(back_populates="events")


class ResourceLockModel(Base):
    __tablename__ = "resource_locks"

    resource_key: Mapped[str] = mapped_column(String(200), primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class HardwareProfileModel(Base):
    __tablename__ = "hardware_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    model: Mapped[str] = mapped_column(String(32), index=True)
    kit_variant: Mapped[str] = mapped_column(String(16), index=True)
    leader_port: Mapped[str] = mapped_column(String(240))
    follower_port: Mapped[str] = mapped_column(String(240))
    leader_serial_number: Mapped[str | None] = mapped_column(String(240), nullable=True)
    follower_serial_number: Mapped[str | None] = mapped_column(String(240), nullable=True)
    leader_voltage: Mapped[int] = mapped_column(Integer)
    follower_voltage: Mapped[int] = mapped_column(Integer)
    safety_confirmations_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CameraConfigModel(Base):
    __tablename__ = "camera_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("hardware_profiles.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    backend: Mapped[str] = mapped_column(String(24), default="opencv")
    path: Mapped[str] = mapped_column(String(240))
    device_id: Mapped[str | None] = mapped_column(String(240), nullable=True)
    use_depth: Mapped[bool] = mapped_column(Boolean, default=False)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    fps: Mapped[int] = mapped_column(Integer)
    fourcc: Mapped[str | None] = mapped_column(String(4), nullable=True)
    rotation: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CaptureRecipeModel(Base):
    __tablename__ = "capture_recipes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("hardware_profiles.id", ondelete="CASCADE"), index=True
    )
    repo_id: Mapped[str] = mapped_column(String(200))
    task: Mapped[str] = mapped_column(Text)
    episode_count: Mapped[int] = mapped_column(Integer)
    episode_duration_s: Mapped[int] = mapped_column(Integer)
    reset_duration_s: Mapped[int] = mapped_column(Integer)
    fps: Mapped[int] = mapped_column(Integer)
    camera_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    push_to_hub: Mapped[bool] = mapped_column(Boolean, default=False)
    hub_private: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TrainingRecipeModel(Base):
    __tablename__ = "training_recipes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    dataset_id: Mapped[str] = mapped_column(String(36), index=True)
    policy_type: Mapped[str] = mapped_column(String(32), index=True)
    steps: Mapped[int] = mapped_column(Integer)
    batch_size: Mapped[int] = mapped_column(Integer)
    save_freq: Mapped[int] = mapped_column(Integer)
    log_freq: Mapped[int] = mapped_column(Integer)
    num_workers: Mapped[int] = mapped_column(Integer)
    device: Mapped[str] = mapped_column(String(16))
    use_amp: Mapped[bool] = mapped_column(Boolean, default=False)
    wandb_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    wandb_project: Mapped[str] = mapped_column(String(120), default="armcanvas")
    push_to_hub: Mapped[bool] = mapped_column(Boolean, default=False)
    model_repo_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pretrained_model: Mapped[str | None] = mapped_column(String(300), nullable=True)
    peft_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    peft_rank: Mapped[int] = mapped_column(Integer, default=16)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

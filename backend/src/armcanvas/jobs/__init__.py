"""可取消子进程任务。"""

from .process import ManagedSubprocess, TaskSnapshot

__all__ = ["ManagedSubprocess", "TaskSnapshot"]
from armcanvas.jobs.runner import JobCoordinator

__all__ = ["JobCoordinator"]

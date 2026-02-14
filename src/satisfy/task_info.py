from dataclasses import dataclass


@dataclass(frozen=True)
class TaskInfo:
    id: str
    duration: float
    resource_requirements: dict[str, float]
    dependencies: list[str]

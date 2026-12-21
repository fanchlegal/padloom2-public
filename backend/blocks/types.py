from dataclasses import dataclass, field


@dataclass
class BlockResult:
    handle: str = "default"


@dataclass
class ExecutionStep:
    node_id: str
    type: str
    handle: str | None = None
    error: str | None = None


@dataclass
class ExecutionLog:
    steps: list[ExecutionStep] = field(default_factory=list)
    context: dict = field(default_factory=dict)

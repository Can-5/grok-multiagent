"""Tool base classes and common types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any


class RiskLevel(Enum):
    """Tool risk classification for approval gating."""

    READ = "read"           # Salt okuma, yan etkisiz
    WRITE = "write"         # Yazma/oluşturma, geri alınabilir
    EXECUTE = "execute"     # Komut/işlem çalıştırma
    DESTRUCTIVE = "destructive"  # Geri alınamaz, tehlikeli (silme, format, kapatma)


@dataclass
class ToolResult:
    """Result of a tool execution."""

    success: bool
    data: Any = None
    error: str | None = None

    @classmethod
    def ok(cls, data: Any = None) -> "ToolResult":
        return cls(success=True, data=data)

    @classmethod
    def fail(cls, error: str) -> "ToolResult":
        return cls(success=False, error=error)


@dataclass
class ValidationResult:
    """Result of parameter validation."""

    valid: bool
    error: str | None = None

    @classmethod
    def ok(cls) -> "ValidationResult":
        return cls(valid=True)

    @classmethod
    def fail(cls, error: str) -> "ValidationResult":
        return cls(valid=False, error=error)


class Tool(ABC):
    """Abstract base class for all tools.

    Each tool represents a single capability that an agent can invoke.
    Tools declare their risk level which determines if user approval is required.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique tool identifier (snake_case)."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description in Turkish."""
        ...

    @property
    @abstractmethod
    def risk_level(self) -> RiskLevel:
        """Risk classification determining approval requirement."""
        ...

    @abstractmethod
    async def validate_params(self, params: dict) -> ValidationResult:
        """Validate input parameters before execution."""
        ...

    @abstractmethod
    async def execute(self, params: dict) -> ToolResult:
        """Execute the tool with validated parameters."""
        ...

    def requires_approval(self) -> bool:
        """Whether this tool requires explicit user approval before execution."""
        return self.risk_level == RiskLevel.DESTRUCTIVE

    async def __call__(self, params: dict) -> ToolResult:
        """Convenience: validate then execute."""
        validation = await self.validate_params(params)
        if not validation.valid:
            return ToolResult.fail(validation.error or "Geçersiz parametreler")
        return await self.execute(params)
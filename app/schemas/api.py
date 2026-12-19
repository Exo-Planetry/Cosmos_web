from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        return v.strip().lower()


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="Researcher", min_length=1, max_length=120)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Invalid email address")
        return cleaned


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        return v.strip().lower()


class PasswordResetConfirmRequest(BaseModel):
    password: str = Field(min_length=8, max_length=128)


class AnalysisRequest(BaseModel):
    target: Optional[str] = None
    user_id: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    time: Optional[List[float]] = None
    light_curve: Optional[List[float]] = None
    rv: Optional[List[float]] = None
    rv_time: Optional[List[float]] = None
    imaging: Optional[List[float]] = None
    atmosphere: Optional[Dict[str, float]] = None
    spectrum: Optional[List[float]] = None


class PipelineRequest(BaseModel):
    target: str = Field(default="Custom Candidate", min_length=1, max_length=160)
    method: str = Field(default="Transit", min_length=1, max_length=80)
    data: Dict[str, Any] = Field(default_factory=dict)


class AtmosphereRequest(BaseModel):
    composition: Dict[str, float] = Field(default_factory=dict)


class SimulationRequest(BaseModel):
    values: List[float] = Field(default_factory=list)
    time: Optional[List[float]] = None


class SaveTargetRequest(BaseModel):
    target_name: str = Field(min_length=1, max_length=160)
    planet_id: Optional[int] = None


class CompareRequest(BaseModel):
    targets: List[str] = Field(min_length=2, max_length=6)


class CommentRequest(BaseModel):
    target_name: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=5000)


class AlertRequest(BaseModel):
    target_name: str = Field(min_length=1, max_length=160)
    alert_type: str = Field(default="update", min_length=1, max_length=64)

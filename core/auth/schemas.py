import uuid
from typing import Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=10, max_length=256)
    full_name: Optional[str] = Field(default=None, max_length=255)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=10, max_length=256)


class CreateUserRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=10, max_length=256)
    full_name: Optional[str] = Field(default=None, max_length=255)
    role_name: str = Field(default="VIEWER", min_length=1, max_length=64)


class UpdateUserRoleRequest(BaseModel):
    role_name: str = Field(min_length=1, max_length=64)


class UpdateUserStatusRequest(BaseModel):
    is_active: bool


class UserSummary(BaseModel):
    id: uuid.UUID
    email: str
    full_name: Optional[str]
    role: str
    is_active: bool

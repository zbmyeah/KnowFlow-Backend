from typing import Any, Literal

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    username: str = Field(description="用户名")
    password: str = Field(description="密码")
    confirm_password: str = Field(description="二次确认密码")


class LoginRequest(BaseModel):
    username: str = Field(description="用户名")
    password: str = Field(description="密码")
    zhipu_api_key: str = Field(min_length=1, description="Zhipu AI API Key")

class LoginResponse(BaseModel):
    success: bool = Field(description="是否成功")
    message: str = Field(description="返回信息")


class AuthResponse(BaseModel):
    success: bool = Field(description="是否成功")
    message: str = Field(description="返回信息")

class LogoutResponse(BaseModel):
    success: bool = Field(description="是否成功")
    message: str = Field(description="返回信息")

class LogoutRequest(BaseModel):
    username: str = Field(description="用户名")

class LibraryResponse(BaseModel):
    success: bool = Field(description="是否成功")
    library: dict[str, Any] = Field(default_factory=dict, description="用户笔记库信息")


class SaveLibraryRequest(BaseModel):
    username: str = Field(description="用户名")
    library: dict[str, Any] = Field(default_factory=dict, description="用户笔记库信息")


class DeleteUserRequest(BaseModel):
    username: str = Field(description="用户名")

class UserProfileResponse(BaseModel):
    success: bool = Field(description="success")
    username: str = Field(description="username")
    registered_at: str = Field(description="registered_at")
    avatar_uri: str = Field(default="", description="avatar_uri")

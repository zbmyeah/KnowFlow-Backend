from fastapi import APIRouter, HTTPException
from app.agent import get_agent, _AGENT_CACHE

from app.schemas.auth import (
    AuthResponse,
    DeleteUserRequest,
    LibraryResponse,
    LoginRequest,
    RegisterRequest,
    SaveLibraryRequest,
    LogoutResponse,
    LogoutRequest
)
from app.schemas.auth import UserProfileResponse
from app.services.user_store import (
    create_user,
    delete_user,
    get_user_info,
    load_user_library,
    save_user_library,
    verify_user,
)
from app.services.user_store import get_user_profile

router = APIRouter()

# 用户注册
@router.post("/auth/register", response_model=AuthResponse)
def register(params: RegisterRequest):
    if params.password != params.confirm_password:
        raise HTTPException(status_code=400, detail="两次输入密码不一致")
    try:
        create_user(params.username, params.password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return AuthResponse(success=True, message="注册成功")

# 检验用户名和密码
@router.post("/auth/check-login", response_model=LogoutResponse)
def login(params: LoginRequest):
    try:
        if not params.zhipu_api_key.strip():
            raise HTTPException(status_code=400, detail="Zhipu AI API Key 不能为空")
        if not verify_user(params.username, params.password):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        return AuthResponse(success=True, message="登录成功")
    except Exception as e:
        print(f"[login] 登录失败-{e}")
        raise HTTPException(status_code=500, detail=f"登录失败-{e}")

# 注销用户
@router.post("/auth/delete-user", response_model=AuthResponse)
async def delete_current_user(params: DeleteUserRequest):
    print(f"[delete user] 准备注销用户{params.username}")
    try:
        get_user_info(params.username)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="用户不存在")
    await delete_user(params.username)
    return AuthResponse(success=True, message="注销成功")

# 获取用户笔记库信息
@router.get("/users/{username}/library", response_model=LibraryResponse)
def get_library(username: str):
    try:
        library = load_user_library(username)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="用户笔记库不存在")
    return LibraryResponse(success=True, library=library)

# 上传笔记库信息
@router.post("/users/library", response_model=AuthResponse)
def save_library(params: SaveLibraryRequest):
    try:
        save_user_library(params.username, params.library)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="用户不存在")
    return AuthResponse(success=True, message="保存成功")

# 获取用户主页信息
@router.get("/users/{username}/profile", response_model=UserProfileResponse)
def get_profile(username: str):
    try:
        profile = get_user_profile(username)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="user not found")
    return UserProfileResponse(
        success=True,
        username=profile["username"],
        registered_at=profile["registered_at"],
    )

from app.schemas.forgot_password import ForgotPasswordRequest, ForgotPasswordResponse

@router.post("/auth/forgot-password-check", response_model=ForgotPasswordResponse)
def forgot_password_check(params: ForgotPasswordRequest):
    has_notes = params.has_notes
    note_name = params.note_name
    try:
        library = load_user_library(username=params.username)
        notes = library["notes"]
        if len(notes) == 0 and not has_notes:
            print(f"[forgot password check] 验证通过：用户{params.username}的笔记库为空")
            return ForgotPasswordResponse(
                success=True,
                message=f"验证通过：用户{params.username}的笔记库为空"
            )
        elif any(note["title"] == note_name for note in notes):
            print(f"[forgot password check] 验证通过：用户{params.username}的存在名为'{note_name}'的笔记")
            return ForgotPasswordResponse(
                success=True,
                message=f"验证通过：用户{params.username}的存在名为{note_name}的笔记"
            )
        else:
            print(f"[forgot password check] 用户{params.username}验证不通过")
            return ForgotPasswordResponse(
                success=False,
                message=f"用户{params.username}验证不通过"
            )
    except Exception as e:
        print(f"[forgot password check] 验证失败-{e}")
        return ForgotPasswordResponse(
            success=False,
            message=f"用户{params.username}验证不通过，{e}"
        )

from app.schemas.reset_password import ResetPasswordRequest, ResetPasswordResponse
from app.services.user_store import reset_user_pwd
@router.post("/auth/reset-password", response_model=ResetPasswordResponse)
def reset_password(params: ResetPasswordRequest):
    username = params.username
    pwd = params.pwd
    print(f"[reset password] 准备为用户{username}重置密码")
    result = reset_user_pwd(username=username, password=pwd)
    if result:
        print(f"[reset password] 成功为用户{username}重置密码")
        return ResetPasswordResponse(
            success=True,
            message="成功充值密码"
        )
    else:
        print(f"[reset password] 为用户{username}重置密码失败")
        return ResetPasswordResponse(
            success=False,
            message="用户不存在"
        )


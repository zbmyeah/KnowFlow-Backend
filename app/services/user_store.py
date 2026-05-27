import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import ensure_chroma_databases_dir, ensure_users_dir, ensure_agent_memory_dir, ensure_polished_notes_dir, settings
from app.agent import get_agent, _AGENT_CACHE
from app.vectorstore import get_user_vectorstore, _VECTORSTORE_CACHE
from app.services.set_global_settings import set_global_settings
USER_INFO_FILE = "user_info.json"
LIBRARY_FILE = "library.json"
AVATAR_ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{1,510}[A-Za-z0-9])$")


def _sanitize_username(username: str) -> str:
    return re.sub(r"[^0-9A-Za-z._-]", "_", username.strip())


def _validate_username(username: str) -> str:
    raw_username = username.strip()
    if not USERNAME_PATTERN.fullmatch(raw_username):
        raise ValueError(
            "用户名格式不合法：需为3-512位，仅包含字母/数字/._-，且必须以字母或数字开头和结尾"
        )
    return raw_username


def _user_dir(username: str) -> Path:
    users_root = ensure_users_dir()
    return (users_root / _sanitize_username(username)).resolve()


def _chroma_dir(username: str) -> Path:
    chroma_root = ensure_chroma_databases_dir()
    return (chroma_root / _sanitize_username(username)).resolve()

def _agent_memory_dir(username: str) -> Path:
    agent_memory_root = ensure_agent_memory_dir()
    return (agent_memory_root / _sanitize_username(username)).resolve()

def _password_hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def create_user(username: str, password: str) -> dict[str, Any]:
    safe_username = _sanitize_username(_validate_username(username))
    if not safe_username:
        raise ValueError("用户名不能为空")
    user_dir = _user_dir(safe_username)
    if user_dir.exists():
        raise ValueError("用户名已存在")

    user_dir.mkdir(parents=True, exist_ok=False)
    user_chroma_dir = _chroma_dir(safe_username)
    user_chroma_dir.mkdir(parents=True, exist_ok=True)
    user_agent_memory_dir = _agent_memory_dir(safe_username)
    print(f"[create_user] Agent Memory Path {str(user_agent_memory_dir.resolve())}")
    user_agent_memory_dir.mkdir(parents=True, exist_ok=True)

    user_info = {
        "username": safe_username,
        "password_hash": _password_hash(password),
        "vectorstore_path": str(user_chroma_dir),
        "agent_memory_path": str(user_agent_memory_dir),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_json(user_dir / USER_INFO_FILE, user_info)

    default_library = {
        "chatMessages": [
            {
                "content": "欢迎使用 KnowFlow。你可以上传笔记、查看处理队列，并在问答页通过 RAG 检索知识点。",
                "createdAt": "",
                "id": "msg-system-1",
                "role": "system",
            }
        ],
        "folders": [
            {
                "createdAt": "",
                "id": "folder-root",
                "name": "全部笔记",
                "parentId": None,
            }
        ],
        "noteFilter": "all",
        "notes": [],
        "processingTasks": [],
        "selectedFolderId": None,
    }
    _write_json(user_dir / LIBRARY_FILE, default_library)
    return user_info

def reset_user_pwd(username: str, password: str) -> bool:
    user_dir = _user_dir(username)
    info_path = user_dir / USER_INFO_FILE
    # 不存在用户
    if not info_path.exists():
        return False
    
    info = _read_json(info_path)
    info["password_hash"] = _password_hash(password)
    _write_json(user_dir / USER_INFO_FILE, info)
    return True



def verify_user(username: str, password: str) -> bool:
    user_dir = _user_dir(username)
    info_path = user_dir / USER_INFO_FILE
    if not info_path.exists():
        return False
    info = _read_json(info_path)
    return info.get("password_hash") == _password_hash(password)


def get_user_info(username: str) -> dict[str, Any]:
    user_dir = _user_dir(username)
    info_path = user_dir / USER_INFO_FILE
    if not info_path.exists():
        raise FileNotFoundError("用户不存在")
    return _read_json(info_path)


def get_user_profile(username: str) -> dict[str, str]:
    user_dir = _user_dir(username)
    info_path = user_dir / USER_INFO_FILE
    if not info_path.exists():
        raise FileNotFoundError("user not found")
    info = _read_json(info_path)

    registered_at = info.get("created_at")
    if not registered_at:
        registered_at = datetime.fromtimestamp(
            info_path.stat().st_mtime, tz=timezone.utc
        ).isoformat()

    has_avatar = _avatar_ext(username) is not None
    return {
        "username": str(info.get("username") or _sanitize_username(username)),
        "registered_at": registered_at,
        "avatar_uri": f"/api/v1/users/{username}/avatar" if has_avatar else "",
    }


def _avatar_ext(username: str) -> str | None:
    """返回已存在头像的文件扩展名（含点），不存在则返回 None"""
    user_dir = _user_dir(username)
    for ext in AVATAR_ALLOWED_EXTENSIONS:
        avatar_path = user_dir / f"avatar{ext}"
        if avatar_path.exists():
            return ext
    return None

def get_avatar_path(username: str) -> Path | None:
    """返回已存在头像的文件路径，不存在则返回 None"""
    user_dir = _user_dir(username)
    if not user_dir.exists():
        return None
    ext = _avatar_ext(username)
    return user_dir / f"avatar{ext}" if ext else None

def save_avatar(username: str, file_bytes: bytes, extension: str) -> None:
    """保存用户头像，自动清理旧头像文件"""
    ext = extension.lower()
    if ext not in AVATAR_ALLOWED_EXTENSIONS:
        raise ValueError(f"不支持的头像格式: {ext}")
    user_dir = _user_dir(username)
    if not user_dir.exists():
        raise FileNotFoundError("用户不存在")
    # 删除旧头像
    old_ext = _avatar_ext(username)
    if old_ext and old_ext != ext:
        old_path = user_dir / f"avatar{old_ext}"
        old_path.unlink(missing_ok=True)
    avatar_path = user_dir / f"avatar{ext}"
    avatar_path.write_bytes(file_bytes)

def load_user_library(username: str) -> dict[str, Any]:
    user_dir = _user_dir(username)
    library_path = user_dir / LIBRARY_FILE
    if not library_path.exists():
        raise FileNotFoundError("用户笔记库不存在")
    return _read_json(library_path)


def save_user_library(username: str, library: dict[str, Any]) -> None:
    print(f"[save user library] 保存用户信息-{username}")
    user_dir = _user_dir(username)
    if not user_dir.exists():
        raise FileNotFoundError("用户不存在")
    _write_json(user_dir / LIBRARY_FILE, library)

from app.config import settings
async def delete_user(username: str) -> bool:
    set_global_settings(username=username)
    # 删除向量库
    try:
        vs = get_user_vectorstore(username=username)
        if hasattr(vs, "_client") and vs._client:
            print(f"[delete user] 断开向量数据库连接")
            vs._client.reset()
            vs._client.close()
            print(f"[delete user] vectorstore client成功reset & close")
        print(f"[delete user] 删除向量库字典对象")
        del _VECTORSTORE_CACHE[username]

        import gc
        gc.collect()
        import time
        time.sleep(0.5)
        

        user_chroma_dir = _chroma_dir(username)
        if user_chroma_dir.exists():
            print(f"[delete user] 即将删除向量库：{str(user_chroma_dir)}")
            shutil.rmtree(user_chroma_dir)
            print(f"[delete user] 成功删除向量库")
    except Exception as e:
        print(f"[delete user] 删除向量库失败-{str(e)}")

    # 删除agent memory
    try:
        agent = await get_agent(username=username)
        conn = agent.checkpointer.conn
        await conn.close()
        print(f"[delete user] 关闭Agent Memory数据库连接")
        del _AGENT_CACHE[username]
        print(f"[delete user] 删除Agent字典对象")

        import time
        time.sleep(0.1)
        import gc
        gc.collect()

        agent_memory_root = ensure_agent_memory_dir()
        agent_memory_dir = agent_memory_root / username
        if agent_memory_dir.exists():
            print(f"[delete user] 即将删除Memory：{str(agent_memory_dir)}")
            shutil.rmtree(agent_memory_dir)
            print(f"[delete user] 成功删除Memory")
    except Exception as e:
        print(f"[delete user] 删除agent memory失败-{str(e)}")
        return False
    
    try:
        # 删除用户信息目录
        user_dir = _user_dir(username)
        if user_dir.exists():
            print(f"[delete user] 即将删除用户目录：{str(user_dir)}")
            shutil.rmtree(user_dir)
            print(f"[delete user] 成功删除用户目录")
    except Exception as e:
        print(f"[delete user] 删除用户目录失败失败-{str(e)}")
        return False
    # 删除润色文档目录
    polished_notes_root = ensure_polished_notes_dir()
    polished_notes_dir = polished_notes_root / username
    if polished_notes_dir.exists():
        print(f"[delete user] 即将删除润色文档目录：{str(polished_notes_dir)}")
        shutil.rmtree(polished_notes_dir)
        print(f"[delete user] 成功删除润色文档目录")
    return True

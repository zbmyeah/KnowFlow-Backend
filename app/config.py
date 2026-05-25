from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal


@dataclass(frozen=False)
class Settings:
    app_name: str = "KnowFlow Backend"
    api_prefix: str = "/api/v1"
    upload_max_mb: int = 50
    temp_upload_dir: str = "tmp_uploads"
    polished_notes_dir: str = 'polished_notes'
    vectorstore_dir: str = "chroma_db"
    users_dir: str = "users"
    chroma_databases_dir: str = "chroma_databases"
    agent_memory_dir: str = "agent_memory"
    collection_name: str = "chroma"

    username: str = ''
    provider: Literal["cloud", "ollama"] = "cloud"
    zhipu_api_key: str = ''
    cloud_api_key: str = ''
    cloud_base_url: str = ''
    cloud_model: str = ''
    ollama_endpoint: str = ''
    ollama_model: str = ''
    assistant_role: str = ''
    conversation_style: str = ''



settings = Settings()

# 存储临时文件：原始文件转换为的pdf/md、图片（增强前/后）
def ensure_temp_dir(task_id: str) -> Path:
    path = Path(settings.temp_upload_dir).resolve() / task_id
    path.mkdir(parents=True, exist_ok=True)
    return path

# 存储润色后md文件
def ensure_polished_notes_dir() -> Path:
    path = Path(settings.polished_notes_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_vectorstore_dir() -> Path:
    path = Path(settings.vectorstore_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_users_dir() -> Path:
    path = Path(settings.users_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_chroma_databases_dir() -> Path:
    path = Path(settings.chroma_databases_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path

def ensure_agent_memory_dir() -> Path:
    path = Path(settings.agent_memory_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


# Ollama 模型原生上下文长度映射表。Ollama 在 CPU-only 环境下默认仅分配 4096，
# 必须通过 num_ctx 显式传递才能充分利用模型的完整上下文窗口。
_OLLAMA_N_CTX_MAP: dict[str, int] = {
    "qwen2.5:7b": 131072,
    "qwen2.5:3b-instruct-q4_K_M": 32768,
}


def get_ollama_num_ctx(model: str | None = None) -> int:
    """返回指定 Ollama 模型应使用的 num_ctx，未收录的模型默认 32768。"""
    model = model or settings.ollama_model
    return _OLLAMA_N_CTX_MAP.get(model, 32768)
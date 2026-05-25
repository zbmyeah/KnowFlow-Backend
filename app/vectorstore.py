import re
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.embeddings import ZhipuAIEmbeddings
from chromadb import PersistentClient
from app.config import ensure_chroma_databases_dir, settings

_VECTORSTORE_CACHE: dict[str, Chroma] = {}

def _build_vectorstore(username: str) -> Chroma:
    from app.services.set_global_settings import set_global_settings
    set_global_settings(username=username)

    print(f"[创建向量库] 为用户{username}初始化向量库...")
    
    chroma_root = ensure_chroma_databases_dir() # 路径backend/chroma_databases
    user_chroma_dir: Path = (chroma_root / username).resolve()  # 路径backend/chroma_databases/{username}
    user_chroma_dir.mkdir(parents=True, exist_ok=True)

    embedding = ZhipuAIEmbeddings(model="embedding-3", api_key=settings.zhipu_api_key)

    from chromadb.config import Settings
    client = PersistentClient(
        path=user_chroma_dir,
        settings=Settings(allow_reset=True)
    )
    return Chroma(
        embedding_function=embedding,
        collection_metadata={"hnsw:space": "cosine"},
        client=client
    )


def get_user_vectorstore(username: str) -> Chroma:
    if username not in _VECTORSTORE_CACHE:
        _VECTORSTORE_CACHE[username] = _build_vectorstore(username)
    return _VECTORSTORE_CACHE[username]




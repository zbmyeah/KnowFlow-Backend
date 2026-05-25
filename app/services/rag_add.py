import time
from typing import Any

from app.vectorstore import get_user_vectorstore


def rag_add(
    username: str,
    note_id: str,
    title: str,
    chunks: list[str],
):
    """
    向全局 vectorstore 新增文档分块向量。

    Args:
        note_id: 原始笔记唯一标识。
        title: 笔记标题。
        chunks: 已分块文本列表。
    """    
    print(f"[更新向量库] ═══════════════════════════════════")
    print(f"[更新向量库] 笔记: {title}")
    print(f"[更新向量库] noteID: {note_id}")
    vectorstore = get_user_vectorstore(username=username)
    kb_size = len(vectorstore.get()['ids'])
    print(f"[更新向量库] 当前知识库大小: {kb_size} 条")

    start = time.time()

    # 构建所有chunk的元数据
    metadatas: list[dict[str, Any]] = []
    for idx, chunk in enumerate(chunks):
        chunk_preview = chunk[:50].replace('\n', ' ')
        print(f"[更新向量库] chunk部分内容 {idx+1}/{len(chunks)}: {chunk_preview}...")
        metadata: dict[str, Any] = {
            "note_id": note_id,
            "title": title,
            "source_type": "original",
            "chunk_index": idx,
        }
        
        metadatas.append(metadata)
    # 构建所有chunk的id
    ids = [f"{note_id}:{idx}" for idx in range(len(chunks))]

    BATCH_SIZE = 16

    if len(chunks) < BATCH_SIZE:
        print(f"[更新向量库] 同时嵌入")
        print(f"[更新向量库] 🔄 正在嵌入 {len(chunks)} 个分块...")
        vectorstore.add_texts(texts=chunks, metadatas=metadatas, ids=ids)
        elapsed = time.time() - start
        
    else:
        print(f"[更新向量库] 超过智谱AI最大嵌入数目，分批次嵌入")
        for i in range(0, len(chunks), BATCH_SIZE):
            chunk_batch = chunks[i: i + BATCH_SIZE]
            metadata_batch = metadatas[i: i + BATCH_SIZE]
            id_batch = ids[i: i + BATCH_SIZE]
            print(f"[更新向量库] 🔄 正在嵌入第{i}到{i+BATCH_SIZE}，一共{len(chunk_batch)} 个分块...")
            vectorstore.add_texts(texts=chunk_batch, metadatas=metadata_batch, ids=id_batch)
        elapsed = time.time() - start
    print(f"[更新向量库] ✅ 向量化完成")
    print(f"[更新向量库] 更新后知识库大小: {len(vectorstore.get()['ids'])} 条")
    print(f"[更新向量库] ⏱️ 耗时: {elapsed:.1f}s")
    print(f"[更新向量库] ═══════════════════════════════════")
    
        



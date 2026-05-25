from app.vectorstore import get_user_vectorstore


def rag_delete(
    username: str,
    note_id_list: list[str],
    zhipu_api_key: str | None = None,
) -> int:
    """
    从全局 vectorstore 删除指定 note_id 对应的全部向量。

    Returns:
        实际删除的向量条数。
    """
    print(f"[rag delete] 准备删除{username}的笔记库笔记ids：{note_id_list}")
    if not note_id_list:
        return 0

    vectorstore = get_user_vectorstore(username=username)
    print(f"[rag delete] 删除前，向量库大小：{len(vectorstore.get()['ids'])}")
    
    deleted_count = 0
    for note_id in note_id_list:
        result = vectorstore.get(where={"note_id": note_id}, include=[])
        ids = result.get("ids") or []
        if not ids:
            continue
        vectorstore.delete(ids=ids)
        print(f"[rag delete] 成功删除笔记id:{note_id}")
        deleted_count += len(ids)
    print(f"[rag delete] 删除后，向量库大小：{len(vectorstore.get()['ids'])}")
    return deleted_count

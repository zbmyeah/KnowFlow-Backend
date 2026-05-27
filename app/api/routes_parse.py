import asyncio
import base64
from pathlib import Path
import re
from urllib.parse import quote, unquote
from uuid import uuid4
import time
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from app.config import ensure_temp_dir, settings, ensure_agent_memory_dir, ensure_polished_notes_dir
from app.agent import get_agent
from app.services.set_global_settings import set_global_settings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.schemas.parse import ImageMeta
from app.schemas.generate_docx import (
    PipelineRequest, PipelineResponse, CheckDocxResponse,
    CancelPipelineRequest, CancelPipelineResponse,
)
from app.schemas.update_vectorstore import DeleteVectorStoreRequest, DeleteVectorStoreResponse
from app.schemas.clear_chat_history import ClearChatHistoryRequest, ClearChatHistoryResponse
from app.schemas.delete_polished_docx_file import DeletePolishedDocxFileRequest, DeletePolishedDocxFileResponse

from app.services.rag_add import rag_add
from app.services.rag_delete import rag_delete
router = APIRouter()
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# 跟踪正在运行的后台管道任务，用于取消
_pipeline_tasks: dict[str, asyncio.Task] = {}
# 跟踪正在运行的后台任务进度，用于反馈给前端展示
_pipeline_progresses: dict[str, str] = {}
# 跟踪正在运行后台管道任务的报错信息，用于返回给前端
_pipeline_errors: dict[str, Exception] = {}

def _contains_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def _try_fix_mojibake(filename: str) -> str:
    """
    Some clients send UTF-8 bytes that are decoded as latin1 by multipart parser.
    This attempts to recover that case.
    """
    try:
        recovered = filename.encode("latin1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return filename

    # Prefer recovered name when it clearly looks better for Chinese filenames.
    if _contains_cjk(recovered) and not _contains_cjk(filename):
        return recovered
    return recovered if recovered != filename else filename


def _try_url_decode_filename(filename: str) -> str:
    """
    Decode URL-encoded filenames like '%E7%9F%A5%E8%AF%86%E7%82%B9.docx'.
    Loop twice to tolerate double-encoding.
    """
    decoded = filename
    for _ in range(2):
        next_decoded = unquote(decoded)
        if next_decoded == decoded:
            break
        decoded = next_decoded
    return decoded


def _sanitize_filename(raw_name: str) -> str:
    # 1) strip any path fragments first
    name = Path(raw_name).name
    # 2) decode URL-encoded filename (e.g. %E7%9F...)
    name = _try_url_decode_filename(name)
    # 3) try mojibake recovery
    name = _try_fix_mojibake(name)
    # 4) remove Windows-illegal chars and control chars
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    # 5) avoid edge cases: trailing dots/spaces and empty names
    name = name.strip(" .")
    if not name:
        name = f"upload_{uuid4().hex}"
    return name


def _build_unique_target_path(temp_dir: Path, filename: str) -> Path:
    candidate = temp_dir / filename
    if not candidate.exists():
        return candidate

    stem = Path(filename).stem or f"upload_{uuid4().hex}"
    suffix = Path(filename).suffix
    for idx in range(1, 10000):
        next_candidate = temp_dir / f"{stem}_{idx}{suffix}"
        if not next_candidate.exists():
            return next_candidate

    return temp_dir / f"{stem}_{uuid4().hex}{suffix}"

from app.services.set_global_settings import set_global_settings
async def _run_full_pipeline(
    username: str,
    filename: str,
    note_id: str,
    task_id: str,
    title: str,
    file_bytes: bytes,
    pipeline_key: str = "",
):
    """后台执行完整流程：解析 -> 增强 -> 润色 -> 合成。"""
    print(f"[pipeline] ═══════════════════════════════════")
    print(f"[pipeline] 后台管道启动")
    print(f"[pipeline] 用户: {username}  文件: {filename}")            

    set_global_settings(username=username)
    t0 = time.time()
    temp_dir = ensure_temp_dir(task_id=task_id)
    stem = Path(filename).stem
    # 将笔记字节流写入临时目录用于后续处理
    docx_path = _build_unique_target_path(temp_dir, filename) # backend/tmp_uploads/{task_id}/{filename}.docx
    docx_path.write_bytes(file_bytes)

    # 用于取消时清理
    output_filename = f"{stem}_polished.docx"
    polished_notes_root = ensure_polished_notes_dir()
    user_dir = polished_notes_root / username
    user_dir.mkdir(parents=True, exist_ok=True)

    def _cleanup_partial():
        """取消时清理已生成的中间文件"""
        try:
            md_path = user_dir / f"{stem}_polished.md"
            if md_path.exists(): # /backend/polished_notes/{username}/{filename}_polished.md
                md_path.unlink()
            docx_path_out = user_dir / output_filename
            if docx_path_out.exists(): # /backend/polished_notes/{username}/{filename}_polished.docx
                docx_path_out.unlink()
            print(f"[pipeline] 已清理部分产物: {user_dir}")
        except Exception as e:
            print(f"[pipeline] 清理失败: {e}")

    try:
        # 1) 解析
        from app.services.docling_parser import parse_with_docling
        _pipeline_progresses[task_id] = 'extracting'
        parse_result = parse_with_docling(
            uploaded_dir=temp_dir,
            uploaded_path=docx_path,
            original_filename=filename,
        )
        markdown = f"# {stem}\n\n{parse_result.markdown}"
        images = parse_result.images
        import asyncio
        await asyncio.sleep(0.1)
        
        # 2) 更新向量库        
        print(f"[pipeline] 🔄 正在分块 (chunk_size=8000, overlap=200)...")
        _pipeline_progresses[task_id] = 'embedding'
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=200
        )
        chunks = splitter.split_text(markdown)
        print(f"[pipeline] 分块完成: {len(chunks)} 个")
        try:
            rag_add(username=username, note_id=note_id, chunks=chunks, title=title)
        except Exception as e:
            print(f"[更新向量库] ❌ 嵌入失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"嵌入失败-{str(e)}")
        await asyncio.sleep(0.1)

        # 3) 增强图片
        _pipeline_progresses[task_id] = 'enhancing_images'
        enhanced_dir = temp_dir / "enhanced_images"
        enhanced_dir.mkdir(parents=True, exist_ok=True)
        enhanced_images: list[ImageMeta] = []
        for img in images:
            input_path = img.path
            output_path = str(enhanced_dir / Path(img.path).name)
            from app.services.image_enhance import enhance_images
            if enhance_images(input_path=input_path, output_path=output_path):
                enhanced_images.append(ImageMeta(
                    image_id=img.image_id,
                    path=output_path,
                    dirname=str(enhanced_dir),
                ))
        await asyncio.sleep(0.1)

        # 4) 润色
        _pipeline_progresses[task_id] = 'polishing_text'
        if settings.provider == "cloud":
            from app.services.polish import polish_with_cloud
            polished_markdown = await polish_with_cloud(
                content=markdown,
                api_key=settings.cloud_api_key,
                base_url=settings.cloud_base_url,
                cloud_model=settings.cloud_model,
            )
        else:
            from app.services.polish import polish_with_ollama
            polished_markdown = await polish_with_ollama(
                content=markdown,
                ollama_model=settings.ollama_model,
            )
        await asyncio.sleep(0.1)
        # 持久化润色后的 markdown，供客户端预览
        polished_md_path = user_dir / f"{stem}_polished.md"
        polished_md_path.write_text(polished_markdown, encoding="utf-8")
        print(f"[pipeline] 润色 markdown 已保存: {polished_md_path}")

        # 5) 合成 DOCX
        # 路径backend/polished_notes/{username}/{filename}_polished.docx
        _pipeline_progresses[task_id] = 'composing_docx'
        output_path = user_dir / output_filename
        from app.services.generate_docx import markdown_to_docx
        markdown_to_docx(
            md_content=polished_markdown,
            images=enhanced_images,
            output_path=str(output_path),
        )
        await asyncio.sleep(0.5)
        elapsed = time.time() - t0
        print(f"[pipeline] 流水线全部完成 -> {output_path}")
        print(f"[pipeline] 总耗时: {elapsed:.1f}s")
        print(f"[pipeline] ═══════════════════════════════════")

    except asyncio.CancelledError:
        elapsed = time.time() - t0
        print(f"[pipeline] ⚠️ 任务被取消 ({elapsed:.1f}s)")
        _cleanup_partial()
        # 不重新抛出，静默退出

    except Exception as e:
        elapsed = time.time() - t0
        print(f"[pipeline] 失败 ({elapsed:.1f}s): {str(e)}")
        import traceback
        traceback.print_exc()
        _pipeline_errors[task_id] = e

    finally:
        if pipeline_key:
            _pipeline_tasks.pop(pipeline_key, None)
            _pipeline_progresses.pop(pipeline_key, None)
        print(f"[pipeline] 清理任务{task_id}对应的临时目录-{str(temp_dir)}")
        import shutil
        shutil.rmtree(temp_dir)


@router.post("/pipeline", response_model=PipelineResponse)
async def start_pipeline(body: PipelineRequest):
    print(f"[pipeline] 收到流水线请求: 用户名-{body.username} 笔记名-{body.filename} 任务id-{body.task_id}")

    decoded = base64.b64decode(body.content_base64)

    stem = Path(body.filename).stem
    output_filename = f"{stem}_polished.docx"

    task = asyncio.create_task(
        _run_full_pipeline(
            username=body.username,
            filename=body.filename,
            note_id=body.note_id,
            task_id=body.task_id,
            title=body.title,
            file_bytes=decoded,
            pipeline_key=body.task_id,
        )
    )

    _pipeline_tasks[body.task_id] = task

    print(f"[pipeline] 后台任务已启动，最终文件: {output_filename}")
    return PipelineResponse(accepted=True, output_filename=output_filename)


@router.post("/cancel-pipeline", response_model=CancelPipelineResponse)
def cancel_pipeline(body: CancelPipelineRequest):
    """取消正在运行的后台管道任务。"""
    key = body.task_id
    task = _pipeline_tasks.get(key)
    if not task:
        print(f"[Pipeline-Cancel] 未找到运行中的pipeline: {key}")
        return CancelPipelineResponse(success=False, message="未找到运行中的管道任务")
    task.cancel()
    _pipeline_tasks.pop(key, None)
    _pipeline_progresses.pop(key, None)
    err = _pipeline_errors.pop(key, None)
    if err:
        print(f"[Pipeline-Cancel] 清理任务{key}的运行异常：{str(err)}")
    print(f"[Pipeline-Cancel] ✅ 已取消管道: {key}")
    return CancelPipelineResponse(success=True, message="管道任务已取消")


@router.get("/check-docx/{username}/{filename}/{task_id}", response_model=CheckDocxResponse)
def check_docx(username: str, filename: str, task_id: str):
    """轮询 DOCX 是否已生成（供客户端 APP 退出后恢复使用）。"""
    print(f"[Check-DOCX] 检查用户'{username}'的文件'{filename}'是否润色完成——taskID:{task_id}")
    try:
        safe_filename = _sanitize_filename(filename)
        polished_notes_root = ensure_polished_notes_dir()
        file_path = polished_notes_root / username / safe_filename

        err = _pipeline_errors.get(task_id, None)
        if err:
            print(f"[Check-DOCX] {task_id}运行异常：{str(err)}")
            _pipeline_errors.pop(task_id)
            print(f"[Check-DOCX] 清理任务{task_id}的运行异常：{str(err)}")
            return CheckDocxResponse(
                exists=False,
                error_message='Pipeline:' + str(err)
            )

        if file_path.exists():
            download_url = f"api/v1/download/{quote(username)}/{quote(safe_filename)}"
            # 读取对应的润色 markdown
            stem = Path(safe_filename).stem
            md_path = polished_notes_root / username / f"{stem}.md"
            polished_markdown = None
            if md_path.exists():
                polished_markdown = md_path.read_text(encoding="utf-8")
                print(f"[Check-DOCX] 已存在: {file_path.name}, markdown: {len(polished_markdown)} 字符")
            else:
                print(f"[Check-DOCX] 已存在: {file_path.name}, markdown不存在")
            return CheckDocxResponse(
                exists=True,
                download_url=download_url,
                filename=safe_filename,
                polished_markdown=polished_markdown,
            )
        print(f"[Check-DOCX] 任务{task_id}尚未完成，当前进度：{_pipeline_progresses[task_id]}")
        return CheckDocxResponse(
            exists=False,
            progress=_pipeline_progresses[task_id]
        )
    except Exception as e:
        return CheckDocxResponse(
            exists=False,
            error_message='Pipeline: 轮询失败' + str(e)
        )


@router.get("/download/{username}/{filename}")
def download_by_filename(username: str, filename: str):
    safe_filename = _sanitize_filename(filename)
    polished_notes_root = ensure_polished_notes_dir()
    polished_notes_dir = polished_notes_root / username
    file_path = polished_notes_dir / safe_filename
    if not file_path.exists():
        print(f"[下载] ❌ 文件不存在: {safe_filename}")
        raise HTTPException(status_code=404, detail="文件不存在！")
    try:
        print(f"[下载] 📥 下载文件: {safe_filename} ({username})")
        return FileResponse(
            path=str(file_path),
            filename=safe_filename,
            media_type=DOCX_MIME,
            headers={
                "Content-Disposition": f"attachment; filename={quote(safe_filename)}; filename*=UTF-8''{quote(safe_filename)}"
            }
        )
    except Exception as e:
        print(f"[下载] ❌ 下载失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/delete-vectorstore", response_model=DeleteVectorStoreResponse)
async def delete_vectorstore(params: DeleteVectorStoreRequest):
    username = params.username.strip()
    set_global_settings(username=username)
    note_ids = params.note_ids
    
    print(f"[向量库API] ═══════════════════════════════════")
    print(f"[向量库API] 👤 用户: {username}")
    print(f"[向量库API] 🆔 待删除 IDs: {note_ids}")
    
    if not username:
        raise HTTPException(status_code=400, detail="[delete vectorstore] username不能为空")
    try:
        deleted_chunks = rag_delete(username=username, note_id_list=note_ids)
        print(f"[向量库API] ✅ 删除成功: {deleted_chunks} 条")
        print(f"[向量库API] ═══════════════════════════════════")
    except Exception as e:
        print(f"[向量库API] ❌ 删除失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除向量失败：{e}")
    return DeleteVectorStoreResponse(
        success=True,
        deleted_count=deleted_chunks,
        message="成功删除"
    )

from typing import List
import json
from app.agent import get_agent, retrieved_note_ids
from fastapi.responses import StreamingResponse
from fastapi import Query, Request
from langchain_core.messages import AIMessageChunk

@router.get("/stream-answer")
async def answer_in_streaming_mode(
    request: Request,
    question: str = Query(description="问题"),
    note_ids: List[str] = Query(description="笔记列表", default=[]),
    username: str = Query(description="笔记列表", default=settings.username),
):
    set_global_settings(username)
    import asyncio
    
    print(f"[智能问答] ═══════════════════════════════════")
    print(f"[智能问答] 为用户{username}回答问题: {question[:100]}，可参考笔记: {len(note_ids)} 篇")
    
    agent = await get_agent(username=username)
    runtime_config = {"configurable": {"thread_id": username}}

    async def generate():
        try:
            async for chunk in agent.astream(
                input={"messages": [("user", question)]},
                config=runtime_config,
                stream_mode="messages"
            ):
                if await request.is_disconnected():
                    print(f"[智能问答] 客户端已断开连接，停止生成")
                    break
                msg = chunk[0]
                if hasattr(msg, "content") and msg.content and isinstance(msg, AIMessageChunk):
                    yield f"data: {json.dumps({'type': 'delta', 'content': msg.content})}\n\n"
                    await asyncio.sleep(0)
        except Exception as e:
            print(f"[智能问答] 生成出错")
            raise e
        finally:
            if not await request.is_disconnected():
                allowed_ids = set(note_ids)
                filtered_ids = [note_id for note_id in retrieved_note_ids if note_id in allowed_ids]
                print(f"[智能问答] 匹配到{len(filtered_ids)}篇相关笔记")
                retrieved_note_ids.clear()
                print("[智能问答] 清空检索缓存")
                print(f"[智能问答] ═══════════════════════════════════")
                yield f"data: {json.dumps({'type': 'done', 'ref': filtered_ids})}\n\n"
            else:
                print("[智能问答] 前端终止生成")
                print(f"[智能问答] ═══════════════════════════════════")
                yield f"data: {json.dumps({'type': 'done', 'ref': []})}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")
    
@router.post("/clear-chat-history", response_model=ClearChatHistoryResponse)
async def clear_chat_history(params: ClearChatHistoryRequest) :
    username = params.username
    set_global_settings(username)

    print(f"[清除历史] ═══════════════════════════════════")
    print(f"[清除历史] 🗑️  准备清除对话历史")
    print(f"[清除历史] 👤 用户: {username}")
    
    # 删除对应的agent memory
    agent_memory_root = ensure_agent_memory_dir()
    agent_memory_dir = agent_memory_root / username
    print(f"[清除历史] 📂 Agent Memory 目录: {str(agent_memory_dir)}")
    
    try:
        agent = await get_agent(username=username)
        conn = agent.checkpointer.conn
        cursor = await conn.cursor()
        await cursor.execute("DELETE FROM checkpoints;")
        await cursor.execute("DELETE FROM writes;")
        await conn.commit()
        print(f"[清除历史] ✅ 对话历史已清除")
    except Exception as e:
        print(f"[清除历史] ❌ 清除失败: {e}")
        raise HTTPException(status_code=500, detail=e)
    print(f"[清除历史] ═══════════════════════════════════")
    return ClearChatHistoryResponse(
        success=True,
        message="成功清除对话历史"
    )


@router.post("/delete-polished-docx-file", response_model=DeletePolishedDocxFileResponse)
def delete_polished_docx_file(params: DeletePolishedDocxFileRequest):
    username = params.username
    filenames = params.filenames
    set_global_settings(username=username)

    polished_notes_root = ensure_polished_notes_dir()
    polished_notes_dir = polished_notes_root / username
    polished_notes_dir.mkdir(parents=True, exist_ok=True)
    md_filenames = []
    for file in filenames:
        md_filenames.append(str(Path(file).stem) + '.md')

    print(f"[删除文档] ═══════════════════════════════════")
    print(f"[删除文档] 🗑️  准备删除润色文档(docx + md)")
    print(f"[删除文档] 👤 用户: {username}")
    print(f"[删除文档] 📄 文件数: {len(filenames)}")

    for idx, filename in enumerate(filenames):
        try:
            file = polished_notes_dir / filename
            md_file = polished_notes_dir / md_filenames[idx]
            file.unlink()
            md_file.unlink()

            print(f"[删除文档] ✅ 已删除: {filename}")
            print(f"[删除文档] ✅ 已删除: {md_file}")
        except Exception as e:
            print(f"[删除文档] ❌ 删除失败: {md_file} | {filename} - {e}")
            raise HTTPException(status_code=500, detail=f"删除润色文档失败-{e}")
    
    print(f"[删除文档] ═══════════════════════════════════")
    return DeletePolishedDocxFileResponse(
        success=True,
        message="成功删除润色文档"
    )

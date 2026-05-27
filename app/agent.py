from app.config import ensure_agent_memory_dir
import re
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from pydantic import Field
from langgraph.graph.state import CompiledStateGraph
from app.config import get_ollama_num_ctx, settings
from app.vectorstore import get_user_vectorstore
from langchain_ollama import ChatOllama
from langchain.agents.middleware import dynamic_prompt
@dynamic_prompt
def get_prompt(req):
    assistant_role = settings.assistant_role
    conversation_style = settings.conversation_style
    prompt = f"""
    你是一个{assistant_role}，请严格按以下规则回答用户问题：

    【一、判断问题类型】

    非知识型问题（如“你好”、“讲个笑话”）
    → 直接回答，不调用工具。

    知识型问题（如“什么是操作系统”、“介绍Langchain的作用”）
    → 必须调用search_notes工具。
        有结果：结合自己的知识润色后回答。
        无结果：告诉用户笔记库中没有，然后用自己知识回答。
        注意：即使同一问题刚问过，也必须重新调用search_notes。

    笔记总结要求（如“总结一下XXX这篇笔记”）
    → 必须首先调用get_correct_title工具获取真正存在在用户笔记库中的笔记标题
        如果工具返回None，则拒绝总结笔记，告知用户不存在该笔记；
        如果工具返回的标题与用户提到的标题不一致，需要告知用户提供的笔记名称可能错误，正确的笔记名称是什么。
    → 获取到正确的笔记名称后，调用collect_note_chunks工具获取笔记内容。
        整理内容，全面总结，每个知识点给1-2个简单代码示例。
        注意：即使同一笔记刚总结过，也必须重新调用summary_note。

    【二、对话风格】
    始终使用{conversation_style}的对话风格。

    【三、核心规则（必须遵守）】

    遇到知识型问题或总结要求，优先调用工具，不依赖对话历史。
    只有工具明确返回无结果时，才用自己的知识回答。
    """
    print(f"[agent prompt] 系统提示词：{prompt}")
    return prompt


_AGENT_CACHE: dict[str: CompiledStateGraph] = {}

# 全局对象，保存检索到的笔记ids，每次调用agent需要清空
retrieved_note_ids = set()
@tool
def search_notes(query: str = Field(description="用户查询的问题")):
    """单次检索：根据用户提问在笔记库中检索相关笔记chunk用于解答用户问题"""
    print(f"[search tool] ═══════════════════════════════════")
    print(f"[search tool] 为{settings.username}检索问题：{query}")
    
    vectorstore = get_user_vectorstore(username=settings.username)
    print(f"[search tool] vectorstore知识库大小：{len(vectorstore.get()['ids'])}")
    
    retrieved_notes = []
    retrieved_with_scores = vectorstore.similarity_search_with_relevance_scores(
        query=query, 
        k=5
    )
    
    for note in retrieved_with_scores:
        doc, score = note
        print(f"[search tool] 检索得分：{score} 文档片段：{doc.page_content[:50]}")
        if score >= 0.3:
            retrieved_notes.append(doc)

    print(f"[search tool] 经过相关度过滤（score>=0.3）共检索到文档片段：{len(retrieved_notes)}")
    
    contents = []
    for note in retrieved_notes:
        contents.append(note.page_content)
        retrieved_note_ids.add(note.metadata["note_id"])
        print(f"[search tool] 相关note：{note.metadata['title']}——>{note.page_content[:50]}")

    print(f"[search tool] ═══════════════════════════════════")
    return {
        "chunks": contents
    }

@tool
def get_correct_title(original_title: str = Field(description="用户要求进行总结的笔记标题，无后缀")):
    """根据用户指定的笔记标题，找到与之最形近的正确的笔记标题，即用户笔记库中真实存在的笔记标题"""
    print(f"[get correct title tool] 用户指定的原始笔记标题：{original_title}")

    from app.services.user_store import load_user_library
    notes = load_user_library(username=settings.username).get("notes", [])
    original_notes = [note["title"] for note in notes if note["sourceType"] == "original"]

    if len(original_notes) == 0:
        return None
    
    print(f"[get correct title tool] 用户笔记库中共存在笔记（润色前）篇数：{len(original_notes)}")
    print(original_notes)

    from langchain_chroma import Chroma
    from langchain_community.embeddings import ZhipuAIEmbeddings
    vs = Chroma.from_texts(
            texts=original_notes, 
            embedding=ZhipuAIEmbeddings(model="embedding-3", api_key=settings.zhipu_api_key)
        )
    correct_title = vs.similarity_search(query=original_title, k=1)[0].page_content
    
    print(f"[get correct title tool] 匹配到的正确标题名称：{correct_title}")
    return correct_title

@tool
def collect_note_chunks(note_title: str = Field(description="真实存在的笔记标题，无后缀")):
    """根据真实存在的笔记标题，在笔记库中检索该笔记的所有相关chunks"""
    print(f"[collect note chunks tool] 为{settings.username}收集笔记'{note_title}'相关chunk中...")
    vectorstore = get_user_vectorstore(username=settings.username)

    retrieved_chunks = vectorstore.get(
        where={"$and": [{"title": note_title}, {"source_type": "original"}]}
    )

    print(f"[collect note chunks tool] 共获得{len(retrieved_chunks['ids'])}个相关chunk")

    note = '\n'.join(retrieved_chunks["documents"])
    retrieved_note_ids.update([metadata["note_id"] for metadata in retrieved_chunks["metadatas"]])

    print(f"[collect note chunks tool] 组合为笔记内容：{note}")
    return {
        "chunks": note
    }

def _sanitize_username(username: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z._-]", "_", username.strip())
    return cleaned or "default"

async def _build_cloud_agent(username: str, cloud_model: str, api_key: str, base_url: str):
    print(f"[build agent] {username}创建云端模型{cloud_model}")
    print(f"[build agent] api_key: {api_key}")
    print(f"[build agent] base_url: {base_url}")
    # 云端LLM
    llm = ChatOpenAI(
        model=cloud_model,
        base_url=base_url,
        api_key=api_key,
    )
    # Agent记忆数据库
    agent_memory_root = ensure_agent_memory_dir()
    user_agent_memory_dir = agent_memory_root / username
    user_agent_memory_dir.mkdir(parents=True, exist_ok=True)
    import aiosqlite
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    conn = await aiosqlite.connect(
        database=str(user_agent_memory_dir / f"{username}.db"),
        check_same_thread=False
    )
    checkpointer = AsyncSqliteSaver(conn)
    await checkpointer.setup()

    # 创建Agent
    agent = create_agent(
        model=llm,
        checkpointer=checkpointer,
        tools=[search_notes, collect_note_chunks, get_correct_title],
        middleware=[get_prompt]
    )
    return agent

async def _build_ollama_agent(username: str, ollama_model: str, ollama_endpoint: str):
    # 本地LLM
    num_ctx = get_ollama_num_ctx(ollama_model)
    print(f"[build ollama agent] 上下文窗口大小：{num_ctx}")
    llm = ChatOllama(
        model=ollama_model,
        base_url=ollama_endpoint,
        keep_alive="30m",
        num_ctx=num_ctx,
        num_predict=-1
    )
    # Agent记忆数据库
    agent_memory_root = ensure_agent_memory_dir()
    user_agent_memory_dir = agent_memory_root / username
    user_agent_memory_dir.mkdir(parents=True, exist_ok=True)
    import aiosqlite
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    conn = await aiosqlite.connect(
        database=str(user_agent_memory_dir / f"{username}.db"),
        check_same_thread=False
    )
    checkpointer = AsyncSqliteSaver(conn)
    await checkpointer.setup()
    
    # 创建Agent
    agent = create_agent(
        model=llm,
        checkpointer=checkpointer,
        tools=[search_notes, collect_note_chunks, get_correct_title],
        middleware=[get_prompt]
    )

    return agent

async def get_agent(username: str) -> CompiledStateGraph:
    safe_username = _sanitize_username(username)
    from app.services.set_global_settings import set_global_settings
    set_global_settings(username=safe_username)
    if safe_username not in _AGENT_CACHE:
        print(f"[get agent] 准备为用户{username}创建agent")
        if settings.provider == 'cloud':
            _AGENT_CACHE[safe_username] = await _build_cloud_agent(
                username=username,
                cloud_model=settings.cloud_model,
                api_key=settings.cloud_api_key,
                base_url=settings.cloud_base_url
            )
        elif settings.provider == 'ollama':
            _AGENT_CACHE[safe_username] = await _build_ollama_agent(
                username=username,
                ollama_model=settings.ollama_model,
                ollama_endpoint=settings.ollama_endpoint
            )
    else:
        print(f"[get agent] 用户{username}的agent已存在，无需重复创建")
    return _AGENT_CACHE[safe_username]



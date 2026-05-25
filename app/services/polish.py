import time
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from app.config import get_ollama_num_ctx

prompt = PromptTemplate(
    template="""你是一位专业的技术文档编辑专家。请对以下Markdown笔记进行润色，严格遵循以下规则：

1. **语义不变**：不改变原文的任何信息、逻辑和情感色彩。
2. **零新增**：不新增任何原文没有的知识点。
3. **一定保留标记**：形如 `![Image](D:\KnowFlow\\tmp_uploads\知识点_images\\xxx.png)`的标记为图片占位符，必须保留，不得删除和截断。
4. **标记跟随段落**：尽量不要改变段落顺序，如果逻辑顺序实在需要调整，在改变段落顺序后，其中包含的图片占位符必须跟随段落一起移动
4. **逻辑通顺**：对于一些只有标题没有知识点介绍的情况，可以补充相关知识点以及代码，保证整个内容完整且逻辑通顺。
5. **输出格式**：仅输出润色后的Markdown原文，不要添加任何解释、评语或额外说明。

润色目标：提升可读性、专业性，优化语言流畅度，保持结构清晰。

以下是需要润色的原文档：

{input}""",
    input_variables=["input"],
)

async def polish_with_cloud(
    content: str, 
    cloud_model: str,
    api_key: str,
    base_url: str,
) -> str:
    print(f"[文本润色] ═══════════════════════════════════")
    print(f"[文本润色] 🔄 开始润色 Markdown 文档")
    print(f"[文本润色] 🤖 模型: {cloud_model} (云端)")
    start = time.time()
    llm = ChatOpenAI(
        model=cloud_model, 
        api_key=api_key,
        base_url=base_url
    )
    chain = prompt | llm | StrOutputParser()
    polished_md = await chain.ainvoke({"input": content})
    elapsed = time.time() - start
    print(f"[文本润色] ✅ 润色完成")
    print(f"[文本润色] 📝 润色后长度: {len(polished_md)} 字符")
    print(f"[文本润色] ⏱️  润色耗时: {elapsed:.1f}s")
    print(f"[文本润色] ═══════════════════════════════════")
    return polished_md

async def polish_with_ollama(
    content: str, 
    ollama_model: str,
) -> str:
    print(f"[文本润色] ═══════════════════════════════════")
    print(f"[文本润色] 🔄 开始润色 Markdown 文档")
    print(f"[文本润色] 🤖 模型: {ollama_model} (本地)")
    start = time.time()
    llm = ChatOllama(
        model=ollama_model,
        num_ctx=get_ollama_num_ctx(ollama_model),
        num_predict=-1,
    )
    chain = prompt | llm | StrOutputParser()
    polished_md = await chain.ainvoke({"input": content})
    elapsed = time.time() - start
    print(f"[文本润色] ✅ 润色完成")
    print(f"[文本润色] 📝 润色后长度: {len(polished_md)} 字符")
    print(f"[文本润色] ⏱️  润色耗时: {elapsed:.1f}s")
    print(f"[文本润色] ═══════════════════════════════════")
    return polished_md

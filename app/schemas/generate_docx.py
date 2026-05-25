from pydantic import BaseModel, Field
from app.schemas.parse import ImageMeta

class GenerateDocxRequest(BaseModel):
    username: str
    filename: str = Field(description="源文件stem")
    polished_markdown: str = Field(description="润色后的md内容")
    images: list[ImageMeta] = Field(default_factory=list, description="Extracted images metadata")

class GenerateDocxResponse(BaseModel):
    success: bool = Field(description="是否成功生成docx文档")
    download_url: str = Field(description="生成docx文件的下载url")
    filename: str = Field(description="生成docx文件名")


class PipelineRequest(BaseModel):
    username: str
    filename: str = Field(description="原始文件名")
    note_id: str
    task_id: str
    title: str
    content_base64: str = Field(description="文件 base64 内容")
    mime_type: str = Field(default="application/octet-stream")

class PipelineResponse(BaseModel):
    accepted: bool
    output_filename: str = Field(description="最终 DOCX 文件名，用于轮询")

class CheckDocxResponse(BaseModel):
    exists: bool
    progress: str | None = None
    download_url: str | None = None
    filename: str | None = None
    polished_markdown: str | None = None
    error_message: str | None = None

class CancelPipelineRequest(BaseModel):
    task_id: str

class CancelPipelineResponse(BaseModel):
    success: bool
    message: str

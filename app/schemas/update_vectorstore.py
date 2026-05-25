from pydantic import BaseModel, Field


class UpdateVectorStoreResponse(BaseModel):
    success: bool = Field(description="是否成功更新向量数据库")


class UpdateVectorStoreRequest(BaseModel):
    markdown: str = Field(description="待入库的 Markdown 内容")
    note_id: str = Field(description="源文件 note_id")
    title: str = Field(description="源文件标题")
    username: str = Field(description="用户名")


class DeleteVectorStoreRequest(BaseModel):
    username: str = Field(description="用户名")
    note_ids: list[str] = Field(default_factory=list, description="需要删除向量的笔记ID列表")


class DeleteVectorStoreResponse(BaseModel):
    success: bool = Field(description="是否成功删除向量")
    deleted_count: int = Field(description="删除向量条数")
    message: str = Field(description="运行结果")


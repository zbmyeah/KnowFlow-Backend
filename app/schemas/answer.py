from typing import List

from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    cloud_api_key: str = Field(description="api key")
    cloud_base_url: str = Field(description="base url")
    cloud_model: str = Field(description="云端模型名称")
    ollama_endpoint: str = Field(description="ollama端点")
    ollama_model: str = Field(description="ollama模型名称")
    provider: str = Field(description="模型提供方")
    username: str = Field(description="当前登录用户名")


class AnswerRequest(BaseModel):
    question: str = Field(description="用户查询问题")
    username: str = Field(default="", description="当前登录用户名")
    note_ids: List[str] = Field(description="当前可检索的笔记ID列表")


class AnswerResponse(BaseModel):
    answer: str = Field(description="LLM回答")
    ref_note_ids: List[str] = Field(description="参考笔记ID列表")

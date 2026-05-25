from pydantic import BaseModel, Field

class AppSettings(BaseModel):
    cloud_api_key: str = Field(description="api key")
    cloud_base_url: str = Field(description="base url")
    cloud_model: str = Field(description="云端模型名称")
    ollama_endpoint: str = Field(description="ollama端点")
    ollama_model: str = Field(description="ollama模型名称")
    provider: str = Field(description="模型提供商")
     

class PolishResponse(BaseModel):
    polished_markdown: str = Field(description="经过润色的md文件")

class PolishRequest(BaseModel):
    username: str = Field(description="用户名")
    markdown: str = Field(description="润色前md文件")
    filename: str = Field(description="原始文件名称")
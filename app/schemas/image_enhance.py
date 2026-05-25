from pydantic import BaseModel, Field
from app.schemas.parse import ImageMeta

class ImageEnhanceRequest(BaseModel):
    images: list[ImageMeta] = Field(default_factory=list, description="Extracted images metadata")

class ImageEnhanceResponse(BaseModel):
    images: list[ImageMeta] = Field(default_factory=list, description="Enhanced images metadata")

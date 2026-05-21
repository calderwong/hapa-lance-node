from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DatasetCreate(BaseModel):
    name: str
    records: List[Dict[str, Any]] = Field(default_factory=list)
    mode: str = "create"


class RecordsAppend(BaseModel):
    records: List[Dict[str, Any]]


class JsonlIngest(BaseModel):
    dataset: str
    path: str
    mode: str = "append"
    limit: Optional[int] = None
    embed_text: bool = False
    text_field: str = "text"


class MarkdownFolderIngest(BaseModel):
    dataset: str
    path: str
    mode: str = "append"
    limit: Optional[int] = None
    embed_text: bool = False


class VectorSearch(BaseModel):
    query: Optional[str] = None
    vector: Optional[List[float]] = None
    vector_column: str = "vector"
    limit: int = Field(10, ge=1, le=200)


class DatasetInfo(BaseModel):
    name: str
    uri: str
    exists: bool
    rows: int = 0
    versions: int = 0
    fields: List[Dict[str, str]] = Field(default_factory=list)
    sample: List[Dict[str, Any]] = Field(default_factory=list)

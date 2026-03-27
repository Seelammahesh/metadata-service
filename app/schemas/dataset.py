"""
Pydantic schemas for request/response validation.
Defines the API contract and data validation rules.
"""
from typing import List
from pydantic import BaseModel, Field, field_validator


class ColumnSchema(BaseModel):
    """Schema for dataset column"""

    name: str = Field(..., min_length=1, max_length=100, description="Column name")
    type: str = Field(..., min_length=1, max_length=100, description="Column data type")

    class Config:
        from_attributes = True


class DatasetCreate(BaseModel):
    """Schema for creating a new dataset"""

    fqn: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Fully qualified name (e.g., connection.db.schema.table)",
    )

    source_system: str = Field(
        ..., description="Source system type (MySQL/MSSQL/PostgreSQL)"
    )

    columns: List[ColumnSchema] = Field(
        ..., min_items=1, description="List of columns"
    )

    # ✅ FQN VALIDATION
    @field_validator("fqn")
    @classmethod
    def validate_fqn(cls, v: str) -> str:
        parts = v.split(".")
        if len(parts) != 4:
            raise ValueError(
                "FQN must have exactly 4 parts: connection.database.schema.table"
            )
        if any(not part.strip() for part in parts):
            raise ValueError("FQN parts cannot be empty")
        return v

    # ✅ SOURCE SYSTEM FIX (IMPORTANT)
    @field_validator("source_system")
    @classmethod
    def validate_source_system(cls, v: str) -> str:
        mapping = {
            "mysql": "MySQL",
            "mssql": "MSSQL",
            "postgres": "PostgreSQL",
            "postgresql": "PostgreSQL",
             "snowflake": "Snowflake", 
             "airflow": "Airflow",
        }

        normalized = v.lower()

        if normalized not in mapping:
            raise ValueError(
                "source_system must be one of: MySQL, MSSQL, PostgreSQL"
            )

        return mapping[normalized]


class DatasetResponse(BaseModel):
    """Schema for dataset response"""

    fqn: str
    connection_name: str
    database_name: str
    schema_name: str
    table_name: str
    source_system: str
    columns: List[ColumnSchema]

    class Config:
        from_attributes = True


class LineageCreate(BaseModel):
    """Schema for creating lineage relationship"""

    upstream_fqn: str = Field(..., description="Source dataset FQN")
    downstream_fqn: str = Field(..., description="Target dataset FQN")

    @field_validator("downstream_fqn")
    @classmethod
    def validate_not_self_reference(cls, v: str, info) -> str:
        if "upstream_fqn" in info.data and v == info.data["upstream_fqn"]:
            raise ValueError("Dataset cannot have lineage to itself")
        return v


class LineageResponse(BaseModel):
    """Schema for lineage response"""

    upstream_fqn: str
    downstream_fqn: str

    class Config:
        from_attributes = True


class DatasetWithLineage(DatasetResponse):
    """Schema for dataset with lineage information"""

    upstream: List[str] = []
    downstream: List[str] = []


class SearchResponse(BaseModel):
    """Schema for search results"""

    results: List[DatasetWithLineage]
    total: int = Field(..., description="Total number of results found")


class ErrorResponse(BaseModel):
    """Schema for error responses"""

    detail: str = Field(..., description="Error message")
"""
API endpoints for dataset operations.
Implements REST API for creating datasets, adding lineage, and searching.
"""
from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.dataset_service import DatasetService
from app.schemas.dataset import (
    DatasetCreate,
    DatasetResponse,
    DatasetWithLineage,
    LineageCreate,
    LineageResponse,
    SearchResponse,
)

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.post(
    "/",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new dataset",
    description="Add a new dataset with metadata including columns. FQN must be unique.",
)
def create_dataset(
    dataset: DatasetCreate,
    db: Session = Depends(get_db),
):
    """
    Create a new dataset.

    - **fqn**: Fully qualified name (format: connection.database.schema.table)
    - **source_system**: Must be one of: MySQL, MSSQL, PostgreSQL
    - **columns**: List of columns with name and type
    """
    service = DatasetService(db)
    created_dataset = service.create_dataset(dataset)

    return DatasetResponse(
        fqn=created_dataset.fqn,
        connection_name=created_dataset.connection_name,
        database_name=created_dataset.database_name,
        schema_name=created_dataset.schema_name,
        table_name=created_dataset.table_name,
        source_system=created_dataset.source_system,
        columns=[
            {"name": col.column_name, "type": col.column_type}
            for col in created_dataset.columns
        ],
    )


@router.get(
    "/",
    response_model=SearchResponse,
    summary="Search datasets",
    description="Search datasets by table name, column name, schema name, or database name. "
    "Results are sorted by priority (table name > column name > schema > database).",
)
def search_datasets(
    q: str,
    db: Session = Depends(get_db),
):
    """
    Search datasets.

    - **q**: Search query (matches table name, column name, schema name, database name)

    Results are prioritized:
    1. Table name match
    2. Column name match
    3. Schema name match
    4. Database name match
    """
    service = DatasetService(db)
    results = service.search_datasets(q)

    # Convert to response format
    dataset_list = []
    for result in results:
        dataset_list.append(
            DatasetWithLineage(
                fqn=result["dataset"].fqn,
                connection_name=result["dataset"].connection_name,
                database_name=result["dataset"].database_name,
                schema_name=result["dataset"].schema_name,
                table_name=result["dataset"].table_name,
                source_system=result["dataset"].source_system,
                columns=[
                    {"name": col.column_name, "type": col.column_type}
                    for col in result["dataset"].columns
                ],
                upstream=result["upstream"],
                downstream=result["downstream"],
            )
        )

    return SearchResponse(results=dataset_list, total=len(dataset_list))




@router.get(
    "/{fqn:path}",
    response_model=DatasetWithLineage,
    summary="Get dataset by FQN",
    description="Retrieve a dataset with its lineage information.",
)
def get_dataset(
    fqn: str,
    db: Session = Depends(get_db),
):
    """
    Get dataset by fully qualified name.

    - **fqn**: Fully qualified name of the dataset
    """
    service = DatasetService(db)
    result = service.get_dataset_with_lineage(fqn)

    return DatasetWithLineage(
        fqn=result["dataset"].fqn,
        connection_name=result["dataset"].connection_name,
        database_name=result["dataset"].database_name,
        schema_name=result["dataset"].schema_name,
        table_name=result["dataset"].table_name,
        source_system=result["dataset"].source_system,
        columns=[
            {"name": col.column_name, "type": col.column_type}
            for col in result["dataset"].columns
        ],
        upstream=result["upstream"],
        downstream=result["downstream"],
    )




@router.post(
    "/lineage",
    response_model=LineageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create lineage relationship",
    description="Create a lineage relationship between two datasets. "
    "Prevents cycles in the lineage graph.",
)
def create_lineage(
    lineage: LineageCreate,
    db: Session = Depends(get_db),
):
    """
    Create a lineage relationship.

    - **upstream_fqn**: Source dataset FQN
    - **downstream_fqn**: Target dataset FQN

    Will reject if creating this lineage would form a cycle.
    """
    service = DatasetService(db)
    created_lineage = service.create_lineage(lineage)

    return LineageResponse(
        upstream_fqn=created_lineage.upstream_fqn,
        downstream_fqn=created_lineage.downstream_fqn,
    )

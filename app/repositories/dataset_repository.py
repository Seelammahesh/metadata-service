"""
Repository layer for database operations.
Implements data access logic and encapsulates database queries.
"""
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func
from sqlalchemy import case

from app.models.dataset import Dataset, DatasetColumn, Lineage


class DatasetRepository:
    """Repository for dataset-related database operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_dataset(
        self, fqn: str, source_system: str, columns: List[dict]
    ) -> Dataset:
        """
        Create a new dataset with columns.

        Args:
            fqn: Fully qualified name
            source_system: Source system type
            columns: List of column dictionaries with 'name' and 'type'

        Returns:
            Created dataset object
        """
        # Parse FQN into components
        parts = fqn.split(".")
        connection_name, database_name, schema_name, table_name = parts

        # Create dataset
        dataset = Dataset(
            fqn=fqn,
            connection_name=connection_name,
            database_name=database_name,
            schema_name=schema_name,
            table_name=table_name,
            source_system=source_system,
        )

        # Create columns
        for col in columns:
            column = DatasetColumn(
                dataset_fqn=fqn, column_name=col["name"], column_type=col["type"]
            )
            dataset.columns.append(column)

        self.db.add(dataset)
        self.db.commit()
        self.db.refresh(dataset)
        return dataset

    def get_dataset_by_fqn(self, fqn: str) -> Optional[Dataset]:
        """
        Retrieve dataset by FQN with columns loaded.

        Args:
            fqn: Fully qualified name

        Returns:
            Dataset object or None if not found
        """
        return (
            self.db.query(Dataset)
            .options(joinedload(Dataset.columns))
            .filter(Dataset.fqn == fqn)
            .first()
        )

    def dataset_exists(self, fqn: str) -> bool:
        """
        Check if dataset exists.

        Args:
            fqn: Fully qualified name

        Returns:
            True if dataset exists, False otherwise
        """
        return self.db.query(Dataset.fqn).filter(Dataset.fqn == fqn).first() is not None

    def search_datasets(self, query: str) -> List[Dataset]:
        """
        Search datasets by name and column names with priority ordering.

        Priority:
        1. Table name match
        2. Column name match
        3. Schema name match
        4. Database name match

        Args:
            query: Search query string

        Returns:
            List of matching datasets ordered by priority
        """
        search_pattern = f"%{query}%"

        # Subquery for column matches
        column_matches = (
            self.db.query(DatasetColumn.dataset_fqn)
            .filter(DatasetColumn.column_name.ilike(search_pattern))
            .distinct()
            .subquery()
        )

        # Priority logic
        priority_case = case(
            (Dataset.table_name.ilike(search_pattern), 1),
            (Dataset.fqn.in_(column_matches), 2),
            (Dataset.schema_name.ilike(search_pattern), 3),
            (Dataset.database_name.ilike(search_pattern), 4),
            else_=5,
        )

        results = (
            self.db.query(Dataset, priority_case.label("priority"))
            .options(joinedload(Dataset.columns))
            .filter(
                or_(
                    Dataset.table_name.ilike(search_pattern),
                    Dataset.schema_name.ilike(search_pattern),
                    Dataset.database_name.ilike(search_pattern),
                    Dataset.fqn.in_(column_matches),
                )
            )
            .order_by(priority_case, Dataset.fqn)
            .all()
        )

        return [result[0] for result in results]


class LineageRepository:
    """Repository for lineage-related database operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_lineage(self, upstream_fqn: str, downstream_fqn: str) -> Lineage:
        """
        Create a lineage relationship.

        Args:
            upstream_fqn: Source dataset FQN
            downstream_fqn: Target dataset FQN

        Returns:
            Created lineage object
        """
        lineage = Lineage(upstream_fqn=upstream_fqn, downstream_fqn=downstream_fqn)
        self.db.add(lineage)
        self.db.commit()
        self.db.refresh(lineage)
        return lineage

    def lineage_exists(self, upstream_fqn: str, downstream_fqn: str) -> bool:
        """
        Check if lineage relationship already exists.

        Args:
            upstream_fqn: Source dataset FQN
            downstream_fqn: Target dataset FQN

        Returns:
            True if lineage exists, False otherwise
        """
        return (
            self.db.query(Lineage)
            .filter(
                Lineage.upstream_fqn == upstream_fqn,
                Lineage.downstream_fqn == downstream_fqn,
            )
            .first()
            is not None
        )

    def get_upstream_datasets(self, fqn: str) -> List[str]:
        """
        Get all direct upstream datasets for a given dataset.

        Args:
            fqn: Dataset FQN

        Returns:
            List of upstream dataset FQNs
        """
        results = (
            self.db.query(Lineage.upstream_fqn)
            .filter(Lineage.downstream_fqn == fqn)
            .all()
        )
        return [r[0] for r in results]

    def get_downstream_datasets(self, fqn: str) -> List[str]:
        """
        Get all direct downstream datasets for a given dataset.

        Args:
            fqn: Dataset FQN

        Returns:
            List of downstream dataset FQNs
        """
        results = (
            self.db.query(Lineage.downstream_fqn)
            .filter(Lineage.upstream_fqn == fqn)
            .all()
        )
        return [r[0] for r in results]

    def get_all_lineage(self) -> List[Lineage]:
        """
        Get all lineage relationships.

        Returns:
            List of all lineage objects
        """
        return self.db.query(Lineage).all()

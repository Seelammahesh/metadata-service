"""
SQLAlchemy ORM models for datasets and lineage.
Defines the database schema and relationships.
"""
from sqlalchemy import Column, String, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship

from app.db.session import Base


class Dataset(Base):
    """
    Dataset model representing a table or file in a data system.
    Uniquely identified by FQN (Fully Qualified Name).
    """

    __tablename__ = "datasets"

    # Primary key - Fully Qualified Name (e.g., connection.database.schema.table)
    fqn = Column(String(255), primary_key=True, index=True)

    # FQN components for efficient searching
    connection_name = Column(String(100), nullable=False, index=True)
    database_name = Column(String(100), nullable=False, index=True)
    schema_name = Column(String(100), nullable=False, index=True)
    table_name = Column(String(100), nullable=False, index=True)

    # Source system type (e.g., MySQL, PostgreSQL, MSSQL)
    source_system = Column(String(50), nullable=False)

    # Relationships
    columns = relationship(
        "DatasetColumn",
        back_populates="dataset",
        cascade="all, delete-orphan",  # Delete columns when dataset is deleted
    )

    # Lineage relationships
    upstream_lineage = relationship(
        "Lineage",
        foreign_keys="Lineage.downstream_fqn",
        back_populates="downstream_dataset",
        cascade="all, delete-orphan",
    )

    downstream_lineage = relationship(
        "Lineage",
        foreign_keys="Lineage.upstream_fqn",
        back_populates="upstream_dataset",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Dataset(fqn={self.fqn}, source={self.source_system})>"


class DatasetColumn(Base):
    """
    Column/field within a dataset.
    Each column has a name and data type.
    """

    __tablename__ = "dataset_columns"

    # Composite primary key (dataset_fqn + column_name)
    dataset_fqn = Column(String(255), ForeignKey("datasets.fqn"), primary_key=True)
    column_name = Column(String(100), primary_key=True, index=True)

    # Column data type (e.g., VARCHAR, INT, TIMESTAMP)
    column_type = Column(String(100), nullable=False)

    # Relationship back to dataset
    dataset = relationship("Dataset", back_populates="columns")

    def __repr__(self):
        return f"<DatasetColumn(dataset={self.dataset_fqn}, name={self.column_name})>"


class Lineage(Base):
    """
    Dataset-to-dataset lineage tracking.
    Represents a directed edge in the lineage graph.
    """

    __tablename__ = "lineage"

    # Composite primary key
    upstream_fqn = Column(String(255), ForeignKey("datasets.fqn"), primary_key=True)
    downstream_fqn = Column(String(255), ForeignKey("datasets.fqn"), primary_key=True)

    # Relationships to datasets
    upstream_dataset = relationship(
        "Dataset", foreign_keys=[upstream_fqn], back_populates="downstream_lineage"
    )

    downstream_dataset = relationship(
        "Dataset", foreign_keys=[downstream_fqn], back_populates="upstream_lineage"
    )

    # Constraint to prevent self-referencing lineage
    __table_args__ = (
        Index("idx_upstream_fqn", "upstream_fqn"),
        Index("idx_downstream_fqn", "downstream_fqn"),
    )

    def __repr__(self):
        return f"<Lineage({self.upstream_fqn} -> {self.downstream_fqn})>"

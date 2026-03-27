"""
Service layer containing business logic.
Implements lineage validation (cycle detection) and orchestrates repository operations.
"""
from typing import List, Dict, Set
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.repositories.dataset_repository import DatasetRepository, LineageRepository
from app.schemas.dataset import DatasetCreate, LineageCreate


class LineageValidator:
    """
    Validates lineage graph to prevent cycles.
    Uses Depth-First Search (DFS) algorithm.
    """

    def __init__(self, lineage_repo: LineageRepository):
        self.lineage_repo = lineage_repo

    def _build_adjacency_list(self) -> Dict[str, List[str]]:
        """
        Build adjacency list representation of the lineage graph.

        Returns:
            Dictionary mapping each dataset FQN to its downstream datasets
        """
        adjacency = {}
        all_lineage = self.lineage_repo.get_all_lineage()

        for lineage in all_lineage:
            if lineage.upstream_fqn not in adjacency:
                adjacency[lineage.upstream_fqn] = []
            adjacency[lineage.upstream_fqn].append(lineage.downstream_fqn)

        return adjacency

    def _has_path_dfs(
        self, graph: Dict[str, List[str]], start: str, target: str, visited: Set[str]
    ) -> bool:
        """
        Check if there's a path from start to target using DFS.

        Args:
            graph: Adjacency list representation
            start: Starting node
            target: Target node
            visited: Set of visited nodes to prevent infinite loops

        Returns:
            True if path exists, False otherwise
        """
        # Base case: found target
        if start == target:
            return True

        # Mark current node as visited
        visited.add(start)

        # Explore all neighbors
        if start in graph:
            for neighbor in graph[start]:
                if neighbor not in visited:
                    if self._has_path_dfs(graph, neighbor, target, visited):
                        return True

        return False

    def would_create_cycle(self, upstream_fqn: str, downstream_fqn: str) -> bool:
        """
        Check if adding this lineage would create a cycle.

        A cycle would be created if there's already a path from
        downstream_fqn to upstream_fqn in the existing graph.

        Args:
            upstream_fqn: Source dataset FQN
            downstream_fqn: Target dataset FQN

        Returns:
            True if cycle would be created, False otherwise
        """
        # Build current graph
        graph = self._build_adjacency_list()

        # Check if there's already a path from downstream to upstream
        # If yes, adding upstream -> downstream would create a cycle
        return self._has_path_dfs(graph, downstream_fqn, upstream_fqn, set())


class DatasetService:
    """Service for dataset operations"""

    def __init__(self, db: Session):
        self.db = db
        self.dataset_repo = DatasetRepository(db)
        self.lineage_repo = LineageRepository(db)
        self.lineage_validator = LineageValidator(self.lineage_repo)

    def create_dataset(self, dataset_data: DatasetCreate):
        """
        Create a new dataset.

        Args:
            dataset_data: Dataset creation schema

        Returns:
            Created dataset

        Raises:
            HTTPException: If dataset already exists
        """
        # Check if dataset already exists
        if self.dataset_repo.dataset_exists(dataset_data.fqn):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Dataset with FQN '{dataset_data.fqn}' already exists",
            )

        # Convert columns to dict format
        columns = [{"name": col.name, "type": col.type} for col in dataset_data.columns]

        # Create dataset
        dataset = self.dataset_repo.create_dataset(
            fqn=dataset_data.fqn,
            source_system=dataset_data.source_system,
            columns=columns,
        )

        return dataset

    def get_dataset(self, fqn: str):
        """
        Get dataset by FQN.

        Args:
            fqn: Fully qualified name

        Returns:
            Dataset object

        Raises:
            HTTPException: If dataset not found
        """
        dataset = self.dataset_repo.get_dataset_by_fqn(fqn)
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with FQN '{fqn}' not found",
            )
        return dataset

    def search_datasets(self, query: str):
        """
        Search datasets by name and column names.

        Args:
            query: Search query string

        Returns:
            List of matching datasets with lineage information
        """
        datasets = self.dataset_repo.search_datasets(query)

        # Enrich with lineage information
        results = []
        for dataset in datasets:
            upstream = self.lineage_repo.get_upstream_datasets(dataset.fqn)
            downstream = self.lineage_repo.get_downstream_datasets(dataset.fqn)

            results.append(
                {
                    "dataset": dataset,
                    "upstream": upstream,
                    "downstream": downstream,
                }
            )

        return results

    def create_lineage(self, lineage_data: LineageCreate):
        """
        Create a lineage relationship with cycle detection.

        Args:
            lineage_data: Lineage creation schema

        Returns:
            Created lineage object

        Raises:
            HTTPException: If datasets don't exist, lineage already exists,
                          or creating lineage would form a cycle
        """
        # Validate both datasets exist
        if not self.dataset_repo.dataset_exists(lineage_data.upstream_fqn):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Upstream dataset '{lineage_data.upstream_fqn}' not found",
            )

        if not self.dataset_repo.dataset_exists(lineage_data.downstream_fqn):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Downstream dataset '{lineage_data.downstream_fqn}' not found",
            )

        # Check if lineage already exists
        if self.lineage_repo.lineage_exists(
            lineage_data.upstream_fqn, lineage_data.downstream_fqn
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Lineage from '{lineage_data.upstream_fqn}' to "
                f"'{lineage_data.downstream_fqn}' already exists",
            )

        # CRITICAL: Check for cycles
        if self.lineage_validator.would_create_cycle(
            lineage_data.upstream_fqn, lineage_data.downstream_fqn
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot create lineage: would create a cycle. "
                f"'{lineage_data.downstream_fqn}' is already downstream of "
                f"'{lineage_data.upstream_fqn}' through existing lineage paths.",
            )

        # Create lineage
        lineage = self.lineage_repo.create_lineage(
            lineage_data.upstream_fqn, lineage_data.downstream_fqn
        )

        return lineage

    def get_dataset_with_lineage(self, fqn: str):
        """
        Get dataset with lineage information.

        Args:
            fqn: Fully qualified name

        Returns:
            Dataset with upstream and downstream relationships
        """
        dataset = self.get_dataset(fqn)
        upstream = self.lineage_repo.get_upstream_datasets(fqn)
        downstream = self.lineage_repo.get_downstream_datasets(fqn)

        return {
            "dataset": dataset,
            "upstream": upstream,
            "downstream": downstream,
        }

# 🏗️ ARCHITECTURE DOCUMENTATION

## System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      CLIENT LAYER                            │
│  (Browser, curl, Postman, External Applications)            │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP/REST
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                   API LAYER (FastAPI)                        │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  app/api/datasets.py                                 │   │
│  │  - POST   /datasets/          Create dataset        │   │
│  │  - GET    /datasets/{fqn}     Get with lineage      │   │
│  │  - GET    /datasets/?q=...    Search                │   │
│  │  - POST   /datasets/lineage   Create lineage        │   │
│  └─────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │ Pydantic Schemas
                         ↓
┌─────────────────────────────────────────────────────────────┐
│              SERVICE LAYER (Business Logic)                  │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  app/services/dataset_service.py                     │   │
│  │  - DatasetService: CRUD operations                   │   │
│  │  - LineageValidator: Cycle detection (DFS)           │   │
│  │  - Orchestrates multiple repositories                │   │
│  │  - Enforces business rules                           │   │
│  └─────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ↓
┌─────────────────────────────────────────────────────────────┐
│          REPOSITORY LAYER (Data Access)                      │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  app/repositories/dataset_repository.py              │   │
│  │  - DatasetRepository: Dataset CRUD                   │   │
│  │  - LineageRepository: Lineage CRUD                   │   │
│  │  - Encapsulates all SQL queries                      │   │
│  │  - Priority-based search implementation              │   │
│  └─────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │ SQLAlchemy ORM
                         ↓
┌─────────────────────────────────────────────────────────────┐
│               MODEL LAYER (Database Schema)                  │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  app/models/dataset.py                               │   │
│  │  - Dataset: Table with FQN, source_system            │   │
│  │  - DatasetColumn: Columns with name, type            │   │
│  │  - Lineage: Upstream/downstream relationships        │   │
│  └─────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │ SQL Queries
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                    DATABASE (MySQL 8.0)                      │
│  Tables:                                                     │
│  - datasets (fqn PK, indexed components)                    │
│  - dataset_columns (composite PK: fqn + column_name)        │
│  - lineage (composite PK: upstream_fqn + downstream_fqn)    │
└─────────────────────────────────────────────────────────────┘
```

## Data Flow Examples

### 1. Create Dataset Flow

```
Client Request
    ↓
POST /datasets/
    ↓
[API Layer] datasets.create_dataset()
    ↓ Validates with Pydantic Schema
    ↓
[Service Layer] DatasetService.create_dataset()
    ↓ Check if exists
    ↓ Parse FQN
    ↓
[Repository Layer] DatasetRepository.create_dataset()
    ↓ INSERT dataset
    ↓ INSERT columns
    ↓ COMMIT
    ↓
Returns Dataset object
    ↓
[API Layer] Convert to DatasetResponse
    ↓
JSON Response to Client
```

### 2. Lineage Creation with Cycle Detection

```
Client Request: Create C → A
    ↓
POST /datasets/lineage
    ↓
[API Layer] datasets.create_lineage()
    ↓ Validates request
    ↓
[Service Layer] DatasetService.create_lineage()
    ↓ Check both datasets exist
    ↓ Check if lineage exists
    ↓
    LineageValidator.would_create_cycle()
        ↓ Build adjacency list of current graph
        ↓ Run DFS from downstream (A) to upstream (C)
        ↓ Found path A → B → C
        ↓ Return True (cycle detected!)
    ↓
[Service Layer] Raise 400 Bad Request
    ↓
Error Response: "Cannot create lineage: would create a cycle"
```

### 3. Search Flow with Priority

```
Client Request: GET /datasets/?q=order
    ↓
[API Layer] datasets.search_datasets()
    ↓
[Service Layer] DatasetService.search_datasets()
    ↓
[Repository Layer] DatasetRepository.search_datasets()
    ↓
    SQL Query with CASE statement:
        CASE
            WHEN table_name LIKE '%order%' THEN 1  -- Highest priority
            WHEN column_name LIKE '%order%' THEN 2
            WHEN schema_name LIKE '%order%' THEN 3
            WHEN database_name LIKE '%order%' THEN 4
        END AS priority
    ORDER BY priority, fqn
    ↓
    Returns: [
        orders_table (priority 1),
        customers_table with order_id column (priority 2),
        ...
    ]
    ↓
[Service Layer] Enrich with lineage info
    ↓ For each dataset:
    ↓   Get upstream datasets
    ↓   Get downstream datasets
    ↓
[API Layer] Convert to SearchResponse
    ↓
JSON Response with prioritized results
```

## Cycle Detection Algorithm (DFS)

```
Graph: A → B → C
Attempt: Create C → A

Step 1: Build adjacency list
{
    "A": ["B"],
    "B": ["C"],
    "C": []
}

Step 2: Check if path exists from C to A
    Start DFS from C
    ↓
    visited = {}
    ↓
    Check neighbors of C: []
    ↓
    No path found from C to A directly

Step 3: BUT! Check if path exists from A to C
    (This is what actually happens)
    Start DFS from C (downstream)
    Try to reach A (upstream)
    ↓
    Actually, we check if A can reach C
    Because we're checking: would_create_cycle(C, A)
    ↓
    Build graph, check if there's path from A to C
    A → B → C ✓ Path exists!
    ↓
    Return True (cycle would be created)

Algorithm:
    def would_create_cycle(upstream, downstream):
        graph = build_current_lineage_graph()
        # If downstream can already reach upstream through existing paths,
        # then adding upstream → downstream creates a cycle
        return has_path(graph, downstream, upstream)

Time Complexity: O(V + E)
Space Complexity: O(V)
where V = number of datasets, E = number of lineage edges
```

## Database Schema

```sql
-- Datasets table
CREATE TABLE datasets (
    fqn VARCHAR(500) PRIMARY KEY,
    connection_name VARCHAR(100) NOT NULL,
    database_name VARCHAR(100) NOT NULL,
    schema_name VARCHAR(100) NOT NULL,
    table_name VARCHAR(100) NOT NULL,
    source_system VARCHAR(50) NOT NULL,
    INDEX ix_connection_name (connection_name),
    INDEX ix_database_name (database_name),
    INDEX ix_schema_name (schema_name),
    INDEX ix_table_name (table_name)
);

-- Columns table
CREATE TABLE dataset_columns (
    dataset_fqn VARCHAR(500) NOT NULL,
    column_name VARCHAR(100) NOT NULL,
    column_type VARCHAR(100) NOT NULL,
    PRIMARY KEY (dataset_fqn, column_name),
    FOREIGN KEY (dataset_fqn) REFERENCES datasets(fqn) ON DELETE CASCADE,
    INDEX ix_column_name (column_name)
);

-- Lineage table
CREATE TABLE lineage (
    upstream_fqn VARCHAR(500) NOT NULL,
    downstream_fqn VARCHAR(500) NOT NULL,
    PRIMARY KEY (upstream_fqn, downstream_fqn),
    FOREIGN KEY (upstream_fqn) REFERENCES datasets(fqn) ON DELETE CASCADE,
    FOREIGN KEY (downstream_fqn) REFERENCES datasets(fqn) ON DELETE CASCADE,
    INDEX idx_upstream_fqn (upstream_fqn),
    INDEX idx_downstream_fqn (downstream_fqn)
);
```

## Key Design Patterns

### 1. Dependency Injection
```python
@router.post("/datasets/")
def create_dataset(
    dataset: DatasetCreate,
    db: Session = Depends(get_db)  # Injected by FastAPI
):
    service = DatasetService(db)
    return service.create_dataset(dataset)
```

### 2. Repository Pattern
Separates data access logic from business logic:
```python
# Repository handles SQL
class DatasetRepository:
    def get_dataset_by_fqn(self, fqn: str):
        return self.db.query(Dataset).filter(...).first()

# Service uses repository
class DatasetService:
    def get_dataset(self, fqn: str):
        dataset = self.dataset_repo.get_dataset_by_fqn(fqn)
        if not dataset:
            raise HTTPException(404)
        return dataset
```

### 3. Strategy Pattern (for cycle detection)
```python
class LineageValidator:
    def would_create_cycle(self, upstream, downstream):
        # Strategy: Use DFS to detect cycles
        graph = self._build_adjacency_list()
        return self._has_path_dfs(graph, downstream, upstream)
```

## Error Handling Strategy

```
┌─────────────────────────────────────────┐
│  Validation Errors (Pydantic)           │
│  → 422 Unprocessable Entity             │
└─────────────────────────────────────────┘
           ↓
┌─────────────────────────────────────────┐
│  Business Logic Errors (Service)        │
│  → 400 Bad Request (cycle)              │
│  → 404 Not Found                        │
│  → 409 Conflict (duplicate)             │
└─────────────────────────────────────────┘
           ↓
┌─────────────────────────────────────────┐
│  Database Errors (SQLAlchemy)           │
│  → 500 Internal Server Error            │
└─────────────────────────────────────────┘
```

## Scalability Considerations

### Current Implementation
- Single MySQL instance
- Connection pooling (10 + 20 overflow)
- Indexed queries for fast searches
- Suitable for: ~100K datasets, ~1M lineage edges

### Future Enhancements (if needed)
1. **Caching Layer** (Redis)
   - Cache frequently accessed datasets
   - Cache lineage subgraphs
   
2. **Read Replicas**
   - Separate read/write databases
   - Search queries go to replicas
   
3. **Graph Database** (Neo4j)
   - More efficient lineage queries
   - Better for complex graph operations
   
4. **Async Processing**
   - Background job for lineage validation
   - Queue system for bulk operations

## Testing Strategy

```
Unit Tests → Repository methods
    ↓
Integration Tests → Service + Repository
    ↓
API Tests → Full request/response cycle
    ↓
End-to-End Tests → Docker environment
```

See `tests/test_api.py` for examples.

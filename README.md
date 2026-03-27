# Metadata Service API

A production-grade metadata service for data governance platforms. Manages dataset metadata, columns, and lineage relationships with cycle detection.

## Architecture Overview

### **Clean Architecture Pattern**
```
┌─────────────────────────────────────────┐
│         API Layer (FastAPI)             │  ← HTTP endpoints
├─────────────────────────────────────────┤
│       Service Layer (Business Logic)    │  ← Validation, cycle detection
├─────────────────────────────────────────┤
│     Repository Layer (Data Access)      │  ← Database queries
├─────────────────────────────────────────┤
│      Models Layer (SQLAlchemy ORM)      │  ← Database schema
└─────────────────────────────────────────┘
```

### **Key Design Decisions**

#### 1. **FQN as Primary Key**
- Used Fully Qualified Name (FQN) as natural primary key
- Format: `connection.database.schema.table`
- Ensures uniqueness and easy identification
- Indexed components for efficient searching

#### 2. **Cycle Detection Algorithm**
- Implements DFS (Depth-First Search) for cycle detection
- Time Complexity: O(V + E) where V = datasets, E = lineage edges
- Validates before creating lineage to maintain DAG (Directed Acyclic Graph)
- Prevents impossible relationships like: A → B → C → A

#### 3. **Priority-Based Search**
- Multi-field search with ranking:
  1. **Table name** (Priority 1) - Most specific
  2. **Column name** (Priority 2) - Field-level match
  3. **Schema name** (Priority 3) - Container level
  4. **Database name** (Priority 4) - Highest level
- Uses SQL `CASE` statement for efficient priority scoring
- Single query execution with `ORDER BY priority`

#### 4. **Database Design**
```sql
datasets (fqn PK, connection, database, schema, table, source_system)
         ↓
dataset_columns (dataset_fqn FK, column_name, column_type) [Composite PK]
         ↓
lineage (upstream_fqn FK, downstream_fqn FK) [Composite PK]
```
- Cascade deletes ensure referential integrity
- Indexes on all searchable fields
- Foreign key constraints prevent orphaned records

#### 5. **Dependency Injection Pattern**
- FastAPI's `Depends()` for database sessions
- Ensures proper connection management
- Automatic session cleanup after requests

##  Getting Started

### **Prerequisites**
- Docker & Docker Compose
- No local Python installation needed!

### **Quick Start**

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd metadata-service

# 2. Start the services (API + MySQL)
docker-compose up -d

# 3. Check health
curl http://localhost:8000/health

# 4. View API documentation
# Open browser: http://localhost:8000/docs
```

That's it! The application will:
- ✅ Start MySQL database
- ✅ Run migrations automatically
- ✅ Start FastAPI server on port 8000

### **Stopping the Services**
```bash
docker-compose down

# To remove data volumes as well:
docker-compose down -v
```

## 📚 API Endpoints

### **1. Create Dataset**
```bash
POST /datasets/
Content-Type: application/json

{
  "fqn": "snowflake_prod.sales.public.orders",
  "source_system": "PostgreSQL",
  "columns": [
    {"name": "order_id", "type": "INT"},
    {"name": "customer_id", "type": "INT"},
    {"name": "order_date", "type": "TIMESTAMP"}
  ]
}
```

### **2. Get Dataset with Lineage**
```bash
GET /datasets/snowflake_prod.sales.public.orders
```

Response:
```json
{
  "fqn": "snowflake_prod.sales.public.orders",
  "connection_name": "snowflake_prod",
  "database_name": "sales",
  "schema_name": "public",
  "table_name": "orders",
  "source_system": "PostgreSQL",
  "columns": [...],
  "upstream": [],
  "downstream": ["snowflake_prod.bi_team.silver.orders_clean"]
}
```

### **3. Create Lineage**
```bash
POST /datasets/lineage
Content-Type: application/json

{
  "upstream_fqn": "snowflake_prod.sales.public.orders",
  "downstream_fqn": "snowflake_prod.bi_team.silver.orders_clean"
}
```

**Cycle Detection Example:**
If you try to create: `C → A` when `A → B → C` already exists:
```json
{
  "detail": "Cannot create lineage: would create a cycle. 'A' is already downstream of 'C' through existing lineage paths."
}
```

### **4. Search Datasets**
```bash
GET /datasets/?q=order

# Finds datasets matching:
# - Table name: orders, customer_orders
# - Column names: order_id, order_date
# - Schema names: order_processing
# - Database names: orders_db
```

Response:
```json
{
  "results": [
    {
      "fqn": "...",
      "table_name": "orders",  // ← Matched first (Priority 1)
      "columns": [...],
      "upstream": [...],
      "downstream": [...]
    },
    {
      "fqn": "...",
      "table_name": "customers",
      "columns": [
        {"name": "order_id", ...}  // ← Matched second (Priority 2)
      ],
      ...
    }
  ],
  "total": 2
}
```

## 🧪 Testing the API

### **Complete Test Scenario**

```bash
# 1. Create bronze layer dataset
curl -X POST http://localhost:8000/datasets/ \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "snowflake_prod.bi_team.bronze.orders_raw",
    "source_system": "MySQL",
    "columns": [
      {"name": "order_id", "type": "INT"},
      {"name": "raw_data", "type": "JSON"}
    ]
  }'

# 2. Create silver layer dataset
curl -X POST http://localhost:8000/datasets/ \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "snowflake_prod.bi_team.silver.orders_clean",
    "source_system": "PostgreSQL",
    "columns": [
      {"name": "order_id", "type": "INT"},
      {"name": "customer_id", "type": "INT"},
      {"name": "cleaned_at", "type": "TIMESTAMP"}
    ]
  }'

# 3. Create gold layer dataset
curl -X POST http://localhost:8000/datasets/ \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "snowflake_prod.bi_team.gold.orders_aggregated",
    "source_system": "PostgreSQL",
    "columns": [
      {"name": "date", "type": "DATE"},
      {"name": "total_orders", "type": "INT"}
    ]
  }'

# 4. Create lineage: bronze → silver
curl -X POST http://localhost:8000/datasets/lineage \
  -H "Content-Type: application/json" \
  -d '{
    "upstream_fqn": "snowflake_prod.bi_team.bronze.orders_raw",
    "downstream_fqn": "snowflake_prod.bi_team.silver.orders_clean"
  }'

# 5. Create lineage: silver → gold
curl -X POST http://localhost:8000/datasets/lineage \
  -H "Content-Type: application/json" \
  -d '{
    "upstream_fqn": "snowflake_prod.bi_team.silver.orders_clean",
    "downstream_fqn": "snowflake_prod.bi_team.gold.orders_aggregated"
  }'

# 6. Try to create cycle: gold → bronze (SHOULD FAIL!)
curl -X POST http://localhost:8000/datasets/lineage \
  -H "Content-Type: application/json" \
  -d '{
    "upstream_fqn": "snowflake_prod.bi_team.gold.orders_aggregated",
    "downstream_fqn": "snowflake_prod.bi_team.bronze.orders_raw"
  }'

# Expected: 400 Bad Request with cycle detection message

# 7. Search for "order"
curl "http://localhost:8000/datasets/?q=order"

# 8. Get specific dataset with lineage
curl http://localhost:8000/datasets/snowflake_prod.bi_team.silver.orders_clean
```

## 🛠️ Development

### **Local Development (without Docker)**

```bash
# 1. Install Poetry
pip install poetry

# 2. Install dependencies
poetry install

# 3. Start MySQL locally
# Update .env with your local MySQL URL

# 4. Run migrations
poetry run alembic upgrade head

# 5. Start development server
poetry run uvicorn app.main:app --reload
```

### **Pre-commit Hooks**

```bash
# Install pre-commit
poetry run pre-commit install

# Run manually
poetry run pre-commit run --all-files
```

The hooks will automatically:
- Format code with Black
- Lint with Ruff
- Check YAML files
- Remove trailing whitespace

### **Running Migrations**

```bash
# Create a new migration
poetry run alembic revision --autogenerate -m "description"

# Apply migrations
poetry run alembic upgrade head

# Rollback one migration
poetry run alembic downgrade -1
```

## 📁 Project Structure

```
metadata-service/
├── app/
│   ├── api/                    # API endpoints
│   │   └── datasets.py         # Dataset routes
│   ├── core/                   # Core configuration
│   │   └── config.py           # Settings
│   ├── db/                     # Database setup
│   │   └── session.py          # SQLAlchemy session
│   ├── models/                 # ORM models
│   │   └── dataset.py          # Dataset, Column, Lineage models
│   ├── repositories/           # Data access layer
│   │   └── dataset_repository.py
│   ├── schemas/                # Pydantic schemas
│   │   └── dataset.py          # Request/response models
│   ├── services/               # Business logic
│   │   └── dataset_service.py  # Cycle detection, orchestration
│   └── main.py                 # FastAPI app initialization
├── alembic/                    # Database migrations
│   ├── versions/
│   │   └── 001_initial_migration.py
│   └── env.py
├── docker-compose.yml          # Container orchestration
├── Dockerfile                  # API container
├── pyproject.toml              # Dependencies
├── .env                        # Environment variables
├── .pre-commit-config.yaml     # Code quality hooks
└── README.md
```

## 🔍 Technology Stack

| Component | Technology | Reason |
|-----------|-----------|---------|
| **Framework** | FastAPI | High performance, async support, auto-docs |
| **Database** | MySQL 8.0 | Required by challenge specs |
| **ORM** | SQLAlchemy 2.0 | Powerful ORM with relationship management |
| **Migrations** | Alembic | Official SQLAlchemy migration tool |
| **Validation** | Pydantic v2 | Type-safe request/response validation |
| **Container** | Docker Compose | Easy local development setup |
| **Dependencies** | Poetry | Modern Python dependency management |
| **Code Quality** | Black + Ruff | Automatic formatting and linting |

## 🎯 Features Implemented

✅ **Core Requirements**
- Add dataset metadata with FQN as primary key
- Lineage tracking (dataset-to-dataset)
- Cycle detection with meaningful error messages
- Priority-based search (table > column > schema > database)

✅ **Additional Features**
- Comprehensive API documentation (Swagger/ReDoc)
- Health check endpoint
- Global exception handling
- Database connection pooling
- Automatic migrations on startup
- Pre-commit hooks for code quality
- Type hints throughout codebase
- Detailed comments for maintainability

## 🔒 Error Handling

The API returns appropriate HTTP status codes:

| Status | Scenario |
|--------|----------|
| `201 Created` | Dataset/lineage successfully created |
| `200 OK` | Successful query |
| `400 Bad Request` | Cycle detected in lineage |
| `404 Not Found` | Dataset not found |
| `409 Conflict` | Duplicate dataset/lineage |
| `422 Unprocessable Entity` | Invalid request data |
| `500 Internal Server Error` | Database/server error |

## 📊 Performance Considerations

- **Indexes**: Created on all searchable fields (FQN, connection, database, schema, table, column names)
- **Connection Pooling**: Configured with 10 base connections + 20 overflow
- **Eager Loading**: Uses `joinedload` to prevent N+1 queries
- **Efficient Search**: Single SQL query with priority scoring
- **Cascade Deletes**: Database-level referential integrity

## 🧩 Algorithm Details

### **Cycle Detection (DFS-based)**

```python
def would_create_cycle(upstream, downstream):
    """
    Check if adding edge (upstream → downstream) creates a cycle.
    
    Logic: If path exists from downstream to upstream,
           then adding upstream → downstream creates a cycle.
    
    Example:
        Existing: A → B → C
        Candidate: C → A
        
        Check: Is there path from C to A? 
               C → (no path) → A 
        But wait: A → B → C means A is already downstream of C!
        
        So we check: Is there path from C to A?
                     No direct, but transitively YES (reverse)
        
        Actually: Check if downstream can reach upstream.
                  If C (downstream) can reach A (upstream) via any path,
                  then A → C would complete a cycle.
    
    Time: O(V + E) where V = datasets, E = lineage edges
    Space: O(V) for visited set
    """
```

##  Contributing

1. Install pre-commit hooks: `poetry run pre-commit install`
2. Make changes
3. Run tests: `poetry run pytest` (if tests added)
4. Commit (hooks will auto-format)
5. Submit PR





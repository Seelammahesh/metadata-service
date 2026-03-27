"""
Example test file for the metadata service.
Run with: poetry run pytest
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.session import Base, get_db

# Test database URL (SQLite for testing)
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///./test.db"

# Create test engine
engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    """Override database dependency for testing"""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


# Override the dependency
app.dependency_overrides[get_db] = override_get_db

# Create test client
client = TestClient(app)


@pytest.fixture(scope="function", autouse=True)
def setup_database():
    """Create and drop test database for each test"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_health_check():
    """Test health check endpoint"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_create_dataset():
    """Test creating a dataset"""
    response = client.post(
        "/datasets/",
        json={
            "fqn": "test_conn.test_db.test_schema.test_table",
            "source_system": "MySQL",
            "columns": [
                {"name": "id", "type": "INT"},
                {"name": "name", "type": "VARCHAR"},
            ],
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["fqn"] == "test_conn.test_db.test_schema.test_table"
    assert data["source_system"] == "MySQL"
    assert len(data["columns"]) == 2


def test_create_duplicate_dataset():
    """Test creating duplicate dataset returns conflict"""
    dataset_data = {
        "fqn": "test_conn.test_db.test_schema.test_table",
        "source_system": "MySQL",
        "columns": [{"name": "id", "type": "INT"}],
    }

    # Create first time
    response1 = client.post("/datasets/", json=dataset_data)
    assert response1.status_code == 201

    # Try to create again
    response2 = client.post("/datasets/", json=dataset_data)
    assert response2.status_code == 409


def test_get_dataset():
    """Test getting a dataset"""
    # Create dataset first
    client.post(
        "/datasets/",
        json={
            "fqn": "test_conn.test_db.test_schema.test_table",
            "source_system": "PostgreSQL",
            "columns": [{"name": "id", "type": "INT"}],
        },
    )

    # Get dataset
    response = client.get("/datasets/test_conn.test_db.test_schema.test_table")
    assert response.status_code == 200
    data = response.json()
    assert data["fqn"] == "test_conn.test_db.test_schema.test_table"
    assert data["upstream"] == []
    assert data["downstream"] == []


def test_get_nonexistent_dataset():
    """Test getting non-existent dataset returns 404"""
    response = client.get("/datasets/nonexistent.dataset.name.table")
    assert response.status_code == 404


def test_create_lineage():
    """Test creating lineage relationship"""
    # Create two datasets
    client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.table1",
            "source_system": "MySQL",
            "columns": [{"name": "id", "type": "INT"}],
        },
    )
    client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.table2",
            "source_system": "MySQL",
            "columns": [{"name": "id", "type": "INT"}],
        },
    )

    # Create lineage
    response = client.post(
        "/datasets/lineage",
        json={
            "upstream_fqn": "conn.db.schema.table1",
            "downstream_fqn": "conn.db.schema.table2",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["upstream_fqn"] == "conn.db.schema.table1"
    assert data["downstream_fqn"] == "conn.db.schema.table2"


def test_cycle_detection():
    """Test that cycle detection prevents invalid lineage"""
    # Create three datasets: A → B → C
    client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.A",
            "source_system": "MySQL",
            "columns": [{"name": "id", "type": "INT"}],
        },
    )
    client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.B",
            "source_system": "MySQL",
            "columns": [{"name": "id", "type": "INT"}],
        },
    )
    client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.C",
            "source_system": "MySQL",
            "columns": [{"name": "id", "type": "INT"}],
        },
    )

    # Create A → B
    client.post(
        "/datasets/lineage",
        json={"upstream_fqn": "conn.db.schema.A", "downstream_fqn": "conn.db.schema.B"},
    )

    # Create B → C
    client.post(
        "/datasets/lineage",
        json={"upstream_fqn": "conn.db.schema.B", "downstream_fqn": "conn.db.schema.C"},
    )

    # Try to create C → A (should fail - creates cycle)
    response = client.post(
        "/datasets/lineage",
        json={"upstream_fqn": "conn.db.schema.C", "downstream_fqn": "conn.db.schema.A"},
    )
    assert response.status_code == 400
    assert "cycle" in response.json()["detail"].lower()


def test_search_datasets():
    """Test searching datasets"""
    # Create datasets
    client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.orders",
            "source_system": "MySQL",
            "columns": [
                {"name": "order_id", "type": "INT"},
                {"name": "customer_id", "type": "INT"},
            ],
        },
    )
    client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.customers",
            "source_system": "MySQL",
            "columns": [
                {"name": "customer_id", "type": "INT"},
                {"name": "name", "type": "VARCHAR"},
            ],
        },
    )

    # Search for "order"
    response = client.get("/datasets/?q=order")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    # Should find "orders" table first (priority 1)
    assert "orders" in data["results"][0]["table_name"]


def test_invalid_fqn_format():
    """Test that invalid FQN format is rejected"""
    response = client.post(
        "/datasets/",
        json={
            "fqn": "invalid.fqn",  # Only 2 parts, needs 4
            "source_system": "MySQL",
            "columns": [{"name": "id", "type": "INT"}],
        },
    )
    assert response.status_code == 422


def test_invalid_source_system():
    """Test that invalid source system is rejected"""
    response = client.post(
        "/datasets/",
        json={
            "fqn": "conn.db.schema.table",
            "source_system": "InvalidDB",  # Not in allowed list
            "columns": [{"name": "id", "type": "INT"}],
        },
    )
    assert response.status_code == 422

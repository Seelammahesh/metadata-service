# 🚀 QUICK START GUIDE

## Step 1: Start the Application

```bash
docker-compose up -d
```

Wait ~10 seconds for the database to be ready and migrations to run.

## Step 2: Verify it's Running

```bash
# Check health
curl http://localhost:8000/health

# View API docs in browser
open http://localhost:8000/docs
```

## Step 3: Run the Example Test Script

```bash
# This creates datasets, lineage, and tests cycle detection
./test_api.sh
```

## Step 4: Explore the API

### Create a Dataset
```bash
curl -X POST http://localhost:8000/datasets/ \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "myconnection.mydatabase.myschema.mytable",
    "source_system": "PostgreSQL",
    "columns": [
      {"name": "id", "type": "INT"},
      {"name": "name", "type": "VARCHAR"}
    ]
  }'
```

### Search Datasets
```bash
curl "http://localhost:8000/datasets/?q=mytable"
```

### Create Lineage
```bash
curl -X POST http://localhost:8000/datasets/lineage \
  -H "Content-Type: application/json" \
  -d '{
    "upstream_fqn": "source.db.schema.table1",
    "downstream_fqn": "target.db.schema.table2"
  }'
```

## That's It! 🎉

Full documentation: See README.md
Interactive API docs: http://localhost:8000/docs

## Stop the Application

```bash
docker-compose down
```

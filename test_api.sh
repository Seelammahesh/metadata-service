#!/bin/bash
# Example API calls for testing the metadata service
# Make sure the service is running: docker-compose up -d

echo "=================================="
echo "Metadata Service API Test Script"
echo "=================================="
echo ""

BASE_URL="http://localhost:8000"

echo "1. Health Check"
curl -s -X GET "$BASE_URL/health" | jq .
echo -e "\n"

echo "2. Create Bronze Layer Dataset"
curl -s -X POST "$BASE_URL/datasets/" \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "snowflake_prod.bi_team.bronze.orders_raw",
    "source_system": "MySQL",
    "columns": [
      {"name": "order_id", "type": "INT"},
      {"name": "customer_id", "type": "INT"},
      {"name": "raw_data", "type": "JSON"},
      {"name": "ingested_at", "type": "TIMESTAMP"}
    ]
  }' | jq .
echo -e "\n"

echo "3. Create Silver Layer Dataset"
curl -s -X POST "$BASE_URL/datasets/" \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "snowflake_prod.bi_team.silver.orders_clean",
    "source_system": "PostgreSQL",
    "columns": [
      {"name": "order_id", "type": "INT"},
      {"name": "customer_id", "type": "INT"},
      {"name": "order_date", "type": "DATE"},
      {"name": "amount", "type": "DECIMAL"},
      {"name": "cleaned_at", "type": "TIMESTAMP"}
    ]
  }' | jq .
echo -e "\n"

echo "4. Create Gold Layer Dataset"
curl -s -X POST "$BASE_URL/datasets/" \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "snowflake_prod.bi_team.gold.orders_aggregated",
    "source_system": "PostgreSQL",
    "columns": [
      {"name": "date", "type": "DATE"},
      {"name": "total_orders", "type": "INT"},
      {"name": "total_revenue", "type": "DECIMAL"},
      {"name": "avg_order_value", "type": "DECIMAL"}
    ]
  }' | jq .
echo -e "\n"

echo "5. Create Additional Dataset (for search testing)"
curl -s -X POST "$BASE_URL/datasets/" \
  -H "Content-Type: application/json" \
  -d '{
    "fqn": "mysql_prod.ecommerce.public.customers",
    "source_system": "MySQL",
    "columns": [
      {"name": "customer_id", "type": "INT"},
      {"name": "name", "type": "VARCHAR"},
      {"name": "email", "type": "VARCHAR"},
      {"name": "order_count", "type": "INT"}
    ]
  }' | jq .
echo -e "\n"

echo "6. Create Lineage: Bronze → Silver"
curl -s -X POST "$BASE_URL/datasets/lineage" \
  -H "Content-Type: application/json" \
  -d '{
    "upstream_fqn": "snowflake_prod.bi_team.bronze.orders_raw",
    "downstream_fqn": "snowflake_prod.bi_team.silver.orders_clean"
  }' | jq .
echo -e "\n"

echo "7. Create Lineage: Silver → Gold"
curl -s -X POST "$BASE_URL/datasets/lineage" \
  -H "Content-Type: application/json" \
  -d '{
    "upstream_fqn": "snowflake_prod.bi_team.silver.orders_clean",
    "downstream_fqn": "snowflake_prod.bi_team.gold.orders_aggregated"
  }' | jq .
echo -e "\n"

echo "8. Get Dataset with Lineage (Silver Layer)"
curl -s -X GET "$BASE_URL/datasets/snowflake_prod.bi_team.silver.orders_clean" | jq .
echo -e "\n"

echo "9. Search for 'order' (should find multiple datasets)"
curl -s -X GET "$BASE_URL/datasets/?q=order" | jq .
echo -e "\n"

echo "10. Search for 'customer' (by column name)"
curl -s -X GET "$BASE_URL/datasets/?q=customer" | jq .
echo -e "\n"

echo "11. Try to create INVALID CYCLE: Gold → Bronze (SHOULD FAIL!)"
curl -s -X POST "$BASE_URL/datasets/lineage" \
  -H "Content-Type: application/json" \
  -d '{
    "upstream_fqn": "snowflake_prod.bi_team.gold.orders_aggregated",
    "downstream_fqn": "snowflake_prod.bi_team.bronze.orders_raw"
  }' | jq .
echo -e "\n"

echo "=================================="
echo "Test Script Complete!"
echo "=================================="

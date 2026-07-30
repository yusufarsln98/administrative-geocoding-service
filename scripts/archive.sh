#!/bin/bash
set -e

# --------------------------
# Configuration
# --------------------------
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TIMESTAMP=$(date +"%Y%m%d-%H%M%S")
OUTPUT_NAME="geocoding-service-offline-$TIMESTAMP.tar.gz"

# --------------------------
# Create tarball
# --------------------------
echo "Project root: $PROJECT_ROOT"
echo "Creating $OUTPUT_NAME..."

cd "$PROJECT_ROOT"

# Remove old archives just in case
rm -f geocoding-service-offline-*.tar.gz

# Tar everything, excluding database, virtual environment, and generated data
tar --exclude='./.venv' \
    --exclude='./.git' \
    --exclude='./.mypy_cache' \
    --exclude='./.ruff_cache' \
    --exclude='./data' \
    --exclude='./osm/data.osm.pbf' \
    --exclude='*.tar.gz' \
    -czf "$OUTPUT_NAME" .

echo "Done! Created $OUTPUT_NAME"

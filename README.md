# Nominatim Geocoding Service

This directory configures an offline Nominatim search database running directly in a Docker container. It uses OpenStreetMap (OSM) data to provide geocoding and reverse geocoding endpoints.

By default, it is configured with the Turkish dataset (`turkey-latest.osm.pbf`) to support local geocoding in the Odak workspace.

## Prerequisites

- Docker and Docker Compose installed and running.
- Approximately 1.5 GB of OSM data + PostgreSQL database storage (make sure you have sufficient disk space).

## Quick Start

### 1. Run the Nominatim Service

Launch the Nominatim instance using Docker Compose:

```bash
docker compose up -d
```

### 2. Monitor the Initial Import (First-time setup)

On the first boot, Nominatim will automatically initialize the PostgreSQL database and import the OSM data from [data/turkey-latest.osm.pbf](file:///home/user/coding/odak/geocoding-service/data/turkey-latest.osm.pbf).

> [!NOTE]
> This import process is CPU and disk-intensive. For Turkey's dataset, it typically takes **15 to 45 minutes** depending on your CPU and SSD speeds.

You can monitor the import progress by tailing the container logs:

```bash
docker compose logs -f
```

Look for a message indicating the import succeeded and the server is ready to accept connections (e.g., `Starting Nominatim API server...`).

## Usage & API Endpoints

Once the import completes and the service is running, it will be accessible at:
- **Base URL:** `http://localhost:8085`

You can test the endpoints in your browser or via curl:

### Health / Status Check
```bash
curl "http://localhost:8085/status"
```

### Search / Forward Geocoding
```bash
curl "http://localhost:8085/search?q=Ankara&format=json"
```

### Reverse Geocoding
```bash
curl "http://localhost:8085/reverse?lat=39.9334&lon=32.8597&format=json"
```

## Changing/Updating the Dataset

If you want to use a different geographic region:

1. Download the new `.osm.pbf` file (e.g., from [Geofabrik](https://download.geofabrik.de/)).
2. Place the file inside the [data/](file:///home/user/coding/odak/geocoding-service/data) directory.
3. Update the `PBF_PATH` variable in [docker-compose.yml](file:///home/user/coding/odak/geocoding-service/docker-compose.yml) to point to your new file name.
4. Stop the existing container and destroy its PostgreSQL database volume:
   ```bash
   docker compose down -v
   ```
5. Spin up the container again to trigger a fresh import:
   ```bash
   docker compose up -d
   ```

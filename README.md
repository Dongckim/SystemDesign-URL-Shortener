# Scalable URL Shortener

[![Python](https://img.shields.io/badge/Python-3.13-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.133-009688.svg)](https://fastapi.tiangolo.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1.svg)](https://www.mysql.com/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D.svg)](https://redis.io/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg)](https://docs.docker.com/compose/)

A production-minded URL shortener built with `FastAPI`, `MySQL`, `Redis`, and `Docker Compose`.

This project is designed as a read-heavy system and demonstrates core system design trade-offs around ID generation, caching, and redirect strategy.

## Tech Stack

- Backend: `FastAPI` + `SQLAlchemy`
- Database: `MySQL 8`
- Cache: `Redis`
- Infra: `Docker`, `Docker Compose`

## What It Does

- Create short URLs from long URLs
- Redirect short URLs to original URLs (`302 Found`)
- Cache-first lookup with Redis for low-latency reads
- Track click counts in a separate analytics table
- Provide a simple local web UI at `/`

## High-Level Architecture

```mermaid
flowchart LR
    C[Client] --> A[FastAPI App]
    A -->|Cache lookup| R[(Redis)]
    A -->|Cache miss / write| M[(MySQL)]
    A -->|302 Redirect| C
```

### Request Flow

1. `POST /shorten` stores long URL in MySQL and returns a Base62 short key.
2. `GET /{short_id}` checks Redis first.
3. On cache miss, app fetches from MySQL and warms Redis.
4. App returns `302 Found` to redirect to the original URL.

## API

- `GET /`  
  Local frontend page for manual testing

- `POST /shorten?url=<LONG_URL>`  
  Create a short URL  
  Example response:
  ```json
  { "short_url": "http://localhost:8000/FXsk" }
  ```

- `GET /{short_id}`  
  Redirect to original URL

## Quick Start (Docker)

```bash
docker compose up --build
```

Open:

- App UI: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`

Health check:

```bash
docker compose ps
```

To stop:

```bash
docker compose down
```

## Architecture Notes (Summary)

- **Read/Write profile**: read-heavy (cache effectiveness is critical)
- **ID strategy**: numeric ID + Base62 encoding for compact URL keys
- **Redirect policy**: `302` to keep requests flowing through server for analytics
- **Data model split**: mapping and analytics are separated for clearer scaling boundaries

## Current vs Future

- Current implementation updates analytics synchronously in request flow.
- For large-scale production, recommended next step is async event pipeline (e.g., Kafka/queue + batch flush).


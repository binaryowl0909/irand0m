# Transaction Processing Service

Async event processing service that receives transaction events, converts currency to USD, deduplicates, and stores results in PostgreSQL.

## How to Run

```bash
docker-compose up --build
```

The API will be available at `http://localhost:8000`.

## API Endpoints

### Submit a transaction event

```bash
curl -X POST http://localhost:8000/events \
  -H "Content-Type: application/json" \
  -d '{"id":"txn-001","user_id":"user-1","amount":150.00,"currency":"EUR","timestamp":"2026-01-15T12:00:00"}'
```

### Get user summary

```bash
curl http://localhost:8000/users/user-1/summary
```

### Get user transactions (paginated)

```bash
curl "http://localhost:8000/users/user-1/transactions?from=2026-01-01T00:00:00&to=2026-12-31T23:59:59&page=1&size=20"
```

### Get metrics

```bash
curl http://localhost:8000/metrics
```

## Running Tests

```bash
docker-compose up -d postgres
pip install -r requirements.txt
pytest -v
```

## Why Redis Streams?

Redis Streams provide a lightweight, durable message queue with built-in consumer groups and acknowledgment. For our target throughput (~100-1k events/sec), it's sufficient and avoids the operational complexity of RabbitMQ or Kafka. Redis is often already in the stack, reducing infrastructure footprint.

## Delivery Semantics: At-Least-Once

Events are acknowledged (XACK) only after successful database write. If the consumer crashes mid-processing, Redis redelivers the event. PostgreSQL's UNIQUE constraint on transaction `id` ensures duplicate writes are silently ignored, making processing effectively idempotent.

**Trade-off:** Chosen over exactly-once because distributed transactions across Redis and PostgreSQL add significant complexity for minimal benefit — the UNIQUE constraint already prevents duplicate data.

## Key Trade-off

**Monolith over microservices.** The API server and event consumer run in the same process as an asyncio background task. This simplifies deployment and debugging at the cost of independent scaling.

## What I'd Change at 10x Load

- **Separate consumer process** — split into its own service with multiple instances using Redis consumer groups for parallel processing.
- **Connection pooling** — add explicit PostgreSQL connection pool sizing.
- **Cursor-based pagination** — offset pagination degrades on large datasets; switch to keyset/cursor pagination.
- **Redis persistence** — enable AOF or switch to a dedicated broker (RabbitMQ/Kafka) for stronger durability guarantees.
- **Batch inserts** — accumulate events and INSERT in batches rather than one-by-one.

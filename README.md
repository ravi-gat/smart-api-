<<<<<<< HEAD
# Smart API Rate Limit Allocation System

Production-grade full-stack system that dynamically allocates API capacity by user tier, API priority, simulated server load, burst behavior, and a lightweight traffic-pressure predictor.

Stack:

- Backend: FastAPI
- Cache/datastore: Redis
- Frontend: React + Vite
- Containerization: Docker Compose

## Architecture

Flow:

1. A client calls `/api/login`, `/api/search`, `/api/analytics`, or `/api/payment`.
2. FastAPI dependencies read `X-User-Id` and `X-User-Type`.
3. `RateLimiterService` loads the per-user token bucket from Redis.
4. The smart allocation layer calculates dynamic refill rate and capacity from:
   - user type: `free`, `premium`, `admin`
   - API priority: `critical`, `normal`, `low`
   - simulated CPU/memory load
   - recent burst score
   - predicted near-term traffic pressure
   - weighted fair allocation
5. The service consumes a token when allowed or returns `429` with `Retry-After`.
6. Metrics and recent decisions are written to Redis.

Redis key examples:

- `user:{id}:bucket`
- `user:{id}:requests`
- `user:{id}:burst:{route}`
- `system:load`
- `metrics:counters`
- `metrics:recent_decisions`
- `traffic:{route}:recent`

## Dynamic Logic

Base algorithm: token bucket per user.

Smart allocation:

- Free users start with low quota.
- Premium users receive larger capacity and refill rates.
- Admins receive very high allocation.
- Critical APIs are protected during load spikes.
- Low priority APIs, such as analytics, are throttled first.
- High CPU/memory load reduces dynamic allocation.
- Burst detection uses a Redis sorted set per user and route.
- Traffic prediction uses recent route velocity to reduce allocation before pressure gets severe.

## Run Full Stack With Docker

```bash
docker compose up --build
```

Services:

- React dashboard: `http://localhost:5173`
- FastAPI backend: `http://localhost:8000`
- FastAPI docs: `http://localhost:8000/docs`
- Redis: `localhost:6379`

API examples:

```bash
curl -X POST http://localhost:8000/api/login \
  -H "X-User-Id: alice" \
  -H "X-User-Type: premium"

curl http://localhost:8000/api/search \
  -H "X-User-Id: bob" \
  -H "X-User-Type: free"

curl -X POST http://localhost:8000/api/analytics \
  -H "X-User-Id: bob" \
  -H "X-User-Type: free"
```

Set high load:

```bash
curl -X POST http://localhost:8000/admin/load \
  -H "Content-Type: application/json" \
  -d "{\"cpu\":0.92,\"memory\":0.88}"
```

Metrics:

```bash
curl http://localhost:8000/admin/metrics
```

Backend fallback dashboard:

```text
http://localhost:8000/dashboard
```

React dashboard:

```text
http://localhost:5173
```

The React dashboard includes:

- active request counters
- allowed/blocked totals
- block rate
- CPU and memory load controls
- route/user simulator
- burst simulator
- recent throttled request table

## Local Development

Backend only. Start Redis locally, then:

```bash
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Default Redis URL:

```text
redis://redis:6379/0
```

For local non-Docker use:

```bash
set REDIS_URL=redis://localhost:6379/0
uvicorn app.main:app --reload
```

Frontend only:

```bash
cd frontend
npm install
set VITE_API_BASE=http://localhost:8000
npm run dev
```

Open:

```text
http://localhost:5173
```

## Testing

```bash
pytest
```

Tests cover:

- token bucket consumption and blocking
- priority-based allocation
- low-priority reduction under high load
- premium critical route protection
- burst allocation reduction
- isolated buckets across multiple users

## 429 Response

When blocked:

```json
{
  "error": "Rate limit exceeded",
  "reason": "low priority throttled"
}
```

The response also includes:

```text
Retry-After: 1
```
=======
# smart-api-
A scalable REST API built with modern backend technologies, featuring secure authentication, efficient data processing, and production-ready architecture.
>>>>>>> a5ffe8092ebc7eb531ba3e80d50d0f60bd314f5a

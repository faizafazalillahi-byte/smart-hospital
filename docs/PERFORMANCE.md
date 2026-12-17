# Response time (measured)

Measured with `backend/benchmark_api.py` on: x86_64, 1 CPU(s), Python 3.12.3.

Method: the app runs in one process (FastAPI TestClient, no network) on a temporary SQLite database with the demo data. Each row is repeated several times. Median and 95th percentile are in milliseconds. Real times in a browser on a hospital network will be higher (network and rendering add to them).

| Operation | median ms | p95 ms | runs | errors |
|---|---|---|---|---|
| POST /auth/login (bcrypt) | 298.5 | 317.9 | 10 | 0 |
| GET /doctors (public list) | 8.2 | 10.6 | 50 | 0 |
| GET /doctors/{id}/slots | 4.2 | 4.7 | 50 | 0 |
| GET /queue/doctor/{id} (public summary) | 29.4 | 35.2 | 50 | 0 |
| POST /appointments (online token) | 13.4 | 16.2 | 30 | 0 |
| GET /queue/my-status (patient) | 3.5 | 4.4 | 50 | 0 |
| GET /queue/today (doctor) | 37.1 | 38.4 | 50 | 0 |
| GET /analytics/overview (admin, 7 days) | 11.5 | 19.2 | 20 | 0 |
| POST /queue/call-next (doctor) | 32.7 | 52.3 | 25 | 0 |

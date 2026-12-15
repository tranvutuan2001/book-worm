# Start the Book Worm app

Starts both backend and frontend on fixed ports (8000 and 3000).

```bash
# Stop existing processes
pkill -f "next dev" || true
pkill -f "uvicorn" || true

# Start backend
cd backend && pipenv run python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 &

# Start frontend
cd frontend && npm run dev &

# Wait for startup
sleep 3
```

**Ports:**
- Backend: http://localhost:8000
- Frontend: http://localhost:3000

**Logs:**
```bash
# View backend logs
cd backend && pipenv run python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 2>&1 | tail -f
```

**To stop:**
```bash
pkill -f "uvicorn" || true
pkill -f "next dev" || true
```
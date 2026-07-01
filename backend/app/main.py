import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.config import settings
from backend.app.database import engine, Base, run_migrations, seed_database_records, SessionLocal
from backend.app.routes import router

# Handle database reset and creation on startup
if settings.RESET_DATABASE:
    Base.metadata.drop_all(bind=engine)

Base.metadata.create_all(bind=engine)

# Run schema migrations and pre-populate standards and laboratory profiles
db = SessionLocal()
try:
    run_migrations(db)
    seed_database_records(db)
finally:
    db.close()

app = FastAPI(
    title="Astrext Water Quality AI Management System",
    description="Professional Laboratory and Environmental Monitoring System",
    version="1.1.0"
)

# Enable CORS for local single-user frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(router)

@app.get("/")
def read_root():
    return {
        "title": "Astrext Water Quality AI System API",
        "status": "online",
        "docs_url": "/docs"
    }

if __name__ == "__main__":
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=True)

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.database import engine, Base
from backend.app.routes import router

# Automatically create all SQLite database tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Water Quality AI Management System",
    description="Local Capstone Project MVP",
    version="1.0.0"
)

# Enable CORS for local single-user frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Since it's local single-user MVP, wildcards are fine
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(router)

@app.get("/")
def read_root():
    return {
        "title": "Water Quality AI System API",
        "status": "online",
        "docs_url": "/docs"
    }

if __name__ == "__main__":
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=True)

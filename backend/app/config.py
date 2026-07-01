import os
from pydantic_settings import BaseSettings

# Resolve the absolute path to backend/.env
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE_PATH = os.path.join(BASE_DIR, ".env")

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./local_data.db"
    GEMINI_API_KEY: str = ""
    RESET_DATABASE: bool = False

    class Config:
        env_file = ENV_FILE_PATH

print("ENV FILE:", ENV_FILE_PATH)
print("EXISTS:", os.path.exists(ENV_FILE_PATH))

settings = Settings()

print("API KEY FOUND:", bool(settings.GEMINI_API_KEY))
print("API KEY LENGTH:", len(settings.GEMINI_API_KEY))

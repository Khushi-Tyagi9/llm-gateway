from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "llm-gateway"
    DEBUG: bool = True
    
    # Provider Keys & Configs
    GROQ_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Redis Config
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
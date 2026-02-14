import os

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Settings(BaseModel):
    finnhub_api_key: str = os.getenv("FINNHUB_API_KEY", "")


settings = Settings()

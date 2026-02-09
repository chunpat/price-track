from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:password@127.0.0.1:3306/pricetrack?charset=utf8mb4",
    )
    user_agent: str = os.getenv(
        "USER_AGENT",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123.0 Safari/537.36",
    )
    request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "15"))
    max_pages: int = int(os.getenv("MAX_PAGES", "3"))
    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("API_PORT", "8000"))

    @property
    def monitored_paths(self) -> dict[str, str]:
        import json
        raw = os.getenv("MONITORED_PATHS", "{}")
        try:
            return json.loads(raw)
        except:
            return {}


settings = Settings()

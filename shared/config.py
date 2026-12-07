"""Central configuration, loaded from the .env file."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
ENTERPRISE_DB = os.getenv("ENTERPRISE_DB", "enterprise_db")
ACCESSLENS_DB = os.getenv("ACCESSLENS_DB", "accesslens_db")

# JWT configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_EXPIRY_MINUTES = int(
    os.getenv("JWT_EXPIRY_MINUTES", "30")
)
JWT_ALGORITHM = "HS256"
"""MySQL connection helper."""
import mysql.connector
from shared import config


def get_connection(database: str | None = None):
    """Open a MySQL connection. Pass database=None to connect without selecting one."""
    params = dict(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASSWORD,
    )
    if database:
        params["database"] = database
    return mysql.connector.connect(**params)

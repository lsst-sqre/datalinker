"""Constants for datalinker."""

__all__ = [
    "ADQL_COMPOUND_TABLE_REGEX",
    "ADQL_FOREIGN_COLUMN_REGEX",
    "ADQL_IDENTIFIER_REGEX",
    "REDIS_BACKOFF_MAX",
    "REDIS_BACKOFF_START",
    "REDIS_POOL_SIZE",
    "REDIS_POOL_TIMEOUT",
    "REDIS_RETRIES",
    "REDIS_TIMEOUT",
]

ADQL_COMPOUND_TABLE_REGEX = r"^([a-zA-Z0-9_]+\.)?[a-zA-Z0-9_.]+$"
"""ADQL table with optional prefix."""

ADQL_FOREIGN_COLUMN_REGEX = r"^([a-zA-Z0-9_]+\.){1,2}[a-zA-Z0-9_]+$"
"""ADQL table (without prefix)."""

ADQL_IDENTIFIER_REGEX = r"^[a-zA-Z0-9_]+$"
"""ADQL table (without prefix)."""

REDIS_BACKOFF_START = 0.2
"""How long (in seconds) to initially wait after a Redis failure.

Exponential backoff will be used for subsequent retries, up to
`REDIS_BACKOFF_MAX` total delay.
"""

REDIS_BACKOFF_MAX = 1.0
"""Maximum delay (in seconds) to wait after a Redis failure."""

REDIS_RETRIES = 10
"""How many times to try to connect to Redis before giving up."""

REDIS_POOL_SIZE = 25
"""Size of the Redis connection pool."""

REDIS_POOL_TIMEOUT = 30
"""Seconds to wait for a connection from the pool before giving up."""

REDIS_TIMEOUT = 5
"""Timeout in seconds for a Redis network operation (including connecting)."""

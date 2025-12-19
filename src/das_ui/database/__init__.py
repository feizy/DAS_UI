"""
Database module for DAS UI System
PostgreSQL time-series storage with TimescaleDB for constitutional compliance
"""

from .connection import DatabaseManager, get_database_manager
from .models import AlertRecord, SystemEvent, MetadataRecord
from .time_series import TimeSeriesStorage
from .migrations import run_migrations

__all__ = [
    'DatabaseManager',
    'get_database_manager',
    'AlertRecord',
    'SystemEvent',
    'MetadataRecord',
    'TimeSeriesStorage',
    'run_migrations'
]
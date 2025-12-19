"""
Database Migrations for DAS UI System
PostgreSQL schema setup and migration management
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime

from .connection import DatabaseManager
from .models import Base
from .time_series import TimeSeriesStorage

logger = logging.getLogger(__name__)


class MigrationManager:
    """Database migration manager for schema versioning"""

    def __init__(self, db_manager: DatabaseManager):
        """
        Initialize migration manager

        Args:
            db_manager: Database manager instance
        """
        self.db = db_manager
        self.migrations = {
            '001_initial_schema': self._create_initial_schema,
            '002_timescale_hypertables': self._create_timescale_hypertables,
            '003_performance_indexes': self._create_performance_indexes,
            '004_data_retention_policies': self._setup_data_retention_policies,
        }

    def run_migrations(self) -> bool:
        """
        Run all pending migrations

        Returns:
            True if successful, False otherwise
        """
        if not self.db.is_connected():
            logger.error("Database not connected - cannot run migrations")
            return False

        try:
            # Create migrations table if it doesn't exist
            self._create_migrations_table()

            # Get applied migrations
            applied_migrations = self._get_applied_migrations()

            # Run pending migrations
            for migration_id, migration_func in self.migrations.items():
                if migration_id not in applied_migrations:
                    logger.info(f"Running migration: {migration_id}")
                    success = migration_func()
                    if success:
                        self._record_migration(migration_id)
                        logger.info(f"Migration {migration_id} completed successfully")
                    else:
                        logger.error(f"Migration {migration_id} failed")
                        return False

            logger.info("All migrations completed successfully")
            return True

        except Exception as e:
            logger.error(f"Migration failed: {e}")
            return False

    def _create_migrations_table(self):
        """Create migrations tracking table"""
        with self.db.get_session() as session:
            session.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    id SERIAL PRIMARY KEY,
                    migration_id VARCHAR(50) UNIQUE NOT NULL,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            session.commit()

    def _get_applied_migrations(self) -> set:
        """Get set of applied migration IDs"""
        with self.db.get_session() as session:
            result = session.execute("SELECT migration_id FROM schema_migrations")
            return {row.migration_id for row in result}

    def _record_migration(self, migration_id: str):
        """Record migration as applied"""
        with self.db.get_session() as session:
            session.execute(
                "INSERT INTO schema_migrations (migration_id) VALUES (%s)",
                (migration_id,)
            )
            session.commit()

    def _create_initial_schema(self) -> bool:
        """Create initial database schema"""
        try:
            # Create all tables from SQLAlchemy models
            Base.metadata.create_all(self.db.engine)
            logger.info("Initial schema created successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to create initial schema: {e}")
            return False

    def _create_timescale_hypertables(self) -> bool:
        """Create TimescaleDB hypertables"""
        try:
            time_series = TimeSeriesStorage(self.db)
            return time_series.create_hypertables()

        except Exception as e:
            logger.error(f"Failed to create TimescaleDB hypertables: {e}")
            return False

    def _create_performance_indexes(self) -> bool:
        """Create additional performance indexes"""
        try:
            indexes = [
                # Alert indexes for constitutional compliance monitoring
                "CREATE INDEX IF NOT EXISTS idx_alerts_generation_latency ON alerts (generation_latency_ms) WHERE generation_latency_ms > 500",
                "CREATE INDEX IF NOT EXISTS idx_alerts_unacknowledged ON alerts (acknowledged) WHERE acknowledged = false",
                "CREATE INDEX IF NOT EXISTS idx_alerts_unresolved ON alerts (resolved) WHERE resolved = false",

                # Performance metric indexes
                "CREATE INDEX IF NOT EXISTS idx_metrics_violations ON performance_metrics (compliance_status, timestamp) WHERE compliance_status = 'violation'",
                "CREATE INDEX IF NOT EXISTS idx_metrics_latency ON performance_metrics (metric_name, value) WHERE metric_name = 'latency'",

                # Metadata indexes
                "CREATE INDEX IF NOT EXISTS idx_metadata_active ON metadata (session_id) WHERE end_time IS NULL",

                # Calibration indexes for ±2.5m accuracy requirement
                "CREATE INDEX IF NOT EXISTS idx_calibration_active ON calibration_records (calibration_status, valid_until) WHERE calibration_status = 'active'",
            ]

            for index_sql in indexes:
                with self.db.get_session() as session:
                    session.execute(index_sql)
                    session.commit()

            logger.info("Performance indexes created successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to create performance indexes: {e}")
            return False

    def _setup_data_retention_policies(self) -> bool:
        """Setup data retention policies"""
        try:
            policies = [
                # Drop old performance metrics after 90 days
                "SELECT add_retention_policy('performance_metrics', INTERVAL '90 days')",

                # Drop old system events after 180 days
                "SELECT add_retention_policy('system_events', INTERVAL '180 days')",

                # Drop old alerts after 365 days (keep for compliance)
                "SELECT add_retention_policy('alerts', INTERVAL '365 days')",
            ]

            for policy_sql in policies:
                try:
                    with self.db.get_session() as session:
                        session.execute(policy_sql)
                        session.commit()
                except Exception as e:
                    # Policies might already exist, continue with others
                    logger.warning(f"Failed to add retention policy: {e}")

            logger.info("Data retention policies setup completed")
            return True

        except Exception as e:
            logger.error(f"Failed to setup data retention policies: {e}")
            return False


def run_migrations(db_manager: Optional[DatabaseManager] = None) -> bool:
    """
    Run all database migrations

    Args:
        db_manager: Database manager instance (creates new one if None)

    Returns:
        True if successful, False otherwise
    """
    if db_manager is None:
        from .connection import get_database_manager
        db_manager = get_database_manager()

    migration_manager = MigrationManager(db_manager)
    return migration_manager.run_migrations()


def check_migration_status(db_manager: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    """
    Check migration status

    Args:
        db_manager: Database manager instance

    Returns:
        Migration status dictionary
    """
    if db_manager is None:
        from .connection import get_database_manager
        db_manager = get_database_manager()

    if not db_manager.is_connected():
        return {
            'connected': False,
            'applied_migrations': [],
            'pending_migrations': [],
            'total_migrations': 0
        }

    try:
        migration_manager = MigrationManager(db_manager)
        applied_migrations = migration_manager._get_applied_migrations()
        all_migrations = set(migration_manager.migrations.keys())
        pending_migrations = all_migrations - applied_migrations

        return {
            'connected': True,
            'applied_migrations': sorted(list(applied_migrations)),
            'pending_migrations': sorted(list(pending_migrations)),
            'total_migrations': len(all_migrations),
            'applied_count': len(applied_migrations),
            'pending_count': len(pending_migrations)
        }

    except Exception as e:
        logger.error(f"Failed to check migration status: {e}")
        return {
            'connected': False,
            'error': str(e),
            'applied_migrations': [],
            'pending_migrations': [],
            'total_migrations': 0
        }
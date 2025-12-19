"""
Database Connection Manager for DAS UI System
PostgreSQL with TimescaleDB for time-series data and constitutional compliance
"""

import logging
import time
import os
from typing import Dict, Any, Optional, List
from contextlib import contextmanager
import psycopg2
from psycopg2 import pool, sql
from psycopg2.extras import RealDictCursor, execute_values
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    PostgreSQL database manager with TimescaleDB extensions for DAS system

    Constitution Requirements:
    - 500ms alert generation and storage
    - Time-series optimized storage for real-time data
    - High-performance concurrent access
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize database connection manager

        Args:
            config: Database configuration dictionary
        """
        self.config = config or self._get_default_config()
        self.engine = None
        self.session_factory = None
        self.connection_pool = None
        self._connected = False
        self._connection_time = None

        # Performance metrics
        self._operation_count = 0
        self._total_latency = 0.0

        logger.info("Database manager initialized")

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default database configuration"""
        return {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME', 'das_ui'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD', 'password'),
            'pool_size': int(os.getenv('DB_POOL_SIZE', 10)),
            'max_overflow': int(os.getenv('DB_MAX_OVERFLOW', 20)),
            'pool_timeout': int(os.getenv('DB_POOL_TIMEOUT', 30)),
            'pool_recycle': int(os.getenv('DB_POOL_RECYCLE', 3600))
        }

    def connect(self) -> bool:
        """
        Establish database connection with constitutional compliance monitoring

        Returns:
            True if connection successful, False otherwise
        """
        start_time = time.time()

        try:
            # Create SQLAlchemy engine with optimized settings
            database_url = (
                f"postgresql://{self.config['user']}:{self.config['password']}"
                f"@{self.config['host']}:{self.config['port']}/{self.config['database']}"
            )

            self.engine = create_engine(
                database_url,
                poolclass=QueuePool,
                pool_size=self.config['pool_size'],
                max_overflow=self.config['max_overflow'],
                pool_timeout=self.config['pool_timeout'],
                pool_recycle=self.config['pool_recycle'],
                pool_pre_ping=True,  # Verify connections
                echo=False,  # Set to True for SQL debugging
                future=True
            )

            # Create session factory
            self.session_factory = sessionmaker(
                bind=self.engine,
                autoflush=False,
                expire_on_commit=False
            )

            # Test connection
            with self.get_session() as session:
                session.execute(text("SELECT 1"))

            self._connected = True
            self._connection_time = time.time()

            connection_latency = (time.time() - start_time) * 1000
            logger.info(f"Database connected successfully in {connection_latency:.2f}ms")

            # Check constitutional compliance
            if connection_latency > 1000:  # 1 second for database connection
                logger.warning(f"Database connection latency {connection_latency:.2f}ms exceeds 1s target")

            return True

        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            self._connected = False
            return False

    def disconnect(self):
        """Close database connection and cleanup resources"""
        if self.engine:
            try:
                self.engine.dispose()
                self._connected = False
                logger.info("Database disconnected successfully")
            except Exception as e:
                logger.error(f"Database disconnection error: {e}")

    @property
    def is_connected(self) -> bool:
        """Check if database is connected and responsive"""
        if not self._connected or not self.engine:
            return False

        try:
            with self.get_session() as session:
                session.execute(text("SELECT 1"))
            return True
        except:
            return False

    @contextmanager
    def get_session(self):
        """
        Get database session with automatic cleanup

        Yields:
            SQLAlchemy session object
        """
        if not self.session_factory:
            raise RuntimeError("Database not connected")

        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @contextmanager
    def get_cursor(self):
        """
        Get psycopg2 cursor for raw SQL operations

        Yields:
            psycopg2 cursor with RealDictCursor
        """
        if not self.connection_pool:
            # Create psycopg2 connection pool
            self.connection_pool = psycopg2.pool.ThreadedConnectionPool(
                minconn=1,
                maxconn=self.config['pool_size'],
                host=self.config['host'],
                port=self.config['port'],
                database=self.config['database'],
                user=self.config['user'],
                password=self.config['password']
            )

        conn = None
        cursor = None
        try:
            conn = self.connection_pool.getconn()
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            yield cursor
            conn.commit()
        except Exception:
            if conn:
                conn.rollback()
            raise
        finally:
            if cursor:
                cursor.close()
            if conn:
                self.connection_pool.putconn(conn)

    def execute_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Execute SQL query and return results

        Args:
            query: SQL query string
            params: Query parameters

        Returns:
            List of result dictionaries
        """
        start_time = time.time()

        try:
            with self.get_cursor() as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)

                results = cursor.fetchall()

            # Track performance
            latency = (time.time() - start_time) * 1000
            self._track_operation(latency)

            # Convert to list of dicts
            return [dict(row) for row in results]

        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise

    def execute_insert(self, table: str, data: Dict[str, Any]) -> bool:
        """
        Execute INSERT statement

        Args:
            table: Table name
            data: Data to insert

        Returns:
            True if successful, False otherwise
        """
        start_time = time.time()

        try:
            columns = list(data.keys())
            values = list(data.values())

            with self.get_cursor() as cursor:
                query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    sql.Identifier(table),
                    sql.SQL(', ').join(map(sql.Identifier, columns)),
                    sql.SQL(', ').join(sql.Placeholder() * len(columns))
                )
                cursor.execute(query, values)

            # Track performance
            latency = (time.time() - start_time) * 1000
            self._track_operation(latency)

            # Constitutional compliance check for alert generation
            if table == 'alerts' and latency > 500:
                logger.error(f"Alert insert latency {latency:.2f}ms violates 500ms constitutional requirement")

            return True

        except Exception as e:
            logger.error(f"Insert operation failed: {e}")
            return False

    def execute_batch_insert(self, table: str, data_list: List[Dict[str, Any]]) -> bool:
        """
        Execute batch INSERT statement for high-performance operations

        Args:
            table: Table name
            data_list: List of data dictionaries to insert

        Returns:
            True if successful, False otherwise
        """
        start_time = time.time()

        try:
            if not data_list:
                return True

            columns = list(data_list[0].keys())
            values_list = [list(data.values()) for data in data_list]

            with self.get_cursor() as cursor:
                query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    sql.Identifier(table),
                    sql.SQL(', ').join(map(sql.Identifier, columns)),
                    sql.SQL(', ').join(sql.Placeholder() * len(columns))
                )
                execute_values(cursor, query, values_list)

            # Track performance
            latency = (time.time() - start_time) * 1000
            self._track_operation(latency)

            logger.debug(f"Batch insert completed: {len(data_list)} rows in {latency:.2f}ms")
            return True

        except Exception as e:
            logger.error(f"Batch insert operation failed: {e}")
            return False

    def get_performance_stats(self) -> Dict[str, Any]:
        """
        Get database performance statistics for constitutional compliance monitoring

        Returns:
            Dictionary with performance metrics
        """
        stats = {
            'connected': self.is_connected,
            'connection_time': self._connection_time,
            'operation_count': self._operation_count,
            'average_latency_ms': self._total_latency / max(self._operation_count, 1)
        }

        if self.is_connected and self.engine:
            try:
                with self.get_session() as session:
                    # Get PostgreSQL stats
                    result = session.execute(text("""
                        SELECT
                            version() as postgresql_version,
                            pg_database_size(current_database()) as database_size_mb,
                            count(*) as active_connections
                        FROM pg_stat_activity
                        WHERE state = 'active'
                    """))
                    db_stats = result.fetchone()

                    if db_stats:
                        stats.update({
                            'postgresql_version': db_stats.postgresql_version,
                            'database_size_mb': db_stats.database_size_mb / (1024 * 1024),
                            'active_connections': db_stats.active_connections
                        })

                    # Check TimescaleDB extension
                    result = session.execute(text("""
                        SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'
                    """))
                    timescale_version = result.fetchone()
                    if timescale_version:
                        stats['timescaledb_version'] = timescale_version.extversion

            except Exception as e:
                logger.error(f"Failed to get database stats: {e}")

        return stats

    def setup_timescaledb(self) -> bool:
        """
        Setup TimescaleDB extension for time-series optimization

        Returns:
            True if setup successful, False otherwise
        """
        if not self.is_connected:
            logger.error("Database not connected - cannot setup TimescaleDB")
            return False

        try:
            with self.get_session() as session:
                # Create TimescaleDB extension
                session.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))

                # The hypertables will be created by migrations
                session.commit()

            logger.info("TimescaleDB extension setup completed")
            return True

        except Exception as e:
            logger.error(f"TimescaleDB setup failed: {e}")
            return False

    def _track_operation(self, latency_ms: float):
        """Track operation latency for performance monitoring"""
        self._operation_count += 1
        self._total_latency += latency_ms

        # Log performance warnings for constitutional compliance
        if latency_ms > 500:  # 500ms for alert operations
            logger.error(f"Database operation latency {latency_ms:.2f}ms violates 500ms constitutional requirement")
        elif latency_ms > 200:
            logger.warning(f"Database operation latency {latency_ms:.2f}ms exceeds 200ms target")


# Global database manager instance
_database_manager = None


def get_database_manager() -> DatabaseManager:
    """Get or create global database manager instance"""
    global _database_manager
    if _database_manager is None:
        _database_manager = DatabaseManager()
        _database_manager.connect()
    return _database_manager


def shutdown_database_manager():
    """Shutdown database manager and cleanup connections"""
    global _database_manager
    if _database_manager:
        _database_manager.disconnect()
        _database_manager = None
"""
Test Database Module for DAS UI System
Constitutional compliance testing for PostgreSQL time-series storage
"""

import sys
from pathlib import Path

# Add src to Python path for direct test execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
import time
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

from das_ui.database.connection import DatabaseManager, get_database_manager
from das_ui.database.models import AlertRecord, SystemEvent, PerformanceMetric
from das_ui.database.time_series import TimeSeriesStorage
from das_ui.database.migrations import MigrationManager, run_migrations


class TestDatabaseManager:
    """Test database manager functionality and constitutional compliance"""

    @pytest.fixture
    def db_config(self):
        """Test database configuration"""
        return {
            'host': 'localhost',
            'port': 5432,
            'database': 'test_das_ui',
            'user': 'test_user',
            'password': 'test_password',
            'pool_size': 5,
            'max_overflow': 10
        }

    @pytest.fixture
    def db_manager(self, db_config):
        """Create database manager for testing"""
        manager = DatabaseManager(db_config)
        manager.engine = Mock()
        manager.session_factory = Mock()
        manager._connected = True
        return manager

    def test_connection_success(self, db_config):
        """Test successful database connection"""
        with patch('das_ui.database.connection.create_engine') as mock_create_engine:
            mock_engine = Mock()
            mock_session = Mock()
            mock_create_engine.return_value = mock_engine

            manager = DatabaseManager(db_config)
            with patch.object(manager, 'get_session') as mock_get_session:
                mock_get_session.return_value.__enter__.return_value = mock_session
                mock_session.execute.return_value = None

                result = manager.connect()

                assert result is True
                assert manager.is_connected() is True

    def test_connection_failure(self, db_config):
        """Test database connection failure handling"""
        with patch('das_ui.database.connection.create_engine') as mock_create_engine:
            mock_create_engine.side_effect = Exception("Connection failed")

            manager = DatabaseManager(db_config)
            result = manager.connect()

            assert result is False
            assert manager.is_connected() is False

    def test_get_session_context_manager(self, db_manager):
        """Test database session context manager"""
        mock_session = Mock()

        with patch.object(db_manager, 'session_factory') as mock_factory:
            mock_factory.return_value = mock_session

            with db_manager.get_session() as session:
                assert session == mock_session
                session.commit.assert_called_once()

    def test_session_rollback_on_error(self, db_manager):
        """Test session rollback on error"""
        mock_session = Mock()

        with patch.object(db_manager, 'session_factory') as mock_factory:
            mock_factory.return_value = mock_session
            mock_session.commit.side_effect = Exception("Database error")

            with pytest.raises(Exception):
                with db_manager.get_session() as session:
                    raise Exception("Test error")

            mock_session.rollback.assert_called_once()

    def test_execute_query(self, db_manager):
        """Test SQL query execution"""
        mock_cursor = Mock()
        mock_cursor.fetchall.return_value = [
            {'id': 1, 'name': 'test1'},
            {'id': 2, 'name': 'test2'}
        ]

        with patch.object(db_manager, 'get_cursor') as mock_get_cursor:
            mock_get_cursor.return_value.__enter__.return_value = mock_cursor

            results = db_manager.execute_query("SELECT * FROM test_table")

            assert len(results) == 2
            assert results[0]['id'] == 1
            assert results[0]['name'] == 'test1'

    def test_execute_insert(self, db_manager):
        """Test SQL insert execution"""
        test_data = {'name': 'test', 'value': 123}

        with patch.object(db_manager, 'get_cursor') as mock_get_cursor:
            mock_cursor = Mock()
            mock_get_cursor.return_value.__enter__.return_value = mock_cursor

            result = db_manager.execute_insert('test_table', test_data)

            assert result is True
            mock_cursor.execute.assert_called_once()

    def test_execute_batch_insert(self, db_manager):
        """Test batch SQL insert execution"""
        test_data_list = [
            {'name': 'test1', 'value': 123},
            {'name': 'test2', 'value': 456}
        ]

        with patch.object(db_manager, 'get_cursor') as mock_get_cursor:
            mock_cursor = Mock()
            mock_get_cursor.return_value.__enter__.return_value = mock_cursor

            result = db_manager.execute_batch_insert('test_table', test_data_list)

            assert result is True

    def test_performance_tracking(self, db_manager):
        """Test performance tracking for constitutional compliance"""
        initial_count = db_manager._operation_count
        initial_latency = db_manager._total_latency

        db_manager._track_operation(150.0)  # 150ms operation

        assert db_manager._operation_count == initial_count + 1
        assert db_manager._total_latency == initial_latency + 150.0

    def test_constitutional_latency_violation_logging(self, db_manager):
        """Test that latency violations are properly logged"""
        with patch('das_ui.database.connection.logger') as mock_logger:
            db_manager._track_operation(600.0)  # 600ms exceeds 500ms requirement
            mock_logger.error.assert_called_once()

    def test_get_performance_stats(self, db_manager):
        """Test performance statistics collection"""
        db_manager._operation_count = 10
        db_manager._total_latency = 2000.0  # 200ms average

        # Mock database stats
        mock_session = Mock()
        mock_session.execute.return_value.fetchone.return_value = (
            'PostgreSQL 14.0', 1024*1024*100, 5  # version, size in bytes, connections
        )

        with patch.object(db_manager, 'get_session') as mock_get_session:
            mock_get_session.return_value.__enter__.return_value = mock_session

            stats = db_manager.get_performance_stats()

            assert stats['connected'] is True
            assert stats['operation_count'] == 10
            assert stats['average_latency_ms'] == 200.0
            assert 'postgresql_version' in stats

    def test_setup_timescaledb(self, db_manager):
        """Test TimescaleDB extension setup"""
        mock_session = Mock()
        mock_session.execute.return_value = None

        with patch.object(db_manager, 'get_session') as mock_get_session:
            mock_get_session.return_value.__enter__.return_value = mock_session

            result = db_manager.setup_timescaledb()

            assert result is True
            mock_session.execute.assert_called()


class TestTimeSeriesStorage:
    """Test time-series storage functionality"""

    @pytest.fixture
    def time_series_storage(self, db_manager):
        """Create time-series storage for testing"""
        return TimeSeriesStorage(db_manager)

    def test_store_alert_success(self, time_series_storage):
        """Test successful alert storage with constitutional compliance monitoring"""
        alert_data = {
            'session_id': 'test_session',
            'alert_type': 'threshold',
            'severity': 'high',
            'source': 'laser',
            'distance_m': 1000.0,
            'message': 'Test alert'
        }

        with patch.object(time_series_storage.db, 'execute_insert') as mock_insert:
            mock_insert.return_value = True

            start_time = time.time()
            result = time_series_storage.store_alert(alert_data)
            latency = (time.time() - start_time) * 1000

            assert result is True
            assert latency < 500  # Constitutional compliance: <500ms for alert storage
            assert 'generation_latency_ms' in alert_data

            mock_insert.assert_called_once_with('alerts', alert_data)

    def test_store_alert_constitutional_violation(self, time_series_storage):
        """Test alert storage latency violation logging"""
        alert_data = {
            'session_id': 'test_session',
            'alert_type': 'threshold',
            'severity': 'high',
            'source': 'laser',
            'distance_m': 1000.0,
            'message': 'Test alert'
        }

        with patch.object(time_series_storage.db, 'execute_insert') as mock_insert:
            with patch('das_ui.database.time_series.logger') as mock_logger:
                # Simulate slow storage
                def slow_insert(*args, **kwargs):
                    time.sleep(0.6)  # 600ms - exceeds constitutional requirement
                    return True

                mock_insert.side_effect = slow_insert

                result = time_series_storage.store_alert(alert_data)

                assert result is True
                mock_logger.error.assert_called_once()  # Should log constitutional violation

    def test_store_batch_alerts(self, time_series_storage):
        """Test batch alert storage for high performance"""
        alerts_data = [
            {
                'session_id': 'test_session',
                'alert_type': 'threshold',
                'severity': 'medium',
                'source': 'laser',
                'distance_m': 1000.0 + i,
                'message': f'Test alert {i}'
            }
            for i in range(5)
        ]

        with patch.object(time_series_storage.db, 'execute_batch_insert') as mock_batch_insert:
            mock_batch_insert.return_value = True

            start_time = time.time()
            result = time_series_storage.store_batch_alerts(alerts_data)
            latency = (time.time() - start_time) * 1000

            assert result is True
            avg_latency = latency / len(alerts_data)
            assert avg_latency < 100  # Should be much faster per alert in batch

            mock_batch_insert.assert_called_once_with('alerts', alerts_data)

    def test_get_alerts_with_filters(self, time_series_storage):
        """Test alert retrieval with time-series filters"""
        with patch.object(time_series_storage.db, 'execute_query') as mock_query:
            mock_query.return_value = [
                {
                    'id': '1',
                    'session_id': 'test_session',
                    'severity': 'high',
                    'timestamp': datetime.utcnow()
                }
            ]

            results = time_series_storage.get_alerts(
                session_id='test_session',
                severity='high',
                limit=100
            )

            assert len(results) == 1
            assert results[0]['session_id'] == 'test_session'
            assert results[0]['severity'] == 'high'

    def test_store_performance_metric_with_compliance(self, time_series_storage):
        """Test performance metric storage with constitutional compliance calculation"""
        metric_data = {
            'session_id': 'test_session',
            'metric_name': 'latency',
            'metric_type': 'realtime',
            'component': 'ui',
            'value': 80.0,
            'unit': 'ms',
            'constitutional_requirement': '<100ms',
            'threshold_value': 100.0
        }

        with patch.object(time_series_storage.db, 'execute_insert') as mock_insert:
            mock_insert.return_value = True

            result = time_series_storage.store_performance_metric(metric_data)

            assert result is True
            assert 'variance_percentage' in metric_data
            assert 'compliance_status' in metric_data

            # Should be compliant (80ms < 100ms)
            assert metric_data['compliance_status'] == 'compliant'

            mock_insert.assert_called_once_with('performance_metrics', metric_data)

    def test_get_constitutional_compliance_stats(self, time_series_storage):
        """Test constitutional compliance statistics"""
        with patch.object(time_series_storage.db, 'execute_query') as mock_query:
            # Mock alert statistics
            mock_query.side_effect = [
                [{'total_alerts': 100, 'compliant_alerts': 95, 'avg_latency_ms': 250.0,
                  'max_latency_ms': 480.0, 'p95_latency_ms': 420.0}],

                # Mock performance metrics
                [{'metric_name': 'latency', 'constitutional_requirement': '<100ms',
                  'compliant_count': 90, 'violation_count': 10, 'avg_variance_percentage': 5.0}]
            ]

            stats = time_series_storage.get_constitutional_compliance_stats()

            assert 'alert_generation' in stats
            assert 'performance_metrics' in stats

            alert_stats = stats['alert_generation']
            assert alert_stats['total_alerts'] == 100
            assert alert_stats['compliance_percentage'] == 95.0
            assert alert_stats['constitutional_requirement'] == '500ms'

    def test_cleanup_old_data(self, time_series_storage):
        """Test old data cleanup based on retention policy"""
        with patch.object(time_series_storage.db, 'execute_query') as mock_query:
            mock_query.return_value = None

            result = time_series_storage.cleanup_old_data(retention_days=30)

            assert result is True
            # Should have called delete queries for each table
            assert mock_query.call_count == 3


class TestMigrationManager:
    """Test database migration functionality"""

    @pytest.fixture
    def migration_manager(self, db_manager):
        """Create migration manager for testing"""
        return MigrationManager(db_manager)

    def test_run_migrations_success(self, migration_manager):
        """Test successful migration execution"""
        with patch.object(migration_manager, '_create_migrations_table') as mock_create_table:
            with patch.object(migration_manager, '_get_applied_migrations') as mock_applied:
                with patch.object(migration_manager, '_record_migration') as mock_record:
                    mock_create_table.return_value = None
                    mock_applied.return_value = set()  # No migrations applied
                    mock_record.return_value = None

                    with patch.object(migration_manager, '_create_initial_schema') as mock_schema:
                        mock_schema.return_value = True

                        result = migration_manager.run_migrations()

                        assert result is True
                        mock_schema.assert_called_once()
                        mock_record.assert_called_once_with('001_initial_schema')

    def test_migration_already_applied(self, migration_manager):
        """Test skipping already applied migrations"""
        with patch.object(migration_manager, '_create_migrations_table') as mock_create_table:
            with patch.object(migration_manager, '_get_applied_migrations') as mock_applied:
                mock_create_table.return_value = None
                mock_applied.return_value = {'001_initial_schema'}  # Already applied

                result = migration_manager.run_migrations()

                assert result is True

    def test_migration_failure(self, migration_manager):
        """Test migration failure handling"""
        with patch.object(migration_manager, '_create_migrations_table') as mock_create_table:
            with patch.object(migration_manager, '_get_applied_migrations') as mock_applied:
                mock_create_table.return_value = None
                mock_applied.return_value = set()

                with patch.object(migration_manager, '_create_initial_schema') as mock_schema:
                    mock_schema.return_value = False  # Migration fails

                    result = migration_manager.run_migrations()

                    assert result is False


class TestIntegration:
    """Integration tests requiring actual database"""

    @pytest.mark.integration
    def test_real_database_connection(self):
        """Test connection to real PostgreSQL database"""
        config = {
            'host': 'localhost',
            'port': 5432,
            'database': 'test_das_ui',
            'user': 'postgres',
            'password': 'password'
        }

        manager = DatabaseManager(config)

        if manager.connect():
            assert manager.is_connected() is True

            # Test basic operation
            with manager.get_session() as session:
                session.execute("SELECT 1")

            manager.disconnect()
        else:
            pytest.skip("PostgreSQL not available for integration testing")

    @pytest.mark.integration
    def test_real_time_series_operations(self):
        """Test time-series operations with real database"""
        config = {
            'host': 'localhost',
            'port': 5432,
            'database': 'test_das_ui',
            'user': 'postgres',
            'password': 'password'
        }

        manager = DatabaseManager(config)

        if not manager.connect():
            pytest.skip("PostgreSQL not available for integration testing")

        try:
            # Run migrations
            run_migrations(manager)

            # Test time-series storage
            ts_storage = TimeSeriesStorage(manager)

            # Store test alert
            alert_data = {
                'session_id': 'integration_test',
                'alert_type': 'threshold',
                'severity': 'high',
                'source': 'laser',
                'distance_m': 1000.0,
                'message': 'Integration test alert'
            }

            start_time = time.time()
            result = ts_storage.store_alert(alert_data)
            latency = (time.time() - start_time) * 1000

            assert result is True
            assert latency < 500  # Constitutional compliance

            # Retrieve alert
            alerts = ts_storage.get_alerts(session_id='integration_test')
            assert len(alerts) > 0
            assert alerts[0]['session_id'] == 'integration_test'

            # Test performance metrics
            metric_data = {
                'session_id': 'integration_test',
                'metric_name': 'latency',
                'metric_type': 'realtime',
                'component': 'ui',
                'value': 80.0,
                'unit': 'ms',
                'constitutional_requirement': '<100ms',
                'threshold_value': 100.0
            }

            result = ts_storage.store_performance_metric(metric_data)
            assert result is True

        finally:
            manager.disconnect()


def test_get_database_manager_singleton():
    """Test that get_database_manager returns singleton instance"""
    with patch('das_ui.database.connection._database_manager', None):
        manager1 = get_database_manager()
        manager2 = get_database_manager()

        # Should return the same instance
        assert manager1 is manager2


if __name__ == "__main__":
    pytest.main([__file__])
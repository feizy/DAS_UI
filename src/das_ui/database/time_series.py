"""
Time-Series Storage for DAS UI System
TimescaleDB optimization for high-performance real-time data storage and retrieval
"""

import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import asdict

from .connection import DatabaseManager
from .models import AlertRecord, SystemEvent, MetadataRecord, PerformanceMetric, CalibrationRecord

logger = logging.getLogger(__name__)


class TimeSeriesStorage:
    """
    Time-series storage manager with TimescaleDB optimization
    Constitutional requirement: 500ms alert generation and storage
    """

    def __init__(self, db_manager: DatabaseManager):
        """
        Initialize time-series storage

        Args:
            db_manager: Database manager instance
        """
        self.db = db_manager
        logger.info("Time-series storage initialized")

    def create_hypertables(self) -> bool:
        """
        Create TimescaleDB hypertables for time-series optimization

        Returns:
            True if successful, False otherwise
        """
        if not self.db.is_connected():
            logger.error("Database not connected - cannot create hypertables")
            return False

        try:
            # Create hypertables for time-series data
            hypertables = [
                ('alerts', 'timestamp', {'chunk_time_interval': '1 day'}),
                ('system_events', 'timestamp', {'chunk_time_interval': '1 day'}),
                ('performance_metrics', 'timestamp', {'chunk_time_interval': '1 hour'}),
                ('calibration_records', 'timestamp', {'chunk_time_interval': '1 week'}),
            ]

            for table, time_column, options in hypertables:
                try:
                    with self.db.get_session() as session:
                        # Check if hypertable already exists
                        result = session.execute(f"""
                            SELECT 1 FROM timescaledb_information.hypertables
                            WHERE hypertable_name = '{table}'
                        """)
                        if not result.fetchone():
                            # Create hypertable
                            query = f"""
                                SELECT create_hypertable('{table}', '{time_column}',
                                    chunk_time_interval => INTERVAL '{options["chunk_time_interval"]}')
                            """
                            session.execute(query)
                            session.commit()
                            logger.info(f"Created hypertable for {table}")

                except Exception as e:
                    logger.warning(f"Failed to create hypertable for {table}: {e}")

            # Create compression policies for data retention
            self._setup_compression_policies()

            logger.info("TimescaleDB hypertables setup completed")
            return True

        except Exception as e:
            logger.error(f"Hypertable creation failed: {e}")
            return False

    def _setup_compression_policies(self):
        """Setup compression policies for data retention and performance"""
        try:
            with self.db.get_session() as session:
                # Compress old performance metrics (older than 1 day)
                session.execute("""
                    ALTER TABLE performance_metrics SET (
                        timescaledb.compress,
                        timescaledb.compress_segmentby = 'session_id',
                        timescaledb.compress_orderby = 'timestamp DESC'
                    )
                """)

                session.execute("""
                    SELECT add_compression_policy('performance_metrics', INTERVAL '1 day')
                """)

                # Compress old system events (older than 7 days)
                session.execute("""
                    ALTER TABLE system_events SET (
                        timescaledb.compress,
                        timescaledb.compress_segmentby = 'session_id',
                        timescaledb.compress_orderby = 'timestamp DESC'
                    )
                """)

                session.execute("""
                    SELECT add_compression_policy('system_events', INTERVAL '7 days')
                """)

                session.commit()

        except Exception as e:
            logger.warning(f"Failed to setup compression policies: {e}")

    def store_alert(self, alert_data: Dict[str, Any]) -> bool:
        """
        Store alert record with constitutional compliance monitoring

        Args:
            alert_data: Alert data dictionary

        Returns:
            True if stored successfully, False otherwise
        """
        start_time = time.time()

        try:
            # Add generation latency for constitutional compliance
            alert_data['generation_latency_ms'] = (time.time() - start_time) * 1000

            success = self.db.execute_insert('alerts', alert_data)

            # Check constitutional compliance
            latency = (time.time() - start_time) * 1000
            if latency > 500:
                logger.error(f"Alert storage latency {latency:.2f}ms violates 500ms constitutional requirement")
            elif latency > 200:
                logger.warning(f"Alert storage latency {latency:.2f}ms exceeds 200ms target")

            return success

        except Exception as e:
            logger.error(f"Failed to store alert: {e}")
            return False

    def store_batch_alerts(self, alerts_data: List[Dict[str, Any]]) -> bool:
        """
        Store multiple alerts in batch for high-performance operations

        Args:
            alerts_data: List of alert data dictionaries

        Returns:
            True if stored successfully, False otherwise
        """
        start_time = time.time()

        try:
            success = self.db.execute_batch_insert('alerts', alerts_data)

            latency = (time.time() - start_time) * 1000
            avg_latency = latency / len(alerts_data) if alerts_data else latency

            logger.debug(f"Batch alert storage: {len(alerts_data)} alerts in {latency:.2f}ms "
                        f"(avg: {avg_latency:.2f}ms per alert)")

            return success

        except Exception as e:
            logger.error(f"Failed to store batch alerts: {e}")
            return False

    def get_alerts(self, session_id: Optional[str] = None,
                   start_time: Optional[datetime] = None,
                   end_time: Optional[datetime] = None,
                   severity: Optional[str] = None,
                   limit: int = 100) -> List[Dict[str, Any]]:
        """
        Retrieve alerts with time-series optimization

        Args:
            session_id: Filter by session ID
            start_time: Start time for time range
            end_time: End time for time range
            severity: Filter by severity level
            limit: Maximum number of records

        Returns:
            List of alert records
        """
        try:
            # Build time-series optimized query
            query = "SELECT * FROM alerts WHERE 1=1"
            params = {}

            if session_id:
                query += " AND session_id = %(session_id)s"
                params['session_id'] = session_id

            if start_time:
                query += " AND timestamp >= %(start_time)s"
                params['start_time'] = start_time

            if end_time:
                query += " AND timestamp <= %(end_time)s"
                params['end_time'] = end_time

            if severity:
                query += " AND severity = %(severity)s"
                params['severity'] = severity

            # Order by timestamp DESC for latest first
            query += " ORDER BY timestamp DESC LIMIT %(limit)s"
            params['limit'] = limit

            return self.db.execute_query(query, params)

        except Exception as e:
            logger.error(f"Failed to retrieve alerts: {e}")
            return []

    def store_system_event(self, event_data: Dict[str, Any]) -> bool:
        """
        Store system event record

        Args:
            event_data: Event data dictionary

        Returns:
            True if stored successfully, False otherwise
        """
        try:
            return self.db.execute_insert('system_events', event_data)

        except Exception as e:
            logger.error(f"Failed to store system event: {e}")
            return False

    def store_performance_metric(self, metric_data: Dict[str, Any]) -> bool:
        """
        Store performance metric for constitutional compliance monitoring

        Args:
            metric_data: Performance metric data

        Returns:
            True if stored successfully, False otherwise
        """
        try:
            # Calculate constitutional compliance status
            if metric_data.get('threshold_value'):
                variance = ((metric_data['value'] - metric_data['threshold_value']) /
                          metric_data['threshold_value']) * 100
                metric_data['variance_percentage'] = abs(variance)

                if variance <= 0:
                    metric_data['compliance_status'] = 'compliant'
                elif variance <= 10:
                    metric_data['compliance_status'] = 'warning'
                else:
                    metric_data['compliance_status'] = 'violation'

            return self.db.execute_insert('performance_metrics', metric_data)

        except Exception as e:
            logger.error(f"Failed to store performance metric: {e}")
            return False

    def get_performance_metrics(self, session_id: Optional[str] = None,
                               metric_name: Optional[str] = None,
                               component: Optional[str] = None,
                               start_time: Optional[datetime] = None,
                               end_time: Optional[datetime] = None,
                               limit: int = 1000) -> List[Dict[str, Any]]:
        """
        Retrieve performance metrics with time-series optimization

        Args:
            session_id: Filter by session ID
            metric_name: Filter by metric name
            component: Filter by component
            start_time: Start time for time range
            end_time: End time for time range
            limit: Maximum number of records

        Returns:
            List of performance metric records
        """
        try:
            query = """
                SELECT time_bucket('1 minute', timestamp) AS bucket,
                       metric_name, component,
                       AVG(value) as avg_value,
                       MIN(value) as min_value,
                       MAX(value) as max_value,
                       COUNT(*) as sample_count
                FROM performance_metrics WHERE 1=1
            """
            params = {}

            if session_id:
                query += " AND session_id = %(session_id)s"
                params['session_id'] = session_id

            if metric_name:
                query += " AND metric_name = %(metric_name)s"
                params['metric_name'] = metric_name

            if component:
                query += " AND component = %(component)s"
                params['component'] = component

            if start_time:
                query += " AND timestamp >= %(start_time)s"
                params['start_time'] = start_time

            if end_time:
                query += " AND timestamp <= %(end_time)s"
                params['end_time'] = end_time

            query += """
                GROUP BY bucket, metric_name, component
                ORDER BY bucket DESC
                LIMIT %(limit)s
            """
            params['limit'] = limit

            return self.db.execute_query(query, params)

        except Exception as e:
            logger.error(f"Failed to retrieve performance metrics: {e}")
            return []

    def store_session_metadata(self, metadata_data: Dict[str, Any]) -> bool:
        """
        Store session metadata

        Args:
            metadata_data: Session metadata

        Returns:
            True if stored successfully, False otherwise
        """
        try:
            return self.db.execute_insert('metadata', metadata_data)

        except Exception as e:
            logger.error(f"Failed to store session metadata: {e}")
            return False

    def get_session_metadata(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve session metadata

        Args:
            session_id: Session identifier

        Returns:
            Session metadata or None if not found
        """
        try:
            results = self.db.execute_query(
                "SELECT * FROM metadata WHERE session_id = %(session_id)s",
                {'session_id': session_id}
            )
            return results[0] if results else None

        except Exception as e:
            logger.error(f"Failed to retrieve session metadata: {e}")
            return None

    def get_constitutional_compliance_stats(self, session_id: Optional[str] = None,
                                          start_time: Optional[datetime] = None,
                                          end_time: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Get constitutional compliance statistics

        Args:
            session_id: Filter by session ID
            start_time: Start time for analysis
            end_time: End time for analysis

        Returns:
            Compliance statistics dictionary
        """
        try:
            stats = {}

            # Alert generation compliance (500ms requirement)
            alert_query = """
                SELECT
                    COUNT(*) as total_alerts,
                    COUNT(*) FILTER (WHERE generation_latency_ms <= 500) as compliant_alerts,
                    AVG(generation_latency_ms) as avg_latency_ms,
                    MAX(generation_latency_ms) as max_latency_ms,
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY generation_latency_ms) as p95_latency_ms
                FROM alerts WHERE 1=1
            """
            params = {}
            if session_id:
                alert_query += " AND session_id = %(session_id)s"
                params['session_id'] = session_id
            if start_time:
                alert_query += " AND timestamp >= %(start_time)s"
                params['start_time'] = start_time
            if end_time:
                alert_query += " AND timestamp <= %(end_time)s"
                params['end_time'] = end_time

            alert_results = self.db.execute_query(alert_query, params)
            if alert_results:
                alert_stats = alert_results[0]
                stats['alert_generation'] = {
                    'total_alerts': alert_stats['total_alerts'],
                    'compliant_alerts': alert_stats['compliant_alerts'],
                    'compliance_percentage': (alert_stats['compliant_alerts'] /
                                            max(alert_stats['total_alerts'], 1)) * 100,
                    'avg_latency_ms': alert_stats['avg_latency_ms'],
                    'max_latency_ms': alert_stats['max_latency_ms'],
                    'p95_latency_ms': alert_stats['p95_latency_ms'],
                    'constitutional_requirement': '500ms'
                }

            # Performance metrics compliance
            metric_query = """
                SELECT
                    metric_name,
                    constitutional_requirement,
                    COUNT(*) FILTER (WHERE compliance_status = 'compliant') as compliant_count,
                    COUNT(*) FILTER (WHERE compliance_status = 'violation') as violation_count,
                    AVG(variance_percentage) as avg_variance_percentage
                FROM performance_metrics WHERE constitutional_requirement IS NOT NULL
            """
            metric_params = {}
            if session_id:
                metric_query += " AND session_id = %(session_id)s"
                metric_params['session_id'] = session_id

            metric_query += " GROUP BY metric_name, constitutional_requirement"

            metric_results = self.db.execute_query(metric_query, metric_params)
            if metric_results:
                stats['performance_metrics'] = {}
                for result in metric_results:
                    total = result['compliant_count'] + result['violation_count']
                    stats['performance_metrics'][result['metric_name']] = {
                        'requirement': result['constitutional_requirement'],
                        'compliance_percentage': (result['compliant_count'] / max(total, 1)) * 100,
                        'violations': result['violation_count'],
                        'avg_variance_percentage': result['avg_variance_percentage']
                    }

            return stats

        except Exception as e:
            logger.error(f"Failed to get compliance stats: {e}")
            return {}

    def cleanup_old_data(self, retention_days: int = 30) -> bool:
        """
        Cleanup old data based on retention policy

        Args:
            retention_days: Number of days to retain data

        Returns:
            True if cleanup successful, False otherwise
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=retention_days)

            # Delete old alerts
            self.db.execute_query(
                "DELETE FROM alerts WHERE timestamp < %(cutoff_date)s",
                {'cutoff_date': cutoff_date}
            )

            # Delete old system events
            self.db.execute_query(
                "DELETE FROM system_events WHERE timestamp < %(cutoff_date)s",
                {'cutoff_date': cutoff_date}
            )

            # Delete old performance metrics
            self.db.execute_query(
                "DELETE FROM performance_metrics WHERE timestamp < %(cutoff_date)s",
                {'cutoff_date': cutoff_date}
            )

            logger.info(f"Cleaned up data older than {retention_days} days")
            return True

        except Exception as e:
            logger.error(f"Failed to cleanup old data: {e}")
            return False
"""
Database Models for DAS UI System
SQLAlchemy models for PostgreSQL with TimescaleDB time-series optimization
"""

from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, JSON, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
import uuid

Base = declarative_base()


class AlertRecord(Base):
    """
    Alert record model for time-series storage with TimescaleDB optimization
    Constitutional requirement: 500ms alert generation and storage
    """
    __tablename__ = 'alerts'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    session_id = Column(String(50), nullable=False, index=True)

    # Alert classification
    alert_type = Column(String(50), nullable=False)  # 'threshold', 'system', 'hardware'
    severity = Column(String(20), nullable=False)  # 'low', 'medium', 'high', 'critical'
    source = Column(String(100), nullable=False)  # 'laser', 'edfa', 'fpga', 'temperature'

    # Spatial information for ±2.5m accuracy requirement
    distance_m = Column(Float, nullable=False)  # Distance along fiber in meters
    latitude = Column(Float)  # GPS latitude if available
    longitude = Column(Float)  # GPS longitude if available
    accuracy_m = Column(Float, default=2.5)  # Accuracy in meters

    # Alert data
    threshold_value = Column(Float)  # Threshold that was violated
    actual_value = Column(Float)  # Actual measured value
    message = Column(Text, nullable=False)
    details = Column(JSONB)  # Additional alert details

    # Status tracking
    acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(String(100))
    acknowledged_at = Column(DateTime(timezone=True))
    resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime(timezone=True))
    resolution_notes = Column(Text)

    # Processing metrics for constitutional compliance
    generation_latency_ms = Column(Float)  # Time from detection to database storage
    processing_time_ms = Column(Float)  # Total processing time

    # Time-series indexes for TimescaleDB
    __table_args__ = (
        Index('idx_alerts_timestamp_session', 'timestamp', 'session_id'),
        Index('idx_alerts_severity_timestamp', 'severity', 'timestamp'),
        Index('idx_alerts_source_timestamp', 'source', 'timestamp'),
        Index('idx_alerts_distance_timestamp', 'distance_m', 'timestamp'),
    )

    def to_dict(self) -> Dict[str, Any]:
        """Convert alert record to dictionary"""
        return {
            'id': str(self.id),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'session_id': self.session_id,
            'alert_type': self.alert_type,
            'severity': self.severity,
            'source': self.source,
            'distance_m': self.distance_m,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'accuracy_m': self.accuracy_m,
            'threshold_value': self.threshold_value,
            'actual_value': self.actual_value,
            'message': self.message,
            'details': self.details,
            'acknowledged': self.acknowledged,
            'acknowledged_by': self.acknowledged_by,
            'acknowledged_at': self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            'resolved': self.resolved,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'resolution_notes': self.resolution_notes,
            'generation_latency_ms': self.generation_latency_ms,
            'processing_time_ms': self.processing_time_ms
        }


class SystemEvent(Base):
    """
    System event model for operational tracking and performance monitoring
    """
    __tablename__ = 'system_events'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    session_id = Column(String(50), nullable=False, index=True)

    # Event classification
    event_type = Column(String(50), nullable=False)  # 'startup', 'shutdown', 'error', 'configuration'
    component = Column(String(100), nullable=False)  # 'laser', 'edfa', 'fpga', 'ui', 'database'
    severity = Column(String(20), nullable=False)  # 'info', 'warning', 'error', 'critical'

    # Event details
    message = Column(Text, nullable=False)
    details = Column(JSONB)  # Additional event details

    # Performance metrics
    duration_ms = Column(Float)  # Event duration in milliseconds
    affected_operations = Column(Integer)  # Number of operations affected

    # Time-series indexes
    __table_args__ = (
        Index('idx_events_timestamp_session', 'timestamp', 'session_id'),
        Index('idx_events_component_timestamp', 'component', 'timestamp'),
        Index('idx_events_severity_timestamp', 'severity', 'timestamp'),
    )

    def to_dict(self) -> Dict[str, Any]:
        """Convert system event to dictionary"""
        return {
            'id': str(self.id),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'session_id': self.session_id,
            'event_type': self.event_type,
            'component': self.component,
            'severity': self.severity,
            'message': self.message,
            'details': self.details,
            'duration_ms': self.duration_ms,
            'affected_operations': self.affected_operations
        }


class MetadataRecord(Base):
    """
    Metadata record model for session and configuration tracking
    """
    __tablename__ = 'metadata'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    session_id = Column(String(50), nullable=False, index=True, unique=True)

    # Session information
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True))
    duration_seconds = Column(Float)

    # Configuration metadata
    hardware_config = Column(JSONB)  # Hardware configuration snapshot
    software_version = Column(String(50))
    user_id = Column(String(100))

    # Performance metrics
    total_samples_processed = Column(Integer)
    average_latency_ms = Column(Float)
    peak_memory_usage_mb = Column(Float)
    data_throughput_mbps = Column(Float)

    # Data quality metrics
    data_quality_score = Column(Float)  # 0.0 to 1.0
    error_count = Column(Integer, default=0)
    warning_count = Column(Integer, default=0)

    def to_dict(self) -> Dict[str, Any]:
        """Convert metadata record to dictionary"""
        return {
            'id': str(self.id),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'session_id': self.session_id,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration_seconds': self.duration_seconds,
            'hardware_config': self.hardware_config,
            'software_version': self.software_version,
            'user_id': self.user_id,
            'total_samples_processed': self.total_samples_processed,
            'average_latency_ms': self.average_latency_ms,
            'peak_memory_usage_mb': self.peak_memory_usage_mb,
            'data_throughput_mbps': self.data_throughput_mbps,
            'data_quality_score': self.data_quality_score,
            'error_count': self.error_count,
            'warning_count': self.warning_count
        }


class PerformanceMetric(Base):
    """
    Performance metric model for constitutional compliance monitoring
    Stores real-time performance data for <100ms latency requirement tracking
    """
    __tablename__ = 'performance_metrics'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    session_id = Column(String(50), nullable=False, index=True)

    # Metric identification
    metric_name = Column(String(100), nullable=False)  # 'latency', 'fps', 'memory', 'throughput'
    metric_type = Column(String(50), nullable=False)  # 'realtime', 'average', 'peak', 'minimum'
    component = Column(String(100), nullable=False)  # 'ui', 'processing', 'storage', 'network'

    # Metric values
    value = Column(Float, nullable=False)
    unit = Column(String(20))  # 'ms', 'fps', 'MB', 'Mbps'

    # Constitutional compliance tracking
    constitutional_requirement = Column(String(100))  # '<100ms', '60fps', '±2.5m', '500ms'
    compliance_status = Column(String(20))  # 'compliant', 'warning', 'violation'
    threshold_value = Column(Float)  # Constitutional threshold
    variance_percentage = Column(Float)  # Percentage variance from requirement

    # Time-series indexes
    __table_args__ = (
        Index('idx_metrics_timestamp_session', 'timestamp', 'session_id'),
        Index('idx_metrics_name_timestamp', 'metric_name', 'timestamp'),
        Index('idx_metrics_component_timestamp', 'component', 'timestamp'),
        Index('idx_metrics_compliance_timestamp', 'compliance_status', 'timestamp'),
    )

    def to_dict(self) -> Dict[str, Any]:
        """Convert performance metric to dictionary"""
        return {
            'id': str(self.id),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'session_id': self.session_id,
            'metric_name': self.metric_name,
            'metric_type': self.metric_type,
            'component': self.component,
            'value': self.value,
            'unit': self.unit,
            'constitutional_requirement': self.constitutional_requirement,
            'compliance_status': self.compliance_status,
            'threshold_value': self.threshold_value,
            'variance_percentage': self.variance_percentage
        }


class CalibrationRecord(Base):
    """
    Calibration record model for ±2.5m accuracy requirement tracking
    """
    __tablename__ = 'calibration_records'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    session_id = Column(String(50), nullable=False, index=True)

    # Calibration information
    calibration_type = Column(String(50), nullable=False)  # 'spatial', 'temporal', 'amplitude'
    reference_points = Column(JSONB)  # Reference calibration points

    # Accuracy metrics
    measured_accuracy_m = Column(Float)  # Measured accuracy in meters
    target_accuracy_m = Column(Float, default=2.5)  # Target accuracy (±2.5m)
    accuracy_variance_m = Column(Float)  # Variance from target

    # Calibration parameters
    temperature_compensation = Column(JSONB)
    fiber_length_m = Column(Float)
    refractive_index = Column(Float)

    # Status
    calibration_status = Column(String(20), default='active')  # 'active', 'expired', 'failed'
    valid_until = Column(DateTime(timezone=True))

    def to_dict(self) -> Dict[str, Any]:
        """Convert calibration record to dictionary"""
        return {
            'id': str(self.id),
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'session_id': self.session_id,
            'calibration_type': self.calibration_type,
            'reference_points': self.reference_points,
            'measured_accuracy_m': self.measured_accuracy_m,
            'target_accuracy_m': self.target_accuracy_m,
            'accuracy_variance_m': self.accuracy_variance_m,
            'temperature_compensation': self.temperature_compensation,
            'fiber_length_m': self.fiber_length_m,
            'refractive_index': self.refractive_index,
            'calibration_status': self.calibration_status,
            'valid_until': self.valid_until.isoformat() if self.valid_until else None
        }
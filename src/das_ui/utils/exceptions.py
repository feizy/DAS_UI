"""
Exception Classes for DAS UI System
Constitutional compliance error handling for <100ms latency requirement
"""

import time
import traceback
from typing import Dict, Any, Optional, List
from enum import Enum
from dataclasses import dataclass


class ErrorSeverity(Enum):
    """Error severity levels for constitutional compliance monitoring"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for systematic handling"""
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    PERFORMANCE = "performance"
    CONSTITUTIONAL = "constitutional"
    USER_INPUT = "user_input"
    CONFIGURATION = "configuration"


class DASException(Exception):
    """
    Base exception class for DAS UI system
    All custom exceptions should inherit from this class
    """

    def __init__(
        self,
        message: str,
        category: ErrorCategory = ErrorCategory.SOFTWARE,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        component: str = "unknown",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        cause: Optional[Exception] = None
    ):
        """
        Initialize DAS exception

        Args:
            message: Error message
            category: Error category
            severity: Error severity
            component: Component where error occurred
            session_id: Session identifier
            details: Additional error details
            cause: Original exception that caused this error
        """
        super().__init__(message)
        self.message = message
        self.category = category
        self.severity = severity
        self.component = component
        self.session_id = session_id
        self.details = details or {}
        self.cause = cause
        self.timestamp = time.time()
        self.traceback_str = traceback.format_exc()

    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for logging and serialization"""
        return {
            'type': self.__class__.__name__,
            'message': self.message,
            'category': self.category.value,
            'severity': self.severity.value,
            'component': self.component,
            'session_id': self.session_id,
            'details': self.details,
            'timestamp': self.timestamp,
            'traceback': self.traceback_str,
            'cause': str(self.cause) if self.cause else None
        }


class ConstitutionalViolationError(DASException):
    """
    Exception raised when constitutional requirements are violated
    Critical for system compliance monitoring
    """

    def __init__(
        self,
        requirement: str,
        actual_value: float,
        target_value: float,
        component: str,
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize constitutional violation error

        Args:
            requirement: Constitutional requirement that was violated
            actual_value: Actual measured value
            target_value: Target constitutional value
            component: Component where violation occurred
            session_id: Session identifier
            details: Additional violation details
        """
        message = (
            f"Constitutional requirement violated: {requirement}. "
            f"Actual: {actual_value}, Target: {target_value}"
        )

        super().__init__(
            message=message,
            category=ErrorCategory.CONSTITUTIONAL,
            severity=ErrorSeverity.CRITICAL,
            component=component,
            session_id=session_id,
            details={
                'requirement': requirement,
                'actual_value': actual_value,
                'target_value': target_value,
                'variance': actual_value - target_value,
                'variance_percentage': ((actual_value - target_value) / target_value) * 100,
                **(details or {})
            }
        )

        self.requirement = requirement
        self.actual_value = actual_value
        self.target_value = target_value


class PerformanceViolationError(DASException):
    """
    Exception raised when performance requirements are violated
    Used for <100ms latency and 60fps rendering monitoring
    """

    def __init__(
        self,
        operation: str,
        actual_latency_ms: float,
        target_latency_ms: float,
        component: str,
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize performance violation error

        Args:
            operation: Operation that violated performance requirement
            actual_latency_ms: Actual measured latency in milliseconds
            target_latency_ms: Target latency in milliseconds
            component: Component where violation occurred
            session_id: Session identifier
            details: Additional performance details
        """
        message = (
            f"Performance requirement violated: {operation}. "
            f"Actual latency: {actual_latency_ms:.2f}ms, Target: {target_latency_ms:.2f}ms"
        )

        super().__init__(
            message=message,
            category=ErrorCategory.PERFORMANCE,
            severity=ErrorSeverity.HIGH,
            component=component,
            session_id=session_id,
            details={
                'operation': operation,
                'actual_latency_ms': actual_latency_ms,
                'target_latency_ms': target_latency_ms,
                'variance_ms': actual_latency_ms - target_latency_ms,
                **(details or {})
            }
        )

        self.operation = operation
        self.actual_latency_ms = actual_latency_ms
        self.target_latency_ms = target_latency_ms


class HardwareInterfaceError(DASException):
    """Exception raised for hardware interface communication errors"""

    def __init__(
        self,
        interface_type: str,
        operation: str,
        error_code: Optional[str] = None,
        component: str = "hardware_interface",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"Hardware interface error: {interface_type} - {operation}"
        if error_code:
            message += f" (Error code: {error_code})"

        super().__init__(
            message=message,
            category=ErrorCategory.HARDWARE,
            severity=ErrorSeverity.HIGH,
            component=component,
            session_id=session_id,
            details={
                'interface_type': interface_type,
                'operation': operation,
                'error_code': error_code,
                **(details or {})
            }
        )

        self.interface_type = interface_type
        self.operation = operation
        self.error_code = error_code


class DataProcessingError(DASException):
    """Exception raised during signal processing operations"""

    def __init__(
        self,
        processing_step: str,
        data_shape: Optional[tuple] = None,
        component: str = "data_processor",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"Data processing error in step: {processing_step}"
        if data_shape:
            message += f" (Data shape: {data_shape})"

        super().__init__(
            message=message,
            category=ErrorCategory.SOFTWARE,
            severity=ErrorSeverity.MEDIUM,
            component=component,
            session_id=session_id,
            details={
                'processing_step': processing_step,
                'data_shape': data_shape,
                **(details or {})
            }
        )

        self.processing_step = processing_step
        self.data_shape = data_shape


class NetworkCommunicationError(DASException):
    """Exception raised for network communication failures"""

    def __init__(
        self,
        service: str,
        operation: str,
        endpoint: Optional[str] = None,
        status_code: Optional[int] = None,
        component: str = "network",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"Network communication error: {service} - {operation}"
        if endpoint:
            message += f" (Endpoint: {endpoint})"
        if status_code:
            message += f" (Status: {status_code})"

        super().__init__(
            message=message,
            category=ErrorCategory.NETWORK,
            severity=ErrorSeverity.HIGH,
            component=component,
            session_id=session_id,
            details={
                'service': service,
                'operation': operation,
                'endpoint': endpoint,
                'status_code': status_code,
                **(details or {})
            }
        )


class ConfigurationError(DASException):
    """Exception raised for configuration-related errors"""

    def __init__(
        self,
        config_file: str,
        parameter: str,
        invalid_value: Any,
        expected_type: Optional[str] = None,
        component: str = "configuration",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"Configuration error in {config_file}: parameter '{parameter}'"
        message += f" has invalid value '{invalid_value}'"
        if expected_type:
            message += f" (expected type: {expected_type})"

        super().__init__(
            message=message,
            category=ErrorCategory.CONFIGURATION,
            severity=ErrorSeverity.MEDIUM,
            component=component,
            session_id=session_id,
            details={
                'config_file': config_file,
                'parameter': parameter,
                'invalid_value': str(invalid_value),
                'expected_type': expected_type,
                **(details or {})
            }
        )


class MemoryAllocationError(DASException):
    """Exception raised for memory allocation failures"""

    def __init__(
        self,
        requested_size: int,
        available_size: Optional[int] = None,
        allocation_type: str = "general",
        component: str = "memory_manager",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"Memory allocation failed: requested {requested_size} bytes"
        if available_size:
            message += f", {available_size} bytes available"

        super().__init__(
            message=message,
            category=ErrorCategory.PERFORMANCE,
            severity=ErrorSeverity.HIGH,
            component=component,
            session_id=session_id,
            details={
                'requested_size': requested_size,
                'available_size': available_size,
                'allocation_type': allocation_type,
                **(details or {})
            }
        )


class RenderingError(DASException):
    """Exception raised during visualization rendering operations"""

    def __init__(
        self,
        render_operation: str,
        frame_count: Optional[int] = None,
        fps_target: Optional[float] = None,
        component: str = "renderer",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"Rendering error in operation: {render_operation}"
        if frame_count:
            message += f" (Frame: {frame_count})"
        if fps_target:
            message += f" (Target FPS: {fps_target})"

        super().__init__(
            message=message,
            category=ErrorCategory.SOFTWARE,
            severity=ErrorSeverity.HIGH,
            component=component,
            session_id=session_id,
            details={
                'render_operation': render_operation,
                'frame_count': frame_count,
                'fps_target': fps_target,
                **(details or {})
            }
        )


class ValidationError(DASException):
    """Exception raised for data validation errors"""

    def __init__(
        self,
        field_name: str,
        value: Any,
        validation_rule: str,
        component: str = "validator",
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"Validation error: field '{field_name}' with value '{value}'"
        message += f" violates rule: {validation_rule}"

        super().__init__(
            message=message,
            category=ErrorCategory.USER_INPUT,
            severity=ErrorSeverity.LOW,
            component=component,
            session_id=session_id,
            details={
                'field_name': field_name,
                'value': str(value),
                'validation_rule': validation_rule,
                **(details or {})
            }
        )


@dataclass
class ErrorContext:
    """Context information for error reporting and analysis"""
    session_id: str
    component: str
    operation: str
    user_action: Optional[str] = None
    system_state: Optional[Dict[str, Any]] = None
    performance_metrics: Optional[Dict[str, Any]] = None
    hardware_status: Optional[Dict[str, Any]] = None


class ErrorCollector:
    """
    Collects and manages errors for analysis and constitutional compliance monitoring
    """

    def __init__(self, max_errors: int = 1000):
        """
        Initialize error collector

        Args:
            max_errors: Maximum number of errors to store in memory
        """
        self.max_errors = max_errors
        self.errors: List[DASException] = []
        self.error_counts: Dict[str, int] = {}
        self.violation_counts: Dict[str, int] = {}

    def add_error(self, error: DASException, context: Optional[ErrorContext] = None):
        """
        Add error to collector

        Args:
            error: Exception to add
            context: Error context information
        """
        # Add error details if context provided
        if context:
            error.details.update({
                'session_id': context.session_id,
                'component': context.component,
                'operation': context.operation,
                'user_action': context.user_action,
                'system_state': context.system_state,
                'performance_metrics': context.performance_metrics,
                'hardware_status': context.hardware_status
            })

        # Store error
        self.errors.append(error)

        # Maintain max size
        if len(self.errors) > self.max_errors:
            self.errors.pop(0)

        # Update counts
        error_key = f"{error.__class__.__name__}:{error.component}"
        self.error_counts[error_key] = self.error_counts.get(error_key, 0) + 1

        # Track constitutional violations
        if isinstance(error, ConstitutionalViolationError):
            violation_key = f"{error.requirement}:{error.component}"
            self.violation_counts[violation_key] = self.violation_counts.get(violation_key, 0) + 1

    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of collected errors"""
        if not self.errors:
            return {
                'total_errors': 0,
                'error_counts': {},
                'constitutional_violations': 0,
                'violation_counts': {},
                'severity_distribution': {},
                'category_distribution': {}
            }

        severity_dist = {}
        category_dist = {}

        for error in self.errors:
            # Count by severity
            severity_key = error.severity.value
            severity_dist[severity_key] = severity_dist.get(severity_key, 0) + 1

            # Count by category
            category_key = error.category.value
            category_dist[category_key] = category_dist.get(category_key, 0) + 1

        return {
            'total_errors': len(self.errors),
            'error_counts': self.error_counts.copy(),
            'constitutional_violations': sum(self.violation_counts.values()),
            'violation_counts': self.violation_counts.copy(),
            'severity_distribution': severity_dist,
            'category_distribution': category_dist
        }

    def get_recent_errors(self, count: int = 10, severity: Optional[ErrorSeverity] = None) -> List[Dict[str, Any]]:
        """
        Get recent errors

        Args:
            count: Number of errors to return
            severity: Filter by severity level

        Returns:
            List of error dictionaries
        """
        errors = self.errors.copy()

        # Filter by severity if specified
        if severity:
            errors = [e for e in errors if e.severity == severity]

        # Sort by timestamp (most recent first)
        errors.sort(key=lambda e: e.timestamp, reverse=True)

        # Return requested count
        return [error.to_dict() for error in errors[:count]]

    def clear_errors(self):
        """Clear all collected errors"""
        self.errors.clear()
        self.error_counts.clear()
        self.violation_counts.clear()


# Global error collector instance
_error_collector = ErrorCollector()


def get_error_collector() -> ErrorCollector:
    """Get global error collector instance"""
    return _error_collector


def clear_error_collector():
    """Clear global error collector"""
    _error_collector.clear_errors()
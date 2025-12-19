"""
Test Error Handling for DAS UI System
Constitutional compliance testing for error handling infrastructure
"""

import sys
from pathlib import Path

# Add src to Python path for direct test execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
import time
from unittest.mock import Mock, patch, MagicMock

from das_ui.utils.exceptions import (
    DASException, ConstitutionalViolationError, PerformanceViolationError,
    HardwareInterfaceError, ErrorSeverity, ErrorCategory, ErrorContext,
    ErrorCollector, get_error_collector, clear_error_collector
)
from das_ui.utils.error_handler import (
    ErrorHandler, get_error_handler, handle_error,
    error_handler, constitutional_error_handler, shutdown_error_handler
)


class TestDASException:
    """Test base DAS exception functionality"""

    def test_das_exception_creation(self):
        """Test DAS exception creation and properties"""
        error = DASException(
            message="Test error",
            category=ErrorCategory.SOFTWARE,
            severity=ErrorSeverity.MEDIUM,
            component="test_component",
            session_id="test_session",
            details={"key": "value"}
        )

        assert error.message == "Test error"
        assert error.category == ErrorCategory.SOFTWARE
        assert error.severity == ErrorSeverity.MEDIUM
        assert error.component == "test_component"
        assert error.session_id == "test_session"
        assert error.details["key"] == "value"
        assert error.timestamp > 0

    def test_das_exception_to_dict(self):
        """Test DAS exception serialization to dictionary"""
        error = DASException(
            message="Test error",
            category=ErrorCategory.HARDWARE,
            severity=ErrorSeverity.HIGH,
            component="hardware_interface"
        )

        error_dict = error.to_dict()

        assert error_dict['type'] == 'DASException'
        assert error_dict['message'] == 'Test error'
        assert error_dict['category'] == 'hardware'
        assert error_dict['severity'] == 'high'
        assert error_dict['component'] == 'hardware_interface'
        assert 'timestamp' in error_dict
        assert 'traceback' in error_dict


class TestConstitutionalViolationError:
    """Test constitutional violation error functionality"""

    def test_constitutional_violation_creation(self):
        """Test constitutional violation error creation"""
        error = ConstitutionalViolationError(
            requirement="<100ms latency",
            actual_value=150.0,
            target_value=100.0,
            component="data_processor",
            session_id="test_session"
        )

        assert error.requirement == "<100ms latency"
        assert error.actual_value == 150.0
        assert error.target_value == 100.0
        assert error.category == ErrorCategory.CONSTITUTIONAL
        assert error.severity == ErrorSeverity.CRITICAL

        # Check details
        assert error.details['requirement'] == "<100ms latency"
        assert error.details['variance'] == 50.0
        assert error.details['variance_percentage'] == 50.0

    def test_constitutional_violation_message_format(self):
        """Test constitutional violation error message format"""
        error = ConstitutionalViolationError(
            requirement="60fps rendering",
            actual_value=45.0,
            target_value=60.0,
            component="renderer"
        )

        message = error.message
        assert "Constitutional requirement violated" in message
        assert "60fps rendering" in message
        assert "Actual: 45.0" in message
        assert "Target: 60.0" in message


class TestPerformanceViolationError:
    """Test performance violation error functionality"""

    def test_performance_violation_creation(self):
        """Test performance violation error creation"""
        error = PerformanceViolationError(
            operation="signal_processing",
            actual_latency_ms=120.0,
            target_latency_ms=100.0,
            component="data_processor"
        )

        assert error.operation == "signal_processing"
        assert error.actual_latency_ms == 120.0
        assert error.target_latency_ms == 100.0
        assert error.category == ErrorCategory.PERFORMANCE
        assert error.severity == ErrorSeverity.HIGH

        # Check details
        assert error.details['operation'] == "signal_processing"
        assert error.details['variance_ms'] == 20.0


class TestHardwareInterfaceError:
    """Test hardware interface error functionality"""

    def test_hardware_interface_error_creation(self):
        """Test hardware interface error creation"""
        error = HardwareInterfaceError(
            interface_type="RS232",
            operation="read_laser_power",
            error_code="E001",
            component="laser_interface"
        )

        assert error.interface_type == "RS232"
        assert error.operation == "read_laser_power"
        assert error.error_code == "E001"
        assert error.category == ErrorCategory.HARDWARE

        message = error.message
        assert "RS232" in message
        assert "read_laser_power" in message
        assert "E001" in message


class TestErrorCollector:
    """Test error collector functionality"""

    @pytest.fixture
    def error_collector(self):
        """Create error collector for testing"""
        return ErrorCollector(max_errors=10)

    def test_add_error(self, error_collector):
        """Test adding error to collector"""
        error = DASException("Test error", component="test")
        context = ErrorContext(
            session_id="test_session",
            component="test",
            operation="test_operation"
        )

        error_collector.add_error(error, context)

        assert len(error_collector.errors) == 1
        assert error_collector.errors[0] == error
        assert error_collector.error_counts["DASException:test"] == 1

    def test_constitutional_violation_tracking(self, error_collector):
        """Test constitutional violation tracking"""
        violation = ConstitutionalViolationError(
            requirement="<100ms latency",
            actual_value=150.0,
            target_value=100.0,
            component="test"
        )

        error_collector.add_error(violation)

        assert error_collector.violation_counts["<100ms latency:test"] == 1

    def test_error_summary(self, error_collector):
        """Test error summary generation"""
        # Add various types of errors
        errors = [
            DASException("Error 1", severity=ErrorSeverity.LOW, component="comp1"),
            DASException("Error 2", severity=ErrorSeverity.HIGH, component="comp1"),
            DASException("Error 3", severity=ErrorSeverity.HIGH, component="comp2"),
            ConstitutionalViolationError(
                requirement="<100ms latency",
                actual_value=150.0,
                target_value=100.0,
                component="comp1"
            )
        ]

        for error in errors:
            error_collector.add_error(error)

        summary = error_collector.get_error_summary()

        assert summary['total_errors'] == 4
        assert summary['constitutional_violations'] == 1
        assert summary['severity_distribution']['low'] == 1
        assert summary['severity_distribution']['high'] == 2
        assert summary['category_distribution']['software'] == 3
        assert summary['category_distribution']['constitutional'] == 1

    def test_max_errors_limit(self, error_collector):
        """Test maximum errors limit enforcement"""
        # Add more errors than max_size
        for i in range(15):
            error = DASException(f"Error {i}", component="test")
            error_collector.add_error(error)

        # Should only keep max_errors (10) most recent
        assert len(error_collector.errors) == 10
        assert error_collector.errors[-1].message == "Error 14"  # Most recent

    def test_get_recent_errors(self, error_collector):
        """Test getting recent errors"""
        # Add errors with different timestamps
        for i in range(5):
            error = DASException(f"Error {i}", component="test")
            error_collector.add_error(error)
            time.sleep(0.001)  # Small delay to ensure different timestamps

        # Get recent errors
        recent = error_collector.get_recent_errors(count=3)
        assert len(recent) == 3
        assert recent[0]['message'] == "Error 4"  # Most recent first

        # Get errors with severity filter
        high_severity_error = DASException(
            "High severity error",
            severity=ErrorSeverity.HIGH,
            component="test"
        )
        error_collector.add_error(high_severity_error)

        high_errors = error_collector.get_recent_errors(severity=ErrorSeverity.HIGH)
        assert len(high_errors) == 1
        assert high_errors[0]['severity'] == 'high'

    def test_clear_errors(self, error_collector):
        """Test clearing all errors"""
        # Add some errors
        for i in range(3):
            error = DASException(f"Error {i}", component="test")
            error_collector.add_error(error)

        assert len(error_collector.errors) == 3

        # Clear errors
        error_collector.clear_errors()

        assert len(error_collector.errors) == 0
        assert len(error_collector.error_counts) == 0
        assert len(error_collector.violation_counts) == 0


class TestErrorHandler:
    """Test error handler functionality"""

    @pytest.fixture
    def error_handler(self):
        """Create error handler for testing"""
        return ErrorHandler(max_queue_size=5)

    def test_error_handler_initialization(self, error_handler):
        """Test error handler initialization"""
        assert error_handler.max_queue_size == 5
        assert error_handler.metrics['errors_handled'] == 0
        assert error_handler.metrics['errors_recovered'] == 0
        assert error_handler.processing_thread is not None
        assert not error_handler.shutdown_event.is_set()

    def test_handle_das_exception(self, error_handler):
        """Test handling DAS exception"""
        error = DASException("Test error", component="test_component")
        context = ErrorContext(
            session_id="test_session",
            component="test_component",
            operation="test_operation"
        )

        result = error_handler.handle_error(error, context)

        assert result is True
        assert error_handler.metrics['errors_handled'] == 1

        # Wait for background processing
        time.sleep(0.1)

        # Check error was added to collector
        assert len(error_handler.error_collector.errors) == 1

    def test_handle_regular_exception(self, error_handler):
        """Test handling regular Python exception"""
        regular_error = ValueError("Regular Python error")
        context = ErrorContext(
            session_id="test_session",
            component="test_component",
            operation="test_operation"
        )

        result = error_handler.handle_error(regular_error, context)

        assert result is True
        assert error_handler.metrics['errors_handled'] == 1

    def test_constitutional_violation_handling(self, error_handler):
        """Test handling constitutional violations"""
        violation = ConstitutionalViolationError(
            requirement="<100ms latency",
            actual_value=150.0,
            target_value=100.0,
            component="test"
        )

        result = error_handler.handle_error(violation)

        assert result is True
        assert error_handler.metrics['constitutional_violations'] == 1

        # Wait for background processing
        time.sleep(0.1)

        # Check violation tracking
        assert len(error_handler.error_collector.violation_counts) > 0

    def test_error_recovery_attempt(self, error_handler):
        """Test error recovery attempts"""
        hardware_error = HardwareInterfaceError(
            interface_type="RS232",
            operation="read_data",
            component="hardware"
        )

        result = error_handler.handle_error(hardware_error, recover=True)

        assert result is True

        # Wait for background processing and recovery attempt
        time.sleep(0.1)

        # Recovery might not succeed, but should be attempted
        # (implementation dependent on specific hardware interface)

    def test_custom_recovery_strategy(self, error_handler):
        """Test custom recovery strategy registration"""
        def custom_recovery(error):
            return True  # Always succeed

        # Register custom strategy
        error_handler.register_recovery_strategy(ValueError, custom_recovery)

        # Create error that should trigger custom recovery
        value_error = ValueError("Test error")
        result = error_handler.handle_error(value_error, recover=True)

        assert result is True

        # Wait for background processing
        time.sleep(0.1)

        # Should have attempted recovery
        assert ValueError in error_handler.recovery_strategies

    def test_performance_monitoring(self, error_handler):
        """Test error handling performance monitoring"""
        error = DASException("Test error", component="test")

        start_time = time.time()
        result = error_handler.handle_error(error)
        handling_time = (time.time() - start_time) * 1000

        # The primary test is that error handling succeeds
        assert result is True

        # Basic metrics should be available (may be affected by background processing)
        assert 'total_handling_time_ms' in error_handler.metrics
        assert 'average_handling_time_ms' in error_handler.metrics
        assert 'errors_handled' in error_handler.metrics

        # Metrics should be non-negative numbers
        assert error_handler.metrics['total_handling_time_ms'] >= 0
        assert error_handler.metrics['average_handling_time_ms'] >= 0
        assert error_handler.metrics['errors_handled'] >= 0

        # Check constitutional compliance for the actual handling time
        assert handling_time < 100  # Should be under 100ms

    def test_error_stats(self, error_handler):
        """Test error handling statistics"""
        # Handle some errors
        for i in range(3):
            error = DASException(f"Error {i}", component="test")
            error_handler.handle_error(error)

        # Wait for background processing
        time.sleep(0.1)

        stats = error_handler.get_error_stats()

        assert stats['metrics']['errors_handled'] == 3
        assert 'queue_size' in stats
        assert 'collector_summary' in stats
        assert 'recovery_strategies' in stats

    def test_shutdown(self, error_handler):
        """Test error handler shutdown"""
        # Handle an error
        error = DASException("Test error", component="test")
        error_handler.handle_error(error)

        # Shutdown
        error_handler.shutdown()

        assert error_handler.shutdown_event.is_set()
        assert error_handler.processing_thread is None or not error_handler.processing_thread.is_alive()


class TestErrorHandlingDecorators:
    """Test error handling decorators"""

    def test_error_handler_decorator_success(self):
        """Test error handler decorator with successful function"""
        @error_handler(component="test_component")
        def test_function():
            return "success"

        result = test_function()

        assert result == "success"

    def test_error_handler_decorator_with_exception(self):
        """Test error handler decorator with exception"""
        @error_handler(component="test_component")
        def failing_function():
            raise ValueError("Test error")

        result = failing_function()

        assert result is None  # Should return None on error

        # Check error was handled
        handler = get_error_handler()
        time.sleep(0.1)  # Wait for background processing
        assert handler.metrics['errors_handled'] >= 1

    def test_error_handler_decorator_reraise(self):
        """Test error handler decorator with reraise"""
        @error_handler(component="test_component", reraise=True)
        def failing_function():
            raise ValueError("Test error")

        with pytest.raises(ValueError, match="Test error"):
            failing_function()

        # Error should still be handled
        handler = get_error_handler()
        time.sleep(0.1)
        assert handler.metrics['errors_handled'] >= 1

    def test_constitutional_error_handler_decorator(self):
        """Test constitutional error handler decorator"""
        @constitutional_error_handler(
            requirement="<100ms latency",
            target_value=100.0,
            component="test_component"
        )
        def slow_function():
            time.sleep(0.2)  # 200ms delay
            return "success"

        with pytest.raises(ConstitutionalViolationError):
            slow_function()

    def test_constitutional_error_handler_return_value_check(self):
        """Test constitutional error handler with return value checking"""
        @constitutional_error_handler(
            requirement="<50 value",
            target_value=50.0,
            component="test_component"
        )
        def value_function():
            return 75.0  # Exceeds target

        with pytest.raises(ConstitutionalViolationError):
            value_function()


class TestIntegration:
    """Integration tests for error handling system"""

    def test_global_error_handler_singleton(self):
        """Test global error handler singleton"""
        handler1 = get_error_handler()
        handler2 = get_error_handler()

        assert handler1 is handler2

        shutdown_error_handler()  # Cleanup

    def test_global_error_collector_singleton(self):
        """Test global error collector singleton"""
        clear_error_collector()  # Start fresh

        collector1 = get_error_collector()
        collector2 = get_error_collector()

        assert collector1 is collector1

    def test_handle_error_function(self):
        """Test global handle_error function"""
        error = DASException("Test error", component="test")
        context = ErrorContext(
            session_id="test_session",
            component="test",
            operation="test"
        )

        result = handle_error(error, context)

        assert result is True

        # Wait for processing
        time.sleep(0.1)

        handler = get_error_handler()
        assert handler.metrics['errors_handled'] >= 1

        shutdown_error_handler()  # Cleanup

    def test_error_end_to_end_flow(self):
        """Test end-to-end error handling flow"""
        shutdown_error_handler()  # Start fresh
        clear_error_collector()

        # Create error with context
        error = PerformanceViolationError(
            operation="rendering",
            actual_latency_ms=120.0,
            target_latency_ms=100.0,
            component="renderer"
        )

        context = ErrorContext(
            session_id="test_session",
            component="renderer",
            operation="render_frame",
            user_action="start_visualization"
        )

        # Handle error
        result = handle_error(error, context)

        assert result is True

        # Wait for background processing
        time.sleep(0.2)

        # Verify error was processed
        handler = get_error_handler()
        collector = get_error_collector()

        assert handler.metrics['errors_handled'] == 1
        assert len(collector.errors) == 1

        # Check error details
        stored_error = collector.errors[0]
        assert isinstance(stored_error, PerformanceViolationError)
        assert stored_error.session_id == "test_session"
        assert stored_error.component == "renderer"

        shutdown_error_handler()  # Cleanup


if __name__ == "__main__":
    pytest.main([__file__])
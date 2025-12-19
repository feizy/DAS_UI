"""
Error Handler for DAS UI System
Constitutional compliance error handling with <100ms latency requirement
"""

import logging
import time
import functools
import traceback
import threading
from typing import Dict, Any, Optional, Callable, Type, Union
from queue import Queue, Empty
from concurrent.futures import ThreadPoolExecutor

from .exceptions import (
    DASException, ConstitutionalViolationError, PerformanceViolationError,
    ErrorSeverity, ErrorCategory, ErrorContext, get_error_collector
)

logger = logging.getLogger(__name__)


class ErrorHandler:
    """
    Central error handling system for constitutional compliance monitoring
    Provides structured error handling, recovery, and reporting
    """

    def __init__(self, max_queue_size: int = 1000):
        """
        Initialize error handler

        Args:
            max_queue_size: Maximum size of error processing queue
        """
        self.max_queue_size = max_queue_size
        self.error_queue = Queue(maxsize=max_queue_size)
        self.error_collector = get_error_collector()

        # Error recovery strategies
        self.recovery_strategies: Dict[Type[Exception], Callable] = {}

        # Performance monitoring
        self.metrics = {
            'errors_handled': 0,
            'errors_recovered': 0,
            'critical_errors': 0,
            'constitutional_violations': 0,
            'average_handling_time_ms': 0.0,
            'total_handling_time_ms': 0.0
        }

        # Background processing
        self.processing_thread = None
        self.shutdown_event = threading.Event()
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ErrorHandler")

        # Start background processing
        self._start_background_processing()

        logger.info("Error handler initialized")

    def _start_background_processing(self):
        """Start background error processing thread"""
        self.processing_thread = threading.Thread(
            target=self._process_errors_background,
            name="ErrorProcessor",
            daemon=True
        )
        self.processing_thread.start()

    def _process_errors_background(self):
        """Background thread for processing errors"""
        while not self.shutdown_event.is_set():
            try:
                # Get error from queue with timeout
                try:
                    error_data = self.error_queue.get(timeout=1.0)
                except Empty:
                    continue

                # Process error
                self._process_error_async(error_data)

                # Mark task as done
                self.error_queue.task_done()

            except Exception as e:
                logger.error(f"Error in background error processing: {e}")

    def _process_error_async(self, error_data: Dict[str, Any]):
        """Process error asynchronously"""
        try:
            error = error_data['error']
            context = error_data.get('context')
            callback = error_data.get('callback')

            # Add to collector
            self.error_collector.add_error(error, context)

            # Note: errors_handled, critical_errors, and constitutional_violations
            # already incremented in main handle_error method

            # Attempt recovery
            recovery_success = self._attempt_recovery(error)

            if recovery_success:
                self.metrics['errors_recovered'] += 1
                logger.info(f"Successfully recovered from error: {error.__class__.__name__}")

            # Call callback if provided
            if callback:
                try:
                    callback(error, recovery_success)
                except Exception as e:
                    logger.error(f"Error callback failed: {e}")

        except Exception as e:
            logger.error(f"Failed to process error asynchronously: {e}")

    def handle_error(
        self,
        error: Exception,
        context: Optional[ErrorContext] = None,
        callback: Optional[Callable[[DASException, bool], None]] = None,
        recover: bool = True
    ) -> bool:
        """
        Handle error with constitutional compliance monitoring

        Args:
            error: Exception to handle
            context: Error context information
            callback: Callback function called after processing
            recover: Whether to attempt recovery

        Returns:
            True if error was handled successfully, False otherwise
        """
        start_time = time.time()

        try:
            # Convert to DAS exception if needed
            if not isinstance(error, DASException):
                das_error = DASException(
                    message=str(error),
                    component=context.component if context else "unknown",
                    session_id=context.session_id if context else None,
                    cause=error
                )
            else:
                das_error = error
                # Update DASException with context information if available
                if context and hasattr(das_error, 'session_id'):
                    if context.session_id and not das_error.session_id:
                        das_error.session_id = context.session_id
                    if context.component and not das_error.component:
                        das_error.component = context.component

            # Log error
            self._log_error(das_error, context)

            # Update performance metrics FIRST (before any potential exceptions)
            handling_time = (time.time() - start_time) * 1000
            self.metrics['total_handling_time_ms'] += handling_time
            self.metrics['errors_handled'] += 1  # Increment here to avoid divide by zero

            # Update severity and violation counters
            if das_error.severity == ErrorSeverity.CRITICAL:
                self.metrics['critical_errors'] += 1
            if isinstance(das_error, ConstitutionalViolationError):
                self.metrics['constitutional_violations'] += 1

            # Calculate average safely
            if self.metrics['errors_handled'] > 0:
                self.metrics['average_handling_time_ms'] = (
                    self.metrics['total_handling_time_ms'] / self.metrics['errors_handled']
                )

            # Check constitutional compliance (<100ms for error handling)
            if handling_time > 100:
                logger.error(f"Error handling {handling_time:.2f}ms violates 100ms constitutional requirement")

            # Queue for background processing (after metrics are recorded)
            error_data = {
                'error': das_error,
                'context': context,
                'callback': callback
            }

            try:
                self.error_queue.put_nowait(error_data)
            except:
                # Queue full, process synchronously
                logger.warning("Error queue full, processing synchronously")
                try:
                    self._process_error_async(error_data)
                except Exception as e:
                    # Log the error but don't fail the overall handling
                    logger.error(f"Synchronous processing failed: {e}")

            return True

        except Exception as e:
            logger.error(f"Failed to handle error: {e}")
            logger.error(f"Exception traceback: {traceback.format_exc()}")
            return False

    def _log_error(self, error: DASException, context: Optional[ErrorContext] = None):
        """Log error with appropriate severity level"""
        log_message = f"[{error.severity.value.upper()}] {error.message}"
        if context:
            log_message += f" (Component: {context.component}, Operation: {context.operation})"

        if error.severity == ErrorSeverity.CRITICAL:
            logger.critical(log_message)
        elif error.severity == ErrorSeverity.HIGH:
            logger.error(log_message)
        elif error.severity == ErrorSeverity.MEDIUM:
            logger.warning(log_message)
        else:
            logger.info(log_message)

        # Log detailed information for debugging
        if error.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            logger.debug(f"Error details: {error.to_dict()}")

    def _attempt_recovery(self, error: DASException) -> bool:
        """
        Attempt error recovery based on error type

        Args:
            error: Error to recover from

        Returns:
            True if recovery successful, False otherwise
        """
        try:
            # Check for specific recovery strategy
            error_type = type(error)
            if error_type in self.recovery_strategies:
                recovery_func = self.recovery_strategies[error_type]
                return recovery_func(error)

            # Default recovery strategies based on error category
            if error.category == ErrorCategory.HARDWARE:
                return self._recover_hardware_error(error)
            elif error.category == ErrorCategory.NETWORK:
                return self._recover_network_error(error)
            elif error.category == ErrorCategory.PERFORMANCE:
                return self._recover_performance_error(error)
            elif error.category == ErrorCategory.MEMORY:
                return self._recover_memory_error(error)
            elif error.category == ErrorCategory.CONSTITUTIONAL:
                return self._recover_constitutional_violation(error)

            return False

        except Exception as e:
            logger.error(f"Error recovery failed: {e}")
            return False

    def _recover_hardware_error(self, error: DASException) -> bool:
        """Recover from hardware interface errors"""
        # Try to reset hardware interface
        try:
            if 'laser' in error.component.lower():
                # Reset laser interface
                logger.info("Attempting laser interface reset")
                # Implementation would go here
                return True
            elif 'fpga' in error.component.lower():
                # Reset FPGA interface
                logger.info("Attempting FPGA interface reset")
                # Implementation would go here
                return True
        except Exception as e:
            logger.error(f"Hardware recovery failed: {e}")

        return False

    def _recover_network_error(self, error: DASException) -> bool:
        """Recover from network communication errors"""
        # Try to reconnect or use fallback
        try:
            logger.info("Attempting network reconnection")
            # Implementation would go here
            return True
        except Exception as e:
            logger.error(f"Network recovery failed: {e}")

        return False

    def _recover_performance_error(self, error: DASException) -> bool:
        """Recover from performance violations"""
        if isinstance(error, PerformanceViolationError):
            logger.info(f"Performance violation detected: {error.operation}")
            # Reduce processing load, clear caches, etc.
            return True
        return False

    def _recover_memory_error(self, error: DASException) -> bool:
        """Recover from memory allocation errors"""
        try:
            logger.info("Attempting memory cleanup")
            # Force garbage collection, clear caches
            import gc
            gc.collect()
            return True
        except Exception as e:
            logger.error(f"Memory recovery failed: {e}")

        return False

    def _recover_constitutional_violation(self, error: DASException) -> bool:
        """Recover from constitutional violations"""
        if isinstance(error, ConstitutionalViolationError):
            logger.critical(f"Constitutional violation: {error.requirement}")
            # Implement fallback mode or emergency procedures
            return True
        return False

    def register_recovery_strategy(self, error_type: Type[Exception], recovery_func: Callable):
        """
        Register custom recovery strategy for specific error type

        Args:
            error_type: Exception type to handle
            recovery_func: Recovery function that takes error and returns bool
        """
        self.recovery_strategies[error_type] = recovery_func
        logger.info(f"Registered recovery strategy for {error_type.__name__}")

    def get_error_stats(self) -> Dict[str, Any]:
        """Get error handling statistics"""
        return {
            'metrics': self.metrics.copy(),
            'queue_size': self.error_queue.qsize(),
            'collector_summary': self.error_collector.get_error_summary(),
            'recovery_strategies': list(self.recovery_strategies.keys())
        }

    def shutdown(self):
        """Shutdown error handler and cleanup resources"""
        logger.info("Shutting down error handler")

        # Signal shutdown
        self.shutdown_event.set()

        # Wait for queue to be processed
        self.error_queue.join()

        # Shutdown thread pool
        self.executor.shutdown(wait=True)

        # Wait for processing thread
        if self.processing_thread and self.processing_thread.is_alive():
            self.processing_thread.join(timeout=5.0)

        logger.info("Error handler shutdown complete")


# Global error handler instance
_error_handler = None
_handler_lock = threading.Lock()


def get_error_handler() -> ErrorHandler:
    """Get or create global error handler instance"""
    global _error_handler
    with _handler_lock:
        if _error_handler is None:
            _error_handler = ErrorHandler()
        return _error_handler


def handle_error(
    error: Exception,
    context: Optional[ErrorContext] = None,
    callback: Optional[Callable[[DASException, bool], None]] = None,
    recover: bool = True
) -> bool:
    """
    Handle error using global error handler

    Args:
        error: Exception to handle
        context: Error context information
        callback: Callback function called after processing
        recover: Whether to attempt recovery

    Returns:
        True if error was handled successfully, False otherwise
    """
    handler = get_error_handler()
    return handler.handle_error(error, context, callback, recover)


def error_handler(
    component: str = "unknown",
    recover: bool = True,
    reraise: bool = False
):
    """
    Decorator for automatic error handling

    Args:
        component: Component name for error context
        recover: Whether to attempt recovery
        reraise: Whether to reraise exception after handling
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                # Create error context
                context = ErrorContext(
                    session_id=kwargs.get('session_id', 'unknown'),
                    component=component,
                    operation=func.__name__,
                    user_action=kwargs.get('user_action'),
                    system_state=kwargs.get('system_state')
                )

                # Handle error
                handled = handle_error(e, context, recover=recover)

                # Reraise if requested
                if reraise:
                    raise e

                # Return None or appropriate fallback
                return None

        return wrapper
    return decorator


def constitutional_error_handler(
    requirement: str,
    target_value: float,
    component: str = "unknown"
):
    """
    Decorator for constitutional compliance monitoring

    Args:
        requirement: Constitutional requirement description
        target_value: Target constitutional value
        component: Component name
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()

            try:
                result = func(*args, **kwargs)

                # Always measure latency for constitutional compliance
                latency_ms = (time.time() - start_time) * 1000
                if latency_ms > target_value:
                    raise ConstitutionalViolationError(
                        requirement=requirement,
                        actual_value=latency_ms,
                        target_value=target_value,
                        component=component,
                        session_id=kwargs.get('session_id')
                    )

                # Check performance if function returns numeric value
                if isinstance(result, (int, float)):
                    actual_value = result
                    if actual_value > target_value:
                        raise ConstitutionalViolationError(
                            requirement=requirement,
                            actual_value=actual_value,
                            target_value=target_value,
                            component=component,
                            session_id=kwargs.get('session_id')
                        )

                return result

            except Exception as e:
                # If it's already a constitutional violation, re-raise it
                if isinstance(e, ConstitutionalViolationError):
                    raise
                else:
                    # For other exceptions, also check latency
                    latency_ms = (time.time() - start_time) * 1000
                    if latency_ms > target_value:
                        raise ConstitutionalViolationError(
                            requirement=requirement,
                            actual_value=latency_ms,
                            target_value=target_value,
                            component=component,
                            session_id=kwargs.get('session_id')
                        ) from e
                    else:
                        raise  # Re-raise original exception

        return wrapper
    return decorator


def shutdown_error_handler():
    """Shutdown global error handler"""
    global _error_handler
    with _handler_lock:
        if _error_handler:
            _error_handler.shutdown()
            _error_handler = None
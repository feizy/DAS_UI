"""
Logging framework for DAS UI system
Constitution-compliant performance monitoring and debugging
"""

import logging
import logging.handlers
import os
import sys
import time
from pathlib import Path
from typing import Dict, Any, Optional
import threading
from contextlib import contextmanager


class PerformanceLogger:
    """
    Performance logging for constitutional compliance validation
    Tracks latency, rendering performance, and system health
    """

    def __init__(self):
        self.performance_data: Dict[str, list] = {
            'latency': [],
            'rendering_fps': [],
            'memory_usage': [],
            'alert_generation_time': []
        }
        self.lock = threading.Lock()

    def log_latency(self, operation: str, start_time: float, end_time: float):
        """Log operation latency for <100ms constitutional requirement"""
        latency_ms = (end_time - start_time) * 1000
        with self.lock:
            self.performance_data['latency'].append({
                'operation': operation,
                'latency_ms': latency_ms,
                'timestamp': time.time()
            })

        # Log warning if latency exceeds constitutional requirement
        if latency_ms > 100:
            logging.warning(f"Constitutional violation: {operation} latency {latency_ms:.2f}ms > 100ms")

    def log_rendering_fps(self, fps: float):
        """Log rendering FPS for 60fps constitutional requirement"""
        with self.lock:
            self.performance_data['rendering_fps'].append({
                'fps': fps,
                'timestamp': time.time()
            })

        # Log warning if FPS falls below constitutional requirement
        if fps < 60:
            logging.warning(f"Constitutional violation: Rendering FPS {fps:.2f} < 60fps")

    def log_alert_generation(self, generation_time_ms: float):
        """Log alert generation time for 500ms constitutional requirement"""
        with self.lock:
            self.performance_data['alert_generation_time'].append({
                'generation_time_ms': generation_time_ms,
                'timestamp': time.time()
            })

        # Log warning if alert generation exceeds constitutional requirement
        if generation_time_ms > 500:
            logging.warning(f"Constitutional violation: Alert generation {generation_time_ms:.2f}ms > 500ms")

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance summary for constitutional compliance validation"""
        with self.lock:
            summary = {}
            for key, data in self.performance_data.items():
                if data:
                    if key == 'latency':
                        latencies = [d['latency_ms'] for d in data]
                        summary[key] = {
                            'avg_ms': sum(latencies) / len(latencies),
                            'max_ms': max(latencies),
                            'min_ms': min(latencies),
                            'violations': len([l for l in latencies if l > 100])
                        }
                    elif key == 'rendering_fps':
                        fps_values = [d['fps'] for d in data]
                        summary[key] = {
                            'avg_fps': sum(fps_values) / len(fps_values),
                            'min_fps': min(fps_values),
                            'max_fps': max(fps_values),
                            'violations': len([f for f in fps_values if f < 60])
                        }
                    elif key == 'alert_generation_time':
                        times = [d['generation_time_ms'] for d in data]
                        summary[key] = {
                            'avg_ms': sum(times) / len(times),
                            'max_ms': max(times),
                            'min_ms': min(times),
                            'violations': len([t for t in times if t > 500])
                        }
            return summary


@contextmanager
def performance_timer(operation_name: str, logger: PerformanceLogger):
    """Context manager for timing operations"""
    start_time = time.time()
    try:
        yield
    finally:
        end_time = time.time()
        logger.log_latency(operation_name, start_time, end_time)


def setup_logging(log_level: str = "INFO", log_file: Optional[str] = None) -> PerformanceLogger:
    """
    Setup logging configuration for DAS UI system
    Returns performance logger for constitutional compliance monitoring
    """

    # Create logs directory if it doesn't exist
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Console handler with performance focus
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)

    # Performance-focused formatter
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)-20s | %(funcName)-15s:%(lineno)-4d | %(message)s',
        datefmt='%H:%M:%S'
    )
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # File handler for detailed logging
    if log_file is None:
        log_file = log_dir / f"das_ui_{time.strftime('%Y%m%d')}.log"

    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10*1024*1024, backupCount=5, encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)

    # Detailed formatter for file logging
    detailed_formatter = logging.Formatter(
        '%(asctime)s.%(msecs)03d | %(levelname)-8s | %(threadName)-12s | %(name)-30s | %(funcName)-20s:%(lineno)-4d | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(file_handler)

    # Performance-specific logger
    perf_logger = logging.getLogger('das_ui.performance')
    perf_logger.setLevel(logging.DEBUG)

    # Hardware interface logger
    hw_logger = logging.getLogger('das_ui.hardware')
    hw_logger.setLevel(logging.INFO)

    # Alert system logger
    alert_logger = logging.getLogger('das_ui.alerts')
    alert_logger.setLevel(logging.WARNING)

    # Create and return performance logger
    performance_logger = PerformanceLogger()

    # Log initialization
    logging.info("DAS UI Logging system initialized")
    logging.info(f"Log file: {log_file}")
    logging.info("Constitutional performance monitoring enabled")

    return performance_logger


def log_system_info():
    """Log system information for debugging and performance analysis"""
    import platform
    import psutil

    logging.info("=== DAS UI System Information ===")
    logging.info(f"Platform: {platform.platform()}")
    logging.info(f"Python: {platform.python_version()}")
    logging.info(f"CPU Cores: {psutil.cpu_count()}")
    logging.info(f"Memory: {psutil.virtual_memory().total / (1024**3):.2f} GB")

    # Check for GPU
    try:
        import GPUtil
        gpus = GPUtil.getGPUs()
        if gpus:
            for gpu in gpus:
                logging.info(f"GPU: {gpu.name}, Memory: {gpu.memoryTotal}MB")
        else:
            logging.info("No GPU detected - may affect constitutional performance requirements")
    except ImportError:
        logging.info("GPU detection not available - install GPUtil for monitoring")

    logging.info("=== End System Information ===")


# Global performance logger instance
_global_performance_logger: Optional[PerformanceLogger] = None


def get_performance_logger() -> PerformanceLogger:
    """Get the global performance logger instance"""
    global _global_performance_logger
    if _global_performance_logger is None:
        _global_performance_logger = setup_logging()
    return _global_performance_logger
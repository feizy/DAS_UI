"""
Multi-threading architecture for <100ms constitutional latency compliance
Dedicated threads for acquisition, processing, rendering, and alerts
"""

import threading
import time
import queue
import logging
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Dict, Any, Callable, Optional, List
from dataclasses import dataclass
from enum import Enum
import weakref
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class ThreadPriority(Enum):
    """Thread priorities for constitutional performance requirements"""
    CRITICAL = 1    # Alert system - 500ms requirement
    HIGH = 2        # Real-time processing - <100ms requirement
    NORMAL = 3      # Background tasks
    LOW = 4         # Maintenance tasks


@dataclass
class ThreadTask:
    """Task definition for thread pool"""
    func: Callable
    args: tuple = ()
    kwargs: dict = None
    priority: ThreadPriority = ThreadPriority.NORMAL
    timeout: Optional[float] = None
    callback: Optional[Callable] = None

    def __post_init__(self):
        if self.kwargs is None:
            self.kwargs = {}


class PerformanceThread:
    """
    High-performance thread with monitoring for constitutional compliance
    """

    def __init__(self, name: str, target: Callable, priority: ThreadPriority = ThreadPriority.NORMAL):
        self.name = name
        self.priority = priority
        self.target = target
        self.thread = None
        self.stop_event = threading.Event()
        self.performance_data = {
            'executions': 0,
            'total_time': 0.0,
            'max_time': 0.0,
            'avg_time': 0.0,
            'timeout_count': 0
        }
        self.lock = threading.Lock()

    def start(self):
        """Start the performance thread"""
        self.stop_event.clear()
        self.thread = threading.Thread(
            target=self._run_with_monitoring,
            name=self.name,
            daemon=False
        )
        self.thread.start()
        logger.info(f"Started performance thread: {self.name}")

    def stop(self, timeout: float = 5.0):
        """Stop the performance thread"""
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout)
            if self.thread.is_alive():
                logger.warning(f"Thread {self.name} did not stop gracefully within {timeout}s")
        logger.info(f"Stopped performance thread: {self.name}")

    def _run_with_monitoring(self):
        """Run target with performance monitoring"""
        while not self.stop_event.is_set():
            start_time = time.time()
            try:
                self.target()
            except Exception as e:
                logger.error(f"Error in thread {self.name}: {e}")
                time.sleep(0.1)  # Prevent tight error loop

            execution_time = time.time() - start_time

            # Update performance statistics
            with self.lock:
                self.performance_data['executions'] += 1
                self.performance_data['total_time'] += execution_time
                self.performance_data['max_time'] = max(
                    self.performance_data['max_time'], execution_time
                )
                self.performance_data['avg_time'] = (
                    self.performance_data['total_time'] / self.performance_data['executions']
                )

            # Check constitutional compliance
            if self.priority == ThreadPriority.CRITICAL and execution_time > 0.5:  # 500ms alert requirement
                logger.error(f"Constitutional violation: Critical thread {self.name} took {execution_time*1000:.2f}ms > 500ms")
            elif self.priority == ThreadPriority.HIGH and execution_time > 0.1:  # 100ms latency requirement
                logger.error(f"Constitutional violation: High priority thread {self.name} took {execution_time*1000:.2f}ms > 100ms")

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics for this thread"""
        with self.lock:
            return self.performance_data.copy()


class ThreadManager:
    """
    Thread management system for constitutional compliance
    Manages multiple threads with priorities and performance monitoring
    """

    def __init__(self, max_workers: int = 8):
        self.max_workers = max_workers
        self.threads: Dict[str, PerformanceThread] = {}
        self.thread_pool = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="das_worker"
        )
        self.task_queues: Dict[ThreadPriority, queue.PriorityQueue] = {
            priority: queue.PriorityQueue() for priority in ThreadPriority
        }
        self.scheduler_thread = None
        self.stop_event = threading.Event()
        self.performance_monitor = PerformanceMonitor()
        self.lock = threading.Lock()

    def create_thread(self, name: str, target: Callable, priority: ThreadPriority = ThreadPriority.NORMAL) -> PerformanceThread:
        """Create a new performance thread"""
        if name in self.threads:
            raise ValueError(f"Thread {name} already exists")

        thread = PerformanceThread(name, target, priority)
        self.threads[name] = thread
        logger.info(f"Created thread: {name} with priority {priority.name}")
        return thread

    def start_thread(self, name: str):
        """Start a specific thread"""
        if name not in self.threads:
            raise ValueError(f"Thread {name} not found")
        self.threads[name].start()

    def stop_thread(self, name: str, timeout: float = 5.0):
        """Stop a specific thread"""
        if name in self.threads:
            self.threads[name].stop(timeout)
            del self.threads[name]

    def start_scheduler(self):
        """Start the task scheduler"""
        if self.scheduler_thread is not None:
            return

        self.stop_event.clear()
        self.scheduler_thread = threading.Thread(
            target=self._scheduler_loop,
            name="task_scheduler",
            daemon=True
        )
        self.scheduler_thread.start()
        logger.info("Task scheduler started")

    def stop_scheduler(self):
        """Stop the task scheduler"""
        if self.scheduler_thread:
            self.stop_event.set()
            self.scheduler_thread.join()
            self.scheduler_thread = None
            logger.info("Task scheduler stopped")

    def _scheduler_loop(self):
        """Main scheduler loop for processing tasks"""
        while not self.stop_event.is_set():
            # Process tasks by priority
            for priority in sorted(ThreadPriority, key=lambda p: p.value):
                try:
                    # Get task from queue
                    _, task = self.task_queues[priority].get_nowait()

                    # Submit to thread pool with monitoring
                    future = self.thread_pool.submit(
                        self._execute_task_with_monitoring,
                        task
                    )

                    # Set callback if provided
                    if task.callback:
                        future.add_done_callback(
                            lambda f, cb=task.callback, t=task: self._task_completed(f, cb, t)
                        )

                except queue.Empty:
                    continue
                except Exception as e:
                    logger.error(f"Error scheduling task: {e}")

            time.sleep(0.001)  # 1ms scheduler interval

    def _execute_task_with_monitoring(self, task: ThreadTask) -> Any:
        """Execute task with performance monitoring"""
        start_time = time.time()
        try:
            result = task.func(*task.args, **task.kwargs)
            execution_time = (time.time() - start_time) * 1000  # Convert to ms

            # Log performance
            self.performance_monitor.log_task_execution(task.priority, execution_time)

            # Check constitutional compliance
            if task.priority == ThreadPriority.CRITICAL and execution_time > 500:
                logger.error(f"Constitutional violation: Critical task took {execution_time:.2f}ms > 500ms")
            elif task.priority == ThreadPriority.HIGH and execution_time > 100:
                logger.error(f"Constitutional violation: High priority task took {execution_time:.2f}ms > 100ms")

            return result

        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            logger.error(f"Task execution failed after {execution_time:.2f}ms: {e}")
            raise

    def _task_completed(self, future: Future, callback: Callable, task: ThreadTask):
        """Handle task completion"""
        try:
            result = future.result()
            callback(result, None)
        except Exception as e:
            callback(None, e)

    def submit_task(self, task: ThreadTask):
        """Submit a task for execution"""
        priority_value = task.priority.value
        # Use negative priority for max-heap behavior
        self.task_queues[task.priority].put((-priority_value, time.time(), task))

    def shutdown(self):
        """Shutdown the thread manager"""
        logger.info("Shutting down thread manager")

        # Stop scheduler
        self.stop_scheduler()

        # Stop all threads
        for name in list(self.threads.keys()):
            self.stop_thread(name)

        # Shutdown thread pool
        self.thread_pool.shutdown(wait=True)

        logger.info("Thread manager shutdown complete")

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics for all threads"""
        stats = {
            'threads': {},
            'task_performance': self.performance_monitor.get_stats()
        }

        for name, thread in self.threads.items():
            stats['threads'][name] = thread.get_performance_stats()

        return stats


class PerformanceMonitor:
    """Monitor performance for constitutional compliance"""

    def __init__(self):
        self.task_stats = {
            priority: {'count': 0, 'total_time': 0.0, 'max_time': 0.0}
            for priority in ThreadPriority
        }
        self.lock = threading.Lock()

    def log_task_execution(self, priority: ThreadPriority, execution_time_ms: float):
        """Log task execution time"""
        with self.lock:
            stats = self.task_stats[priority]
            stats['count'] += 1
            stats['total_time'] += execution_time_ms
            stats['max_time'] = max(stats['max_time'], execution_time_ms)

    def get_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        with self.lock:
            result = {}
            for priority, stats in self.task_stats.items():
                if stats['count'] > 0:
                    result[priority.name] = {
                        'count': stats['count'],
                        'avg_time_ms': stats['total_time'] / stats['count'],
                        'max_time_ms': stats['max_time']
                    }
                else:
                    result[priority.name] = stats.copy()
            return result


# Global thread manager instance
_global_thread_manager: Optional[ThreadManager] = None


def get_thread_manager() -> ThreadManager:
    """Get the global thread manager instance"""
    global _global_thread_manager
    if _global_thread_manager is None:
        _global_thread_manager = ThreadManager()
        _global_thread_manager.start_scheduler()
    return _global_thread_manager


def shutdown_thread_manager():
    """Shutdown the global thread manager"""
    global _global_thread_manager
    if _global_thread_manager:
        _global_thread_manager.shutdown()
        _global_thread_manager = None


@contextmanager
def performance_context(operation_name: str, priority: ThreadPriority = ThreadPriority.NORMAL):
    """Context manager for performance monitoring"""
    start_time = time.time()
    try:
        yield
    finally:
        execution_time = (time.time() - start_time) * 1000  # ms

        # Check constitutional compliance
        if priority == ThreadPriority.CRITICAL and execution_time > 500:
            logger.error(f"Constitutional violation: Critical operation {operation_name} took {execution_time:.2f}ms > 500ms")
        elif priority == ThreadPriority.HIGH and execution_time > 100:
            logger.error(f"Constitutional violation: High priority operation {operation_name} took {execution_time:.2f}ms > 100ms")
        else:
            logger.debug(f"Operation {operation_name} completed in {execution_time:.2f}ms")
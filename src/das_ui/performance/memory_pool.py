"""
Memory Pool Manager for DAS UI System
High-performance memory management for <100ms latency constitutional requirement
"""

import logging
import time
import threading
import numpy as np
from typing import Dict, Any, Optional, List, Union, Callable
from dataclasses import dataclass
from collections import deque
import gc
import psutil
import weakref

logger = logging.getLogger(__name__)


@dataclass
class MemoryBlock:
    """Memory block with metadata for pool management"""
    data: np.ndarray
    size: int  # Size in bytes
    allocated_at: float
    last_used: float
    reference_count: int
    in_use: bool
    block_id: int


class MemoryPool:
    """
    High-performance memory pool for NumPy arrays
    Constitutional requirement: <100ms latency for memory operations
    """

    def __init__(self, initial_size_mb: int = 100, max_size_mb: int = 1000):
        """
        Initialize memory pool

        Args:
            initial_size_mb: Initial pool size in MB
            max_size_mb: Maximum pool size in MB
        """
        self.initial_size_bytes = initial_size_mb * 1024 * 1024
        self.max_size_bytes = max_size_mb * 1024 * 1024

        # Memory blocks organized by size categories
        self.pools = {
            'small': deque(maxlen=1000),    # 1KB - 100KB
            'medium': deque(maxlen=500),   # 100KB - 1MB
            'large': deque(maxlen=100),    # 1MB - 10MB
            'xlarge': deque(maxlen=50)     # >10MB
        }

        # Active blocks tracking
        self.active_blocks: Dict[int, MemoryBlock] = {}
        self.block_id_counter = 0
        self.lock = threading.RLock()

        # Performance metrics
        self.metrics = {
            'allocations': 0,
            'deallocations': 0,
            'pool_hits': 0,
            'pool_misses': 0,
            'total_memory_allocated': 0,
            'peak_memory_usage': 0,
            'average_allocation_time_ms': 0.0,
            'total_allocation_time_ms': 0.0
        }

        # System memory monitoring
        self.system_memory_threshold = 0.8  # 80% of system memory
        self.cleanup_threshold = 0.9  # 90% triggers aggressive cleanup

        logger.info(f"Memory pool initialized: {initial_size_mb}MB initial, {max_size_mb}MB max")

    def get_array(self, shape: tuple, dtype: np.dtype = np.float32) -> np.ndarray:
        """
        Get array from pool or allocate new one

        Args:
            shape: Array shape tuple
            dtype: NumPy data type

        Returns:
            NumPy array from pool or newly allocated
        """
        start_time = time.time()

        try:
            size_bytes = np.prod(shape) * np.dtype(dtype).itemsize
            pool_category = self._get_pool_category(size_bytes)

            with self.lock:
                # Try to get from pool first
                array = self._get_from_pool(pool_category, shape, dtype, size_bytes)

                if array is None:
                    # Pool miss - allocate new array
                    array = self._allocate_new_array(shape, dtype, size_bytes)
                    self.metrics['pool_misses'] += 1
                else:
                    # Pool hit
                    self.metrics['pool_hits'] += 1

                # Track active block
                block_id = self._create_block_tracking(array, size_bytes)
                # Note: numpy arrays don't support arbitrary attributes
                # We track blocks separately in active_blocks dict

            # Update performance metrics
            allocation_time = (time.time() - start_time) * 1000
            self._update_allocation_metrics(allocation_time)

            # Check constitutional compliance
            if allocation_time > 20:  # 20ms target for memory allocation
                logger.warning(f"Memory allocation {allocation_time:.2f}ms exceeds 20ms target")

            return array

        except Exception as e:
            logger.error(f"Failed to get array from pool: {e}")
            # Fallback to direct allocation (not from pool)
            array = np.zeros(shape, dtype=dtype)
            return array

    def return_array(self, array: np.ndarray) -> bool:
        """
        Return array to pool for reuse

        Args:
            array: NumPy array to return

        Returns:
            True if returned successfully, False otherwise
        """
        # Since numpy arrays don't support arbitrary attributes,
        # we need to find the block by array identity or shape
        try:
            with self.lock:
                # Find block by array identity (using id() as fallback)
                block_id_to_remove = None
                for block_id, block in self.active_blocks.items():
                    if block.data is array:  # Same object reference
                        block_id_to_remove = block_id
                        break

                if block_id_to_remove is None:
                    # Array not from this pool
                    return False

                block = self.active_blocks[block_id_to_remove]
                block.in_use = False
                block.last_used = time.time()
                block.reference_count -= 1

                # Return to appropriate pool
                pool_category = self._get_pool_category(block.size)
                self.pools[pool_category].append(block)

                # Remove from active tracking
                del self.active_blocks[block_id_to_remove]

                self.metrics['deallocations'] += 1

            return True

        except Exception as e:
            logger.error(f"Failed to return array to pool: {e}")
            return False

    def _get_pool_category(self, size_bytes: int) -> str:
        """Determine pool category based on size"""
        if size_bytes < 100 * 1024:  # <100KB
            return 'small'
        elif size_bytes < 1024 * 1024:  # <1MB
            return 'medium'
        elif size_bytes < 10 * 1024 * 1024:  # <10MB
            return 'large'
        else:
            return 'xlarge'

    def _get_from_pool(self, category: str, shape: tuple, dtype: np.dtype, size_bytes: int) -> Optional[np.ndarray]:
        """Get array from specific pool category"""
        pool = self.pools[category]

        # Look for compatible block
        for block in pool:
            if not block.in_use and block.data.shape == shape and block.data.dtype == dtype:
                # Found compatible block
                pool.remove(block)
                block.in_use = True
                block.last_used = time.time()
                block.reference_count += 1
                return block.data

        return None

    def _allocate_new_array(self, shape: tuple, dtype: np.dtype, size_bytes: int) -> np.ndarray:
        """Allocate new array if pool miss"""
        # Check system memory before allocation
        if self._should_trigger_cleanup(size_bytes):
            self._cleanup_unused_blocks()

        # Allocate new array
        array = np.zeros(shape, dtype=dtype)
        self.metrics['total_memory_allocated'] += size_bytes

        return array

    def _create_block_tracking(self, array: np.ndarray, size_bytes: int) -> int:
        """Create tracking entry for allocated array"""
        block_id = self.block_id_counter
        self.block_id_counter += 1

        block = MemoryBlock(
            data=array,
            size=size_bytes,
            allocated_at=time.time(),
            last_used=time.time(),
            reference_count=1,
            in_use=True,
            block_id=block_id
        )

        self.active_blocks[block_id] = block
        return block_id

    def _update_allocation_metrics(self, allocation_time_ms: float):
        """Update allocation performance metrics"""
        self.metrics['allocations'] += 1
        self.metrics['total_allocation_time_ms'] += allocation_time_ms
        self.metrics['average_allocation_time_ms'] = (
            self.metrics['total_allocation_time_ms'] / self.metrics['allocations']
        )

    def _should_trigger_cleanup(self, requested_size_bytes: int) -> bool:
        """Check if cleanup should be triggered before allocation"""
        try:
            memory = psutil.virtual_memory()
            current_usage = memory.percent / 100.0

            # Trigger cleanup if approaching system memory limit
            if current_usage > self.cleanup_threshold:
                return True

            # Check pool memory usage
            total_pool_memory = sum(block.size for block in self.active_blocks.values())
            if total_pool_memory + requested_size_bytes > self.max_size_bytes:
                return True

            return False

        except Exception as e:
            logger.error(f"Failed to check memory usage: {e}")
            return False

    def _cleanup_unused_blocks(self):
        """Cleanup unused blocks to free memory"""
        try:
            cleanup_count = 0
            cleanup_size = 0

            for pool_category, pool in self.pools.items():
                # Remove old blocks (older than 5 minutes)
                current_time = time.time()
                blocks_to_remove = []

                for block in pool:
                    if not block.in_use and (current_time - block.last_used) > 300:  # 5 minutes
                        blocks_to_remove.append(block)

                for block in blocks_to_remove:
                    pool.remove(block)
                    cleanup_count += 1
                    cleanup_size += block.size

            if cleanup_count > 0:
                logger.info(f"Cleaned up {cleanup_count} unused blocks ({cleanup_size / (1024*1024):.1f}MB)")

            # Force garbage collection if needed
            memory = psutil.virtual_memory()
            if memory.percent / 100.0 > self.system_memory_threshold:
                gc.collect()

        except Exception as e:
            logger.error(f"Failed to cleanup memory blocks: {e}")

    def get_memory_stats(self) -> Dict[str, Any]:
        """
        Get memory pool statistics for constitutional compliance monitoring

        Returns:
            Dictionary with memory statistics
        """
        try:
            # Calculate current memory usage
            total_active_memory = sum(block.size for block in self.active_blocks.values())
            total_pooled_memory = sum(
                sum(block.size for block in pool)
                for pool in self.pools.values()
            )

            # Get system memory info
            memory = psutil.virtual_memory()

            stats = {
                'pool_metrics': {
                    'allocations': self.metrics['allocations'],
                    'deallocations': self.metrics['deallocations'],
                    'pool_hits': self.metrics['pool_hits'],
                    'pool_misses': self.metrics['pool_misses'],
                    'hit_ratio': self.metrics['pool_hits'] / max(self.metrics['allocations'], 1),
                    'average_allocation_time_ms': self.metrics['average_allocation_time_ms']
                },
                'memory_usage': {
                    'active_memory_mb': total_active_memory / (1024 * 1024),
                    'pooled_memory_mb': total_pooled_memory / (1024 * 1024),
                    'total_allocated_mb': self.metrics['total_memory_allocated'] / (1024 * 1024),
                    'peak_memory_mb': self.metrics['peak_memory_usage'] / (1024 * 1024)
                },
                'system_memory': {
                    'total_system_memory_mb': memory.total / (1024 * 1024),
                    'available_memory_mb': memory.available / (1024 * 1024),
                    'system_usage_percentage': memory.percent,
                    'process_memory_mb': psutil.Process().memory_info().rss / (1024 * 1024)
                },
                'pool_sizes': {
                    category: len(pool)
                    for category, pool in self.pools.items()
                }
            }

            # Update peak memory usage
            current_total = total_active_memory + total_pooled_memory
            if current_total > self.metrics['peak_memory_usage']:
                self.metrics['peak_memory_usage'] = current_total

            return stats

        except Exception as e:
            logger.error(f"Failed to get memory stats: {e}")
            return {}

    def clear_all_pools(self):
        """Clear all memory pools and deallocate blocks"""
        with self.lock:
            # Clear all pool categories
            for pool_category in self.pools:
                self.pools[pool_category].clear()

            # Clear active blocks
            self.active_blocks.clear()

            # Force garbage collection
            gc.collect()

            logger.info("All memory pools cleared")

    def get_block_info(self, block_id: int) -> Optional[Dict[str, Any]]:
        """Get information about a specific memory block"""
        with self.lock:
            block = self.active_blocks.get(block_id)
            if block:
                return {
                    'block_id': block.block_id,
                    'size_bytes': block.size,
                    'allocated_at': block.allocated_at,
                    'last_used': block.last_used,
                    'reference_count': block.reference_count,
                    'in_use': block.in_use,
                    'shape': block.data.shape if hasattr(block, 'data') else None,
                    'dtype': str(block.data.dtype) if hasattr(block, 'data') else None
                }
            return None


class CircularBuffer:
    """
    High-performance circular buffer for real-time data streams
    Constitutional requirement: <100ms latency for data access
    """

    def __init__(self, capacity: int, dtype: np.dtype = np.float32):
        """
        Initialize circular buffer

        Args:
            capacity: Buffer capacity (number of elements)
            dtype: Data type for elements
        """
        self.capacity = capacity
        self.dtype = dtype
        self.size_bytes = capacity * np.dtype(dtype).itemsize

        # Get memory block from pool
        self.memory_pool = get_memory_pool()
        self.buffer = self.memory_pool.get_array((capacity,), dtype)
        self.buffer.fill(0)

        # Buffer state
        self.head = 0  # Write position
        self.tail = 0  # Read position
        self.count = 0  # Number of elements
        self.lock = threading.Lock()

        # Performance metrics
        self.metrics = {
            'writes': 0,
            'reads': 0,
            'overruns': 0,
            'average_write_time_us': 0.0,
            'average_read_time_us': 0.0
        }

    def write(self, data: np.ndarray) -> bool:
        """
        Write data to circular buffer

        Args:
            data: Data array to write

        Returns:
            True if write successful, False if buffer overrun
        """
        start_time = time.time()

        try:
            with self.lock:
                data_length = len(data)

                if data_length > self.capacity:
                    logger.warning(f"Data size {data_length} exceeds buffer capacity {self.capacity}")
                    return False

                # Check if write would cause overrun
                if self.count + data_length > self.capacity:
                    self.metrics['overruns'] += 1
                    # Overwrite oldest data (circular behavior)
                    self.tail = (self.tail + data_length) % self.capacity

                # Write data to buffer
                write_end = (self.head + data_length) % self.capacity

                if write_end > self.head:
                    # Single contiguous write
                    self.buffer[self.head:write_end] = data
                else:
                    # Wrap around write
                    split_point = self.capacity - self.head
                    self.buffer[self.head:] = data[:split_point]
                    self.buffer[:write_end] = data[split_point:]

                # Update buffer state
                self.head = write_end
                self.count = min(self.count + data_length, self.capacity)

            # Update metrics
            write_time = (time.time() - start_time) * 1000000  # microseconds
            self.metrics['writes'] += 1
            self.metrics['average_write_time_us'] = (
                (self.metrics['average_write_time_us'] * (self.metrics['writes'] - 1) + write_time) /
                self.metrics['writes']
            )

            # Check constitutional compliance
            if write_time > 100:  # 100 microseconds for buffer write
                logger.warning(f"Circular buffer write {write_time:.1f}μs exceeds 100μs target")

            return True

        except Exception as e:
            logger.error(f"Failed to write to circular buffer: {e}")
            return False

    def read(self, length: int) -> Optional[np.ndarray]:
        """
        Read data from circular buffer

        Args:
            length: Number of elements to read

        Returns:
            Data array or None if not enough data
        """
        start_time = time.time()

        try:
            with self.lock:
                if length > self.count:
                    return None  # Not enough data

                # Calculate read positions
                read_end = (self.tail + length) % self.capacity

                # Allocate output array
                output = np.zeros(length, dtype=self.dtype)

                if read_end > self.tail:
                    # Single contiguous read
                    output[:] = self.buffer[self.tail:read_end]
                else:
                    # Wrap around read
                    split_point = self.capacity - self.tail
                    output[:split_point] = self.buffer[self.tail:]
                    output[split_point:] = self.buffer[:read_end]

                # Update buffer state
                self.tail = read_end
                self.count -= length

            # Update metrics
            read_time = (time.time() - start_time) * 1000000  # microseconds
            self.metrics['reads'] += 1
            self.metrics['average_read_time_us'] = (
                (self.metrics['average_read_time_us'] * (self.metrics['reads'] - 1) + read_time) /
                self.metrics['reads']
            )

            # Check constitutional compliance
            if read_time > 50:  # 50 microseconds for buffer read
                logger.warning(f"Circular buffer read {read_time:.1f}μs exceeds 50μs target")

            return output

        except Exception as e:
            logger.error(f"Failed to read from circular buffer: {e}")
            return None

    def get_stats(self) -> Dict[str, Any]:
        """Get circular buffer statistics"""
        return {
            'capacity': self.capacity,
            'count': self.count,
            'utilization_percentage': (self.count / self.capacity) * 100,
            'metrics': self.metrics.copy(),
            'buffer_size_mb': self.size_bytes / (1024 * 1024)
        }

    def clear(self):
        """Clear circular buffer"""
        with self.lock:
            self.head = 0
            self.tail = 0
            self.count = 0
            self.buffer.fill(0)


# Global memory pool instance
_memory_pool = None
_pool_lock = threading.Lock()


def get_memory_pool(initial_size_mb: int = 100, max_size_mb: int = 1000) -> MemoryPool:
    """Get or create global memory pool instance"""
    global _memory_pool
    with _pool_lock:
        if _memory_pool is None:
            _memory_pool = MemoryPool(initial_size_mb, max_size_mb)
        return _memory_pool


def create_circular_buffer(capacity: int, dtype: np.dtype = np.float32) -> CircularBuffer:
    """Create circular buffer using global memory pool"""
    return CircularBuffer(capacity, dtype)


def shutdown_memory_pool():
    """Shutdown memory pool and cleanup resources"""
    global _memory_pool
    with _pool_lock:
        if _memory_pool:
            _memory_pool.clear_all_pools()
            _memory_pool = None
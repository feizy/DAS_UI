"""
Redis Cache Manager for DAS UI System
Constitution-compliant real-time data caching for <100ms latency requirement
"""

import logging
import time
import json
import pickle
from typing import Dict, Any, Optional, List, Union
from dataclasses import asdict
import numpy as np
import redis
from redis.connection import ConnectionPool

from ..data.models import SignalWaveform, SystemStatus

logger = logging.getLogger(__name__)


class RedisManager:
    """
    High-performance Redis caching manager for real-time DAS data

    Constitution Requirement: <100ms latency for all cached data operations
    Provides sub-millisecond access to real-time signal data and system state
    """

    def __init__(self, host: str = "localhost", port: int = 6379, db: int = 0):
        """
        Initialize Redis connection with connection pooling for performance

        Args:
            host: Redis server host
            port: Redis server port
            db: Redis database number
        """
        self.host = host
        self.port = port
        self.db = db

        # Performance-optimized connection pool
        self.pool = ConnectionPool(
            host=host,
            port=port,
            db=db,
            max_connections=20,  # Support concurrent access
            retry_on_timeout=True,
            socket_timeout=0.1,   # 100ms timeout for constitutional compliance
            socket_connect_timeout=0.5
        )

        self.client = None
        self._connected = False
        self._connection_time = None

        # Performance metrics
        self._operation_count = 0
        self._total_latency = 0.0

        logger.info(f"Redis manager initialized for {host}:{port}")

    def connect(self) -> bool:
        """
        Establish Redis connection with constitutional compliance monitoring

        Returns:
            True if connection successful, False otherwise
        """
        start_time = time.time()

        try:
            self.client = redis.Redis(connection_pool=self.pool)

            # Test connection with ping
            ping_result = self.client.ping()

            if ping_result:
                self._connected = True
                self._connection_time = time.time()

                connection_latency = (time.time() - start_time) * 1000
                logger.info(f"Redis connected successfully in {connection_latency:.2f}ms")

                # Check constitutional compliance
                if connection_latency > 100:
                    logger.warning(f"Redis connection latency {connection_latency:.2f}ms exceeds 100ms target")

                return True
            else:
                logger.error("Redis ping failed")
                return False

        except Exception as e:
            logger.error(f"Redis connection failed: {e}")
            self._connected = False
            return False

    def disconnect(self):
        """Close Redis connection and cleanup resources"""
        if self.client:
            try:
                self.pool.disconnect()
                self._connected = False
                logger.info("Redis disconnected successfully")
            except Exception as e:
                logger.error(f"Redis disconnection error: {e}")

    @property
    def is_connected(self) -> bool:
        """Check if Redis is connected and responsive"""
        if not self._connected or not self.client:
            return False

        try:
            return self.client.ping()
        except:
            return False

    def cache_waveform(self, waveform: SignalWaveform, ttl_seconds: int = 60) -> bool:
        """
        Cache signal waveform with constitutional latency monitoring

        Args:
            waveform: SignalWaveform object to cache
            ttl_seconds: Time to live in seconds (default 60s for real-time data)

        Returns:
            True if cached successfully, False otherwise
        """
        if not self.is_connected():
            logger.warning("Redis not connected - cannot cache waveform")
            return False

        start_time = time.time()

        try:
            # Create cache key with timestamp for uniqueness
            cache_key = f"waveform:{waveform.timestamp}:{waveform.session_id}"

            # Serialize waveform data efficiently
            cache_data = {
                'timestamp': waveform.timestamp,
                'session_id': waveform.session_id,
                'sampling_rate': waveform.sampling_rate,
                'distance_range': waveform.distance_range,
                'data_hash': hash(waveform.data.tobytes()),  # Quick integrity check
                'data_binary': waveform.data.tobytes(),  # Binary format for efficiency
                'metadata': asdict(waveform.metadata) if waveform.metadata else {}
            }

            # Use pipeline for atomic operation
            pipe = self.client.pipeline()
            pipe.setex(cache_key, ttl_seconds, pickle.dumps(cache_data))

            # Add to session index for retrieval
            session_key = f"session:{waveform.session_id}:waveforms"
            pipe.zadd(session_key, {cache_key: waveform.timestamp})

            # Cleanup old waveforms from session (keep last 1000)
            pipe.zremrangebyrank(session_key, 0, -1001)

            # Execute pipeline
            pipe.execute()

            # Track performance
            latency = (time.time() - start_time) * 1000
            self._track_operation(latency)

            logger.debug(f"Waveform cached in {latency:.2f}ms: {cache_key}")

            # Constitutional compliance check
            if latency > 50:  # 50ms target for cache operations
                logger.warning(f"Waveform cache latency {latency:.2f}ms exceeds 50ms target")

            return True

        except Exception as e:
            logger.error(f"Failed to cache waveform: {e}")
            return False

    def get_cached_waveform(self, session_id: str, timestamp: Optional[float] = None) -> Optional[SignalWaveform]:
        """
        Retrieve cached waveform with constitutional latency monitoring

        Args:
            session_id: Session identifier
            timestamp: Specific timestamp (if None, returns latest)

        Returns:
            SignalWaveform object or None if not found
        """
        if not self.is_connected():
            logger.warning("Redis not connected - cannot retrieve waveform")
            return None

        start_time = time.time()

        try:
            if timestamp is None:
                # Get latest waveform from session
                session_key = f"session:{session_id}:waveforms"
                latest_keys = self.client.zrevrange(session_key, 0, 0)

                if not latest_keys:
                    logger.debug(f"No waveforms found for session {session_id}")
                    return None

                cache_key = latest_keys[0].decode('utf-8')
            else:
                # Get specific waveform
                cache_key = f"waveform:{timestamp}:{session_id}"

            # Retrieve cached data
            cached_data = self.client.get(cache_key)
            if not cached_data:
                logger.debug(f"Waveform not found: {cache_key}")
                return None

            # Deserialize waveform
            cache_data = pickle.loads(cached_data)

            # Reconstruct waveform
            waveform = SignalWaveform(
                timestamp=cache_data['timestamp'],
                session_id=cache_data['session_id'],
                sampling_rate=cache_data['sampling_rate'],
                distance_range=cache_data['distance_range'],
                data=np.frombuffer(cache_data['data_binary'], dtype=np.float32)
            )

            # Verify data integrity
            if hash(waveform.data.tobytes()) != cache_data['data_hash']:
                logger.error(f"Data integrity check failed for {cache_key}")
                return None

            # Track performance
            latency = (time.time() - start_time) * 1000
            self._track_operation(latency)

            logger.debug(f"Waveform retrieved in {latency:.2f}ms: {cache_key}")

            # Constitutional compliance check
            if latency > 20:  # 20ms target for retrieval
                logger.warning(f"Waveform retrieval latency {latency:.2f}ms exceeds 20ms target")

            return waveform

        except Exception as e:
            logger.error(f"Failed to retrieve cached waveform: {e}")
            return None

    def cache_system_status(self, status: SystemStatus, ttl_seconds: int = 30) -> bool:
        """
        Cache system status for real-time monitoring

        Args:
            status: SystemStatus object to cache
            ttl_seconds: Time to live in seconds

        Returns:
            True if cached successfully, False otherwise
        """
        if not self.is_connected():
            return False

        start_time = time.time()

        try:
            cache_key = "system:status:current"
            status_data = asdict(status)

            self.client.setex(cache_key, ttl_seconds, json.dumps(status_data))

            # Track performance
            latency = (time.time() - start_time) * 1000
            self._track_operation(latency)

            logger.debug(f"System status cached in {latency:.2f}ms")
            return True

        except Exception as e:
            logger.error(f"Failed to cache system status: {e}")
            return False

    def get_system_status(self) -> Optional[SystemStatus]:
        """Retrieve cached system status"""
        if not self.is_connected():
            return None

        try:
            cache_key = "system:status:current"
            status_data = self.client.get(cache_key)

            if status_data:
                status_dict = json.loads(status_data)
                return SystemStatus(**status_dict)

            return None

        except Exception as e:
            logger.error(f"Failed to retrieve system status: {e}")
            return None

    def get_performance_stats(self) -> Dict[str, Any]:
        """
        Get Redis performance statistics for constitutional compliance monitoring

        Returns:
            Dictionary with performance metrics
        """
        stats = {
            'connected': self.is_connected(),
            'connection_time': self._connection_time,
            'operation_count': self._operation_count,
            'average_latency_ms': self._total_latency / max(self._operation_count, 1)
        }

        if self.is_connected() and self.client:
            try:
                # Get Redis info
                redis_info = self.client.info()
                stats.update({
                    'redis_version': redis_info.get('redis_version'),
                    'used_memory_mb': redis_info.get('used_memory', 0) / (1024 * 1024),
                    'connected_clients': redis_info.get('connected_clients', 0),
                    'total_commands_processed': redis_info.get('total_commands_processed', 0)
                })
            except Exception as e:
                logger.error(f"Failed to get Redis info: {e}")

        return stats

    def clear_session_data(self, session_id: str) -> bool:
        """
        Clear all cached data for a specific session

        Args:
            session_id: Session identifier to clear

        Returns:
            True if cleared successfully, False otherwise
        """
        if not self.is_connected():
            return False

        try:
            session_key = f"session:{session_id}:waveforms"
            waveform_keys = self.client.zrange(session_key, 0, -1)

            if waveform_keys:
                # Delete all waveform data for session
                pipe = self.client.pipeline()
                for key in waveform_keys:
                    pipe.delete(key.decode('utf-8'))
                pipe.delete(session_key)
                pipe.execute()

            logger.info(f"Cleared cached data for session {session_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to clear session data: {e}")
            return False

    def _track_operation(self, latency_ms: float):
        """Track operation latency for performance monitoring"""
        self._operation_count += 1
        self._total_latency += latency_ms

        # Log performance warnings for constitutional compliance
        if latency_ms > 100:
            logger.error(f"Redis operation latency {latency_ms:.2f}ms violates 100ms constitutional requirement")
        elif latency_ms > 50:
            logger.warning(f"Redis operation latency {latency_ms:.2f}ms exceeds 50ms target")


# Global Redis manager instance
_redis_manager = None


def get_redis_manager() -> RedisManager:
    """Get or create global Redis manager instance"""
    global _redis_manager
    if _redis_manager is None:
        _redis_manager = RedisManager()
        _redis_manager.connect()
    return _redis_manager


def shutdown_redis_manager():
    """Shutdown Redis manager and cleanup connections"""
    global _redis_manager
    if _redis_manager:
        _redis_manager.disconnect()
        _redis_manager = None
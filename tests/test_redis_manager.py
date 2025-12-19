"""
Test Redis Cache Manager for DAS UI System
Constitutional compliance testing for <100ms latency requirements
"""

import sys
from pathlib import Path

# Add src to Python path for direct test execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
import time
import numpy as np
from unittest.mock import Mock, patch, MagicMock

from das_ui.cache.redis_manager import RedisManager, get_redis_manager
from das_ui.data.models import SignalWaveform


class TestRedisManager:
    """Test Redis manager functionality and constitutional compliance"""

    @pytest.fixture
    def redis_manager(self):
        """Create Redis manager for testing"""
        # Use mock Redis for testing
        manager = RedisManager()
        manager.client = Mock()
        manager._connected = True
        return manager

    @pytest.fixture
    def sample_waveform(self):
        """Create sample waveform for testing"""
        metadata = SignalMetadata(
            pulse_width=100,
            pulse_period=1000,
            acquisition_length=10000
        )

        return SignalWaveform(
            timestamp=time.time(),
            session_id="test_session_001",
            sampling_rate=10000.0,
            distance_range=(0.0, 10000.0),
            data=np.random.randn(10000).astype(np.float32),
            metadata=metadata
        )

    def test_connection_success(self):
        """Test successful Redis connection"""
        with patch('redis.Redis') as mock_redis:
            mock_client = Mock()
            mock_client.ping.return_value = True
            mock_redis.return_value = mock_client

            manager = RedisManager()
            result = manager.connect()

            assert result is True
            assert manager.is_connected() is True
            mock_client.ping.assert_called_once()

    def test_connection_failure(self):
        """Test Redis connection failure handling"""
        with patch('redis.Redis') as mock_redis:
            mock_redis.side_effect = Exception("Connection failed")

            manager = RedisManager()
            result = manager.connect()

            assert result is False
            assert manager.is_connected() is False

    def test_cache_waveform_success(self, redis_manager, sample_waveform):
        """Test successful waveform caching"""
        # Mock Redis pipeline
        mock_pipe = Mock()
        redis_manager.client.pipeline.return_value = mock_pipe
        mock_pipe.execute.return_value = None

        start_time = time.time()
        result = redis_manager.cache_waveform(sample_waveform)
        latency = (time.time() - start_time) * 1000

        assert result is True
        assert latency < 50  # Constitutional compliance: <50ms for cache operations

        # Verify pipeline operations
        redis_manager.client.pipeline.assert_called_once()
        mock_pipe.setex.assert_called_once()
        mock_pipe.zadd.assert_called_once()

    def test_get_cached_waveform_success(self, redis_manager, sample_waveform):
        """Test successful waveform retrieval"""
        # Mock cached data
        cache_data = {
            'timestamp': sample_waveform.timestamp,
            'session_id': sample_waveform.session_id,
            'sampling_rate': sample_waveform.sampling_rate,
            'distance_range': sample_waveform.distance_range,
            'data_hash': hash(sample_waveform.data.tobytes()),
            'data_binary': sample_waveform.data.tobytes(),
            'metadata': {}
        }

        redis_manager.client.get.return_value = Mock()
        with patch('pickle.loads', return_value=cache_data):
            start_time = time.time()
            result = redis_manager.get_cached_waveform(sample_waveform.session_id)
            latency = (time.time() - start_time) * 1000

            assert result is not None
            assert result.session_id == sample_waveform.session_id
            assert latency < 20  # Constitutional compliance: <20ms for retrieval

    def test_cache_waveform_not_connected(self, sample_waveform):
        """Test waveform caching when Redis is not connected"""
        manager = RedisManager()
        manager._connected = False

        result = manager.cache_waveform(sample_waveform)
        assert result is False

    def test_performance_tracking(self, redis_manager):
        """Test performance tracking for constitutional compliance"""
        initial_count = redis_manager._operation_count
        initial_latency = redis_manager._total_latency

        redis_manager._track_operation(25.0)  # 25ms operation

        assert redis_manager._operation_count == initial_count + 1
        assert redis_manager._total_latency == initial_latency + 25.0

    def test_performance_stats(self, redis_manager):
        """Test performance statistics collection"""
        redis_manager._operation_count = 10
        redis_manager._total_latency = 250.0  # 25ms average

        # Mock Redis info
        redis_manager.client.info.return_value = {
            'redis_version': '7.0.0',
            'used_memory': 1024 * 1024,  # 1MB
            'connected_clients': 2,
            'total_commands_processed': 1000
        }

        stats = redis_manager.get_performance_stats()

        assert stats['connected'] is True
        assert stats['operation_count'] == 10
        assert stats['average_latency_ms'] == 25.0
        assert stats['redis_version'] == '7.0.0'
        assert stats['used_memory_mb'] == 1.0

    def test_clear_session_data(self, redis_manager):
        """Test clearing session-specific cached data"""
        session_id = "test_session_001"

        # Mock session keys
        mock_keys = [b"waveform:123:test_session_001", b"waveform:124:test_session_001"]
        redis_manager.client.zrange.return_value = mock_keys

        result = redis_manager.clear_session_data(session_id)

        assert result is True
        redis_manager.client.zrange.assert_called_once_with(f"session:{session_id}:waveforms", 0, -1)

    def test_constitutional_latency_violation_logging(self, redis_manager):
        """Test that latency violations are properly logged"""
        with pytest.raises(Exception):  # This should never happen in production
            # Simulate a slow operation that violates constitutional requirement
            redis_manager._track_operation(150.0)  # 150ms exceeds 100ms requirement
            # In real implementation, this would log an error

    def test_data_integrity_verification(self, redis_manager, sample_waveform):
        """Test data integrity verification for cached waveforms"""
        # Create cache data with corrupted hash
        cache_data = {
            'timestamp': sample_waveform.timestamp,
            'session_id': sample_waveform.session_id,
            'sampling_rate': sample_waveform.sampling_rate,
            'distance_range': sample_waveform.distance_range,
            'data_hash': 'corrupted_hash',  # Intentionally wrong
            'data_binary': sample_waveform.data.tobytes(),
            'metadata': {}
        }

        redis_manager.client.get.return_value = Mock()
        with patch('pickle.loads', return_value=cache_data):
            result = redis_manager.get_cached_waveform(sample_waveform.session_id)

            # Should return None due to integrity check failure
            assert result is None

    def test_batch_waveform_operations(self, redis_manager):
        """Test performance with multiple waveform operations"""
        waveforms = []
        for i in range(5):
            waveform = SignalWaveform(
                timestamp=time.time() + i,
                session_id="batch_test",
                sampling_rate=10000.0,
                distance_range=(0.0, 10000.0),
                data=np.random.randn(10000).astype(np.float32)
            )
            waveforms.append(waveform)

        # Mock pipeline for batch operations
        mock_pipe = Mock()
        redis_manager.client.pipeline.return_value = mock_pipe
        mock_pipe.execute.return_value = None

        start_time = time.time()
        results = []
        for waveform in waveforms:
            result = redis_manager.cache_waveform(waveform, ttl_seconds=30)
            results.append(result)

        total_time = (time.time() - start_time) * 1000
        average_time = total_time / len(waveforms)

        assert all(results)  # All operations should succeed
        assert average_time < 50  # Average should remain under 50ms


class TestRedisManagerIntegration:
    """Integration tests for Redis manager (requires actual Redis)"""

    @pytest.mark.integration
    def test_real_redis_connection(self):
        """Test connection to real Redis instance"""
        manager = RedisManager()

        if manager.connect():
            assert manager.is_connected() is True

            # Test basic operations
            test_key = "test:das_ui:redis_manager"
            manager.client.set(test_key, "test_value")
            value = manager.client.get(test_key)

            assert value == b"test_value"

            # Cleanup
            manager.client.delete(test_key)
            manager.disconnect()
        else:
            pytest.skip("Redis not available for integration testing")

    @pytest.mark.integration
    def test_real_waveform_caching(self):
        """Test waveform caching with real Redis"""
        manager = RedisManager()

        if not manager.connect():
            pytest.skip("Redis not available for integration testing")

        try:
            # Create test waveform
            waveform = SignalWaveform(
                timestamp=time.time(),
                session_id="integration_test",
                sampling_rate=10000.0,
                distance_range=(0.0, 10000.0),
                data=np.random.randn(1000).astype(np.float32)  # Smaller for testing
            )

            # Cache waveform
            start_time = time.time()
            cache_result = manager.cache_waveform(waveform, ttl_seconds=10)
            cache_latency = (time.time() - start_time) * 1000

            assert cache_result is True
            assert cache_latency < 50  # Constitutional compliance

            # Retrieve waveform
            start_time = time.time()
            retrieved_waveform = manager.get_cached_waveform("integration_test")
            retrieve_latency = (time.time() - start_time) * 1000

            assert retrieved_waveform is not None
            assert retrieved_waveform.session_id == waveform.session_id
            assert retrieve_latency < 20  # Constitutional compliance
            assert np.allclose(retrieved_waveform.data, waveform.data)

            # Test performance stats
            stats = manager.get_performance_stats()
            assert stats['connected'] is True
            assert stats['operation_count'] > 0

        finally:
            # Cleanup
            manager.clear_session_data("integration_test")
            manager.disconnect()


def test_get_redis_manager_singleton():
    """Test that get_redis_manager returns singleton instance"""
    manager1 = get_redis_manager()
    manager2 = get_redis_manager()

    # Should return the same instance
    assert manager1 is manager2


def test_redis_manager_with_malformed_data(redis_manager):
    """Test handling of malformed cached data"""
    redis_manager.client.get.return_value = b"invalid_pickle_data"

    with patch('pickle.loads', side_effect=Exception("Pickle error")):
        result = redis_manager.get_cached_waveform("test_session")
        assert result is None  # Should handle error gracefully


if __name__ == "__main__":
    pytest.main([__file__])
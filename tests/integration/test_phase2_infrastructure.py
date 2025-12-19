"""
Phase 2 Infrastructure Integration Tests
Comprehensive testing of Redis, PostgreSQL, Memory Pool, Error Handling, and Spatial Mapping
Constitutional compliance validation for all components
"""

import sys
from pathlib import Path

# Add src to Python path for direct test execution
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

import pytest
import time
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

# Import all Phase 2 components
from das_ui.cache.redis_manager import get_redis_manager, shutdown_redis_manager
from das_ui.database.connection import get_database_manager, shutdown_database_manager
from das_ui.database.time_series import TimeSeriesStorage
from das_ui.performance.memory_pool import get_memory_pool, create_circular_buffer, shutdown_memory_pool
from das_ui.utils.error_handler import get_error_handler, handle_error, shutdown_error_handler
from das_ui.utils.spatial import SpatialMappingFactory, set_spatial_mapper, clear_spatial_mapper
from das_ui.utils.exceptions import ConstitutionalViolationError, PerformanceViolationError
from das_ui.data.models import SignalWaveform, SignalMetadata


class TestRedisCachingIntegration:
    """Test Redis caching layer integration and constitutional compliance"""

    @pytest.fixture(scope="class")
    def redis_manager(self):
        """Get Redis manager for testing"""
        manager = get_redis_manager()
        if not manager.is_connected():
            pytest.skip("Redis not available for integration testing")
        yield manager
        # Cleanup not needed - global instance

    def test_redis_waveform_caching_performance(self, redis_manager):
        """Test Redis waveform caching with <100ms constitutional requirement"""
        # Create test waveform
        metadata = SignalMetadata(
            pulse_width=100,
            pulse_period=1000,
            acquisition_length=10000
        )
        waveform = SignalWaveform(
            timestamp=time.time(),
            session_id="perf_test_001",
            sampling_rate=10000.0,
            distance_range=(0.0, 10000.0),
            data=np.random.randn(10000).astype(np.float32),
            metadata=metadata
        )

        # Test caching performance
        start_time = time.time()
        cache_result = redis_manager.cache_waveform(waveform)
        cache_latency = (time.time() - start_time) * 1000

        assert cache_result is True
        assert cache_latency < 50  # Constitutional requirement: <50ms for cache operations

        # Test retrieval performance
        start_time = time.time()
        retrieved_waveform = redis_manager.get_cached_waveform("perf_test_001")
        retrieve_latency = (time.time() - start_time) * 1000

        assert retrieved_waveform is not None
        assert retrieve_latency < 20  # Constitutional requirement: <20ms for retrieval
        assert np.array_equal(retrieved_waveform.data, waveform.data)

    def test_redis_concurrent_operations(self, redis_manager):
        """Test Redis performance under concurrent load"""
        import threading
        import queue

        results = queue.Queue()
        errors = queue.Queue()

        def cache_worker(worker_id):
            try:
                for i in range(10):
                    waveform = SignalWaveform(
                        timestamp=time.time() + i,
                        session_id=f"concurrent_test_{worker_id}_{i}",
                        sampling_rate=10000.0,
                        distance_range=(0.0, 10000.0),
                        data=np.random.randn(1000).astype(np.float32)
                    )

                    start_time = time.time()
                    result = redis_manager.cache_waveform(waveform)
                    latency = (time.time() - start_time) * 1000

                    results.put(('cache', worker_id, i, latency, result))
            except Exception as e:
                errors.put(e)

        # Start multiple threads
        threads = []
        for i in range(5):
            thread = threading.Thread(target=cache_worker, args=(i,))
            threads.append(thread)
            thread.start()

        # Wait for completion
        for thread in threads:
            thread.join()

        # Check results
        cache_operations = 0
        total_latency = 0

        while not results.empty():
            operation, worker_id, op_id, latency, result = results.get()
            if operation == 'cache':
                cache_operations += 1
                total_latency += latency
                assert result is True
                assert latency < 100  # Constitutional compliance under load

        assert cache_operations == 50  # 5 threads * 10 operations each
        avg_latency = total_latency / cache_operations
        assert avg_latency < 50  # Average should still be under 50ms

    def test_redis_memory_usage_monitoring(self, redis_manager):
        """Test Redis memory usage and performance monitoring"""
        initial_stats = redis_manager.get_performance_stats()

        # Cache multiple waveforms
        for i in range(10):
            waveform = SignalWaveform(
                timestamp=time.time() + i,
                session_id=f"memory_test_{i}",
                sampling_rate=10000.0,
                distance_range=(0.0, 10000.0),
                data=np.random.randn(5000).astype(np.float32)  # Large data
            )
            redis_manager.cache_waveform(waveform)

        final_stats = redis_manager.get_performance_stats()

        # Verify metrics updated
        assert final_stats['operation_count'] > initial_stats['operation_count']
        assert final_stats['average_latency_ms'] > 0

        # Test memory usage tracking
        if 'used_memory_mb' in final_stats:
            assert final_stats['used_memory_mb'] >= 0


class TestPostgreSQLIntegration:
    """Test PostgreSQL time-series storage integration"""

    @pytest.fixture(scope="class")
    def db_components(self):
        """Setup database components for testing"""
        db_manager = get_database_manager()
        if not db_manager.is_connected():
            pytest.skip("PostgreSQL not available for integration testing")

        # Setup time-series storage
        time_series = TimeSeriesStorage(db_manager)

        yield db_manager, time_series

        # Cleanup test data
        try:
            time_series.clear_session_data("integration_test")
        except:
            pass

    def test_postgres_alert_generation_performance(self, db_components):
        """Test 500ms constitutional requirement for alert generation"""
        db_manager, time_series = db_components

        # Create test alert
        alert_data = {
            'session_id': 'perf_test_001',
            'alert_type': 'threshold',
            'severity': 'high',
            'source': 'laser',
            'distance_m': 1000.0,
            'message': 'Performance test alert'
        }

        # Test alert storage performance
        start_time = time.time()
        result = time_series.store_alert(alert_data)
        storage_latency = (time.time() - start_time) * 1000

        assert result is True
        assert storage_latency < 500  # Constitutional requirement: <500ms for alert generation

        # Test alert retrieval
        alerts = time_series.get_alerts(session_id='perf_test_001')
        assert len(alerts) == 1
        assert alerts[0]['message'] == 'Performance test alert'

    def test_postgres_batch_alert_performance(self, db_components):
        """Test batch alert storage performance"""
        db_manager, time_series = db_components

        # Create multiple alerts
        alerts_data = []
        for i in range(100):
            alerts_data.append({
                'session_id': 'batch_test_001',
                'alert_type': 'threshold',
                'severity': 'medium',
                'source': 'fpga',
                'distance_m': float(i * 10),
                'message': f'Batch alert {i}'
            })

        # Test batch storage
        start_time = time.time()
        result = time_series.store_batch_alerts(alerts_data)
        batch_latency = (time.time() - start_time) * 1000

        assert result is True
        avg_latency = batch_latency / len(alerts_data)
        assert avg_latency < 10  # Should be much faster per alert in batch

        # Verify all alerts stored
        alerts = time_series.get_alerts(session_id='batch_test_001', limit=200)
        assert len(alerts) == 100

    def test_postgres_constitutional_compliance_stats(self, db_components):
        db_manager, time_series = db_components

        # Create alerts with various latencies
        for i in range(10):
            alert_data = {
                'session_id': 'compliance_test',
                'alert_type': 'threshold',
                'severity': 'high' if i % 2 == 0 else 'medium',
                'source': 'laser',
                'distance_m': float(i * 100),
                'message': f'Compliance test alert {i}',
                'generation_latency_ms': 300 + (i * 50)  # 300-750ms range
            }
            time_series.store_alert(alert_data)

        # Get compliance statistics
        stats = time_series.get_constitutional_compliance_stats(
            session_id='compliance_test'
        )

        assert 'alert_generation' in stats
        alert_stats = stats['alert_generation']
        assert alert_stats['total_alerts'] == 10
        assert alert_stats['compliance_percentage'] >= 50  # At least half should be under 500ms
        assert alert_stats['constitutional_requirement'] == '500ms'


class TestMemoryPoolIntegration:
    """Test memory pool management integration"""

    @pytest.fixture
    def memory_pool(self):
        """Get memory pool for testing"""
        return get_memory_pool(initial_size_mb=50, max_size_mb=200)

    def test_memory_pool_concurrent_access(self, memory_pool):
        """Test memory pool under concurrent access"""
        import threading

        results = []
        errors = []

        def worker(worker_id):
            try:
                for i in range(20):
                    # Get array from pool
                    array = memory_pool.get_array((1000, 10), np.float32)
                    assert array.shape == (1000, 10)

                    # Use array
                    array.fill(float(worker_id + i))

                    # Return to pool
                    memory_pool.return_array(array)

                    results.append(True)
            except Exception as e:
                errors.append(e)

        # Start multiple threads
        threads = []
        for i in range(10):
            thread = threading.Thread(target=worker, args=(i,))
            threads.append(thread)
            thread.start()

        # Wait for completion
        for thread in threads:
            thread.join()

        # Verify no errors and all operations succeeded
        assert len(errors) == 0
        assert len(results) == 200  # 10 threads * 20 operations each

    def test_circular_buffer_performance(self, memory_pool):
        """Test circular buffer performance with constitutional compliance"""
        buffer = create_circular_buffer(capacity=10000, dtype=np.float32)

        # Test write performance
        start_time = time.time()
        for i in range(100):
            data = np.random.randn(100).astype(np.float32)
            result = buffer.write(data)
            assert result is True

        total_write_time = (time.time() - start_time) * 1000
        avg_write_time = total_write_time / 100

        assert avg_write_time < 1  # Average should be under 1ms per write

        # Test read performance
        start_time = time.time()
        for i in range(50):
            data = buffer.read(50)
            assert data is not None
            assert len(data) == 50

        total_read_time = (time.time() - start_time) * 1000
        avg_read_time = total_read_time / 50

        assert avg_read_time < 0.5  # Average should be under 0.5ms per read

        # Check buffer statistics
        stats = buffer.get_stats()
        assert stats['metrics']['writes'] == 100
        assert stats['metrics']['reads'] == 50
        assert stats['metrics']['average_write_time_us'] < 1000  # <1ms in microseconds

    def test_memory_pool_constitutional_compliance(self, memory_pool):
        """Test memory pool constitutional compliance for <100ms operations"""
        # Test large number of allocations
        start_time = time.time()

        arrays = []
        for i in range(1000):
            array = memory_pool.get_array((100, 100), np.float32)  # 40KB each
            arrays.append(array)

        total_allocation_time = (time.time() - start_time) * 1000
        avg_allocation_time = total_allocation_time / 1000

        assert avg_allocation_time < 0.1  # Average should be under 0.1ms per allocation

        # Test return performance
        start_time = time.time()
        for array in arrays:
            memory_pool.return_array(array)

        total_return_time = (time.time() - start_time) * 1000
        avg_return_time = total_return_time / 1000

        assert avg_return_time < 0.05  # Average should be under 0.05ms per return

        # Check memory stats
        stats = memory_pool.get_memory_stats()
        assert stats['pool_metrics']['allocations'] == 1000
        assert stats['pool_metrics']['average_allocation_time_ms'] < 0.1


class TestErrorHandlingIntegration:
    """Test error handling infrastructure integration"""

    def test_error_handling_performance_compliance(self):
        """Test error handling <100ms constitutional requirement"""
        from das_ui.utils.exceptions import ErrorContext

        error_handler = get_error_handler()

        # Create test error
        test_error = ValueError("Test performance error")
        context = ErrorContext(
            session_id="perf_test",
            component="test_component",
            operation="test_operation"
        )

        # Test error handling performance
        start_time = time.time()
        result = handle_error(test_error, context)
        handling_time = (time.time() - start_time) * 1000

        assert result is True
        assert handling_time < 100  # Constitutional requirement: <100ms for error handling

        # Wait for background processing
        time.sleep(0.1)

        # Verify error was processed
        stats = error_handler.get_error_stats()
        assert stats['metrics']['errors_handled'] >= 1

    def test_constitutional_violation_handling(self):
        """Test handling of constitutional violations"""
        from das_ui.utils.exceptions import ErrorContext

        error_handler = get_error_handler()

        # Create constitutional violation
        violation = ConstitutionalViolationError(
            requirement="<100ms latency",
            actual_value=150.0,
            target_value=100.0,
            component="test_processor"
        )

        context = ErrorContext(
            session_id="violation_test",
            component="test_processor",
            operation="critical_operation"
        )

        # Handle violation
        result = handle_error(violation, context)

        assert result is True

        # Wait for processing
        time.sleep(0.1)

        # Check violation tracking
        stats = error_handler.get_error_stats()
        assert stats['metrics']['constitutional_violations'] >= 1

        # Check error collector
        collector_stats = error_handler.error_collector.get_error_summary()
        assert collector_stats['constitutional_violations'] >= 1

    def test_error_recovery_mechanisms(self):
        """Test error recovery mechanisms"""
        from das_ui.utils.exceptions import ErrorContext, HardwareInterfaceError

        error_handler = get_error_handler()

        # Register custom recovery strategy
        def custom_recovery(error):
            if isinstance(error, HardwareInterfaceError):
                # Simulate successful recovery
                return True
            return False

        error_handler.register_recovery_strategy(HardwareInterfaceError, custom_recovery)

        # Create hardware error
        hardware_error = HardwareInterfaceError(
            interface_type="RS232",
            operation="read_laser_power",
            component="laser_interface"
        )

        context = ErrorContext(
            session_id="recovery_test",
            component="laser_interface",
            operation="read_laser_power"
        )

        # Handle error with recovery
        result = handle_error(hardware_error, context, recover=True)

        assert result is True

        # Wait for processing and recovery
        time.sleep(0.2)

        # Check recovery statistics
        stats = error_handler.get_error_stats()
        assert stats['metrics']['errors_recovered'] >= 1


class TestSpatialMappingIntegration:
    """Test spatial mapping integration"""

    def test_spatial_mapping_accuracy_compliance(self):
        """Test ±2.5m constitutional accuracy requirement"""
        # Create calibrated mapper
        mapper = SpatialMappingFactory.create_linear_mapping(
            fiber_length_m=10000,
            accuracy_m=2.5
        )

        # Test accuracy with known points
        test_points = [
            (0, Point3D(x=0, y=0, z=0)),
            (2500, Point3D(x=2500, y=0, z=0)),
            (5000, Point3D(x=5000, y=0, z=0)),
            (7500, Point3D(x=7500, y=0, z=0)),
            (10000, Point3D(x=10000, y=0, z=0))
        ]

        stats = mapper.validate_accuracy(test_points)

        assert stats['mean_error_m'] <= 2.5  # Constitutional requirement
        assert stats['max_error_m'] <= 2.5
        assert stats['compliance_rate'] == 100.0
        assert stats['constitutional_violations'] == 0

    def test_spatial_mapping_performance_compliance(self, mapper):
        """Test spatial mapping <100μs constitutional requirement"""
        # Test transformation performance
        distances = np.random.uniform(0, 10000, 1000)

        start_time = time.time()
        points = []
        for distance in distances:
            point = mapper.distance_to_coordinates(distance)
            if point is not None:
                points.append(point)

        total_time = (time.time() - start_time) * 1000
        avg_time_per_transform = total_time / len(distances)

        assert avg_time_per_transform < 0.1  # Should be under 0.1ms per transform

        # Check performance metrics
        stats = mapper.get_spatial_stats()
        assert stats['performance']['transformations_performed'] >= 1000
        assert stats['performance']['average_transform_time_us'] < 100  # <100μs

    def test_batch_spatial_operations_performance(self, mapper):
        """Test batch spatial operations performance"""
        distances = np.random.uniform(0, 10000, 500)

        # Test batch operation
        start_time = time.time()
        points = mapper.batch_distance_to_coordinates(distances)
        batch_time = (time.time() - start_time) * 1000

        assert len(points) == 500
        assert batch_time < 100  # Should complete within 100ms

        avg_time_per_point = batch_time / 500
        assert avg_time_per_point < 0.2  # <0.2ms per point


class TestPhase2ConstitutionalCompliance:
    """Comprehensive constitutional compliance testing for all Phase 2 components"""

    def test_concurrent_infrastructure_load(self):
        """Test all infrastructure components under concurrent load"""
        import threading
        import queue

        results = queue.Queue()
        errors = queue.Queue()

        def infrastructure_worker(worker_id):
            try:
                # Test Redis caching
                redis_manager = get_redis_manager()
                if redis_manager.is_connected():
                    waveform = SignalWaveform(
                        timestamp=time.time(),
                        session_id=f"load_test_{worker_id}",
                        sampling_rate=10000.0,
                        distance_range=(0.0, 10000.0),
                        data=np.random.randn(1000).astype(np.float32)
                    )
                    redis_start = time.time()
                    redis_manager.cache_waveform(waveform)
                    redis_latency = (time.time() - redis_start) * 1000
                    results.put(('redis', worker_id, redis_latency))

                # Test memory pool
                memory_pool = get_memory_pool()
                array = memory_pool.get_array((100, 10), np.float32)
                memory_pool.return_array(array)

                # Test error handling
                error = ValueError(f"Load test error {worker_id}")
                handle_error(error)

                results.put(('success', worker_id, 'all_components'))

            except Exception as e:
                errors.put((worker_id, e))

        # Start multiple workers
        threads = []
        for i in range(10):
            thread = threading.Thread(target=infrastructure_worker, args=(i,))
            threads.append(thread)
            thread.start()

        # Wait for completion
        for thread in threads:
            thread.join()

        # Analyze results
        redis_latencies = []
        successful_workers = 0

        while not results.empty():
            result_type, worker_id, data = results.get()
            if result_type == 'redis':
                redis_latencies.append(data)
            elif result_type == 'success':
                successful_workers += 1

        # Check constitutional compliance
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert successful_workers >= 8  # At least 80% success rate

        if redis_latencies:
            avg_redis_latency = sum(redis_latencies) / len(redis_latencies)
            assert avg_redis_latency < 100  # Redis operations under load

    def test_end_to_end_infrastructure_workflow(self):
        """Test complete workflow using all Phase 2 infrastructure"""
        # Setup components
        redis_manager = get_redis_manager()
        db_manager = get_database_manager()
        memory_pool = get_memory_pool()
        error_handler = get_error_handler()

        # Create spatial mapper
        mapper = SpatialMappingFactory.create_linear_mapping(
            fiber_length_m=5000,
            accuracy_m=2.5
        )

        session_id = "e2e_test_session"

        # Step 1: Generate signal data and cache in Redis
        metadata = SignalMetadata(
            pulse_width=100,
            pulse_period=1000,
            acquisition_length=5000
        )
        signal_data = memory_pool.get_array((5000,), np.float32)
        signal_data[:] = np.random.randn(5000).astype(np.float32)

        waveform = SignalWaveform(
            timestamp=time.time(),
            session_id=session_id,
            sampling_rate=10000.0,
            distance_range=(0.0, 5000.0),
            data=signal_data,
            metadata=metadata
        )

        # Cache in Redis with performance monitoring
        redis_start = time.time()
        redis_manager.cache_waveform(waveform)
        redis_latency = (time.time() - redis_start) * 1000
        assert redis_latency < 50

        # Step 2: Process data and store performance metrics
        if db_manager.is_connected():
            time_series = TimeSeriesStorage(db_manager)

            # Store performance metric
            metric_data = {
                'session_id': session_id,
                'metric_name': 'processing_latency',
                'metric_type': 'realtime',
                'component': 'data_processor',
                'value': redis_latency,
                'unit': 'ms',
                'constitutional_requirement': '<100ms',
                'threshold_value': 100.0
            }
            time_series.store_performance_metric(metric_data)

        # Step 3: Perform spatial mapping
        test_distance = 2500.0
        spatial_start = time.time()
        coordinates = mapper.distance_to_coordinates(test_distance)
        spatial_latency = (time.time() - spatial_start) * 1000

        assert coordinates is not None
        assert spatial_latency < 1  # Should be very fast

        # Step 4: Test error handling
        try:
            # Simulate error
            raise PerformanceViolationError(
                operation="spatial_mapping",
                actual_latency_ms=spatial_latency,
                target_latency_ms=1.0,
                component="spatial_mapper"
            )
        except Exception as e:
            error_handled = handle_error(e, session_id=session_id)
            assert error_handled

        # Step 5: Cleanup
        memory_pool.return_array(signal_data)

        # Verify end-to-end performance
        total_latency = redis_latency + spatial_latency
        assert total_latency < 100  # Total should be under 100ms

        print(f"E2E Test Results:")
        print(f"  Redis latency: {redis_latency:.2f}ms")
        print(f"  Spatial latency: {spatial_latency:.2f}ms")
        print(f"  Total latency: {total_latency:.2f}ms")
        print(f"  Constitutional compliance: {'✅ PASS' if total_latency < 100 else '❌ FAIL'}")


@pytest.mark.integration
class TestPhase2IntegrationWithExternalDependencies:
    """Integration tests requiring external dependencies"""

    def test_redis_postgres_integration(self):
        """Test Redis and PostgreSQL working together"""
        redis_manager = get_redis_manager()
        db_manager = get_database_manager()

        if not redis_manager.is_connected() or not db_manager.is_connected():
            pytest.skip("Both Redis and PostgreSQL required for this test")

        # Test workflow: Cache in Redis -> Store metadata in PostgreSQL
        session_id = "redis_postgres_test"

        # Cache waveform in Redis
        waveform = SignalWaveform(
            timestamp=time.time(),
            session_id=session_id,
            sampling_rate=10000.0,
            distance_range=(0.0, 10000.0),
            data=np.random.randn(2000).astype(np.float32)
        )

        cache_start = time.time()
        redis_manager.cache_waveform(waveform)
        cache_latency = (time.time() - cache_start) * 1000

        # Store metadata in PostgreSQL
        time_series = TimeSeriesStorage(db_manager)
        metadata_data = {
            'session_id': session_id,
            'start_time': datetime.utcnow(),
            'total_samples_processed': 2000,
            'average_latency_ms': cache_latency,
            'data_quality_score': 0.95
        }

        db_start = time.time()
        time_series.store_session_metadata(metadata_data)
        db_latency = (time.time() - db_start) * 1000

        # Verify both operations meet constitutional requirements
        assert cache_latency < 50
        assert db_latency < 500

        # Verify data integrity
        retrieved_waveform = redis_manager.get_cached_waveform(session_id)
        assert retrieved_waveform is not None
        assert len(retrieved_waveform.data) == 2000

        metadata = time_series.get_session_metadata(session_id)
        assert metadata is not None
        assert metadata['total_samples_processed'] == 2000

        print(f"Redis-PostgreSQL Integration Test:")
        print(f"  Redis cache: {cache_latency:.2f}ms")
        print(f"  PostgreSQL store: {db_latency:.2f}ms")
        print(f"  ✅ Both systems working together constitutionally")


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])
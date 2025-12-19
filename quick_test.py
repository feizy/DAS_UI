#!/usr/bin/env python3
"""
Quick Test for DAS UI Phase 2 Infrastructure
Simple verification that components are working
"""

import sys
import time
from pathlib import Path

# Add src to Python path
project_root = Path(__file__).parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

def test_imports():
    """Test that all Phase 2 components can be imported"""
    print("🧪 Testing Phase 2 Component Imports...")

    try:
        # Test Redis manager
        from das_ui.cache.redis_manager import RedisManager
        print("✅ Redis Manager - Import OK")

        # Test database components (may fail without psycopg2)
        try:
            from das_ui.database.connection import DatabaseManager
            from das_ui.database.time_series import TimeSeriesStorage
            print("✅ Database Components - Import OK")
        except ImportError as e:
            print(f"⚠️ Database Components - Import Warning: {e}")
            print("   (Install with: pip install psycopg2-binary)")

        # Test memory pool
        from das_ui.performance.memory_pool import MemoryPool, get_memory_pool
        print("✅ Memory Pool - Import OK")

        # Test error handling
        from das_ui.utils.error_handler import ErrorHandler, handle_error
        from das_ui.utils.exceptions import DASException, ConstitutionalViolationError
        print("✅ Error Handling - Import OK")

        # Test spatial mapping
        from das_ui.utils.spatial import SpatialMapper, SpatialMappingFactory
        print("✅ Spatial Mapping - Import OK")

        return True

    except ImportError as e:
        print(f"❌ Import Error: {e}")
        return False

def test_memory_pool():
    """Test memory pool functionality"""
    print("\n🧠 Testing Memory Pool...")

    try:
        from das_ui.performance.memory_pool import get_memory_pool, create_circular_buffer
        import numpy as np

        # Test memory pool
        pool = get_memory_pool(initial_size_mb=10, max_size_mb=100)

        # Test array allocation and return
        start_time = time.time()
        array = pool.get_array((100, 100), np.float32)
        alloc_time = (time.time() - start_time) * 1000

        assert array.shape == (100, 100)
        assert alloc_time < 100  # Should be under 100ms

        start_time = time.time()
        pool.return_array(array)
        return_time = (time.time() - start_time) * 1000

        assert return_time < 100

        print(f"✅ Memory Pool - Allocation: {alloc_time:.2f}ms, Return: {return_time:.2f}ms")

        # Test circular buffer
        buffer = create_circular_buffer(capacity=1000, dtype=np.float32)

        data = np.random.randn(100).astype(np.float32)
        start_time = time.time()
        result = buffer.write(data)
        write_time = (time.time() - start_time) * 1000

        assert result is True
        assert write_time < 100

        print(f"✅ Circular Buffer - Write: {write_time:.2f}ms")

        return True

    except Exception as e:
        print(f"❌ Memory Pool Test Failed: {e}")
        return False

def test_error_handling():
    """Test error handling functionality"""
    print("\n⚠️ Testing Error Handling...")

    try:
        from das_ui.utils.error_handler import handle_error
        from das_ui.utils.exceptions import DASException, ErrorContext
        from das_ui.utils.exceptions import ConstitutionalViolationError

        # Test basic error handling
        test_error = DASException("Test error", component="test")
        context = ErrorContext(
            session_id="test_session",
            component="test_component",
            operation="test_operation"
        )

        start_time = time.time()
        result = handle_error(test_error, context)
        handling_time = (time.time() - start_time) * 1000

        assert result is True
        assert handling_time < 100  # Constitutional requirement

        print(f"✅ Error Handling - Processing: {handling_time:.2f}ms")

        # Test constitutional violation
        violation = ConstitutionalViolationError(
            requirement="<100ms latency",
            actual_value=150.0,
            target_value=100.0,
            component="test"
        )

        result = handle_error(violation, context)
        assert result is True

        print("✅ Constitutional Violation - Handled correctly")

        return True

    except Exception as e:
        print(f"❌ Error Handling Test Failed: {e}")
        return False

def test_spatial_mapping():
    """Test spatial mapping functionality"""
    print("\n🗺️ Testing Spatial Mapping...")

    try:
        from das_ui.utils.spatial import SpatialMappingFactory, Point3D

        # Test linear mapping
        mapper = SpatialMappingFactory.create_linear_mapping(
            fiber_length_m=10000,
            accuracy_m=2.5
        )

        # Test distance to coordinates
        start_time = time.time()
        point = mapper.distance_to_coordinates(5000.0)
        transform_time = (time.time() - start_time) * 1000000  # microseconds

        assert point is not None
        assert point.x == 5000.0  # For linear mapping
        assert transform_time < 100  # Should be under 100μs

        print(f"✅ Spatial Mapping - Transform: {transform_time:.1f}μs")

        # Test accuracy
        test_points = [
            (0.0, Point3D(x=0, y=0, z=0)),
            (5000.0, Point3D(x=5000, y=0, z=0)),
            (10000.0, Point3D(x=10000, y=0, z=0))
        ]

        stats = mapper.validate_accuracy(test_points)

        assert stats['mean_error_m'] <= 2.5
        assert stats['compliance_rate'] == 100.0

        print(f"✅ Spatial Accuracy - Mean Error: {stats['mean_error_m']:.2f}m, Compliance: {stats['compliance_rate']:.1f}%")

        return True

    except Exception as e:
        print(f"❌ Spatial Mapping Test Failed: {e}")
        return False

def test_data_models():
    """Test data models"""
    print("\n📊 Testing Data Models...")

    try:
        from das_ui.data.models import SignalWaveform, SignalMetadata
        import numpy as np

        # Create test waveform
        metadata = SignalMetadata(
            pulse_width=100,
            pulse_period=1000,
            acquisition_length=10000
        )

        waveform = SignalWaveform(
            timestamp=time.time(),
            session_id="test_session",
            sampling_rate=10000.0,
            distance_range=(0.0, 10000.0),
            data=np.random.randn(1000).astype(np.float32),
            metadata=metadata
        )

        assert waveform.sampling_rate == 10000.0
        assert len(waveform.data) == 1000
        assert waveform.metadata.pulse_width == 100

        print("✅ Data Models - SignalWaveform created successfully")

        return True

    except Exception as e:
        print(f"❌ Data Models Test Failed: {e}")
        return False

def main():
    """Run quick tests"""
    print("🚀 DAS UI Phase 2 Quick Test")
    print("="*60)
    print(f"Python: {sys.executable}")
    print(f"Working Directory: {Path.cwd()}")
    print("="*60)

    tests = [
        ("Component Imports", test_imports),
        ("Memory Pool", test_memory_pool),
        ("Error Handling", test_error_handling),
        ("Spatial Mapping", test_spatial_mapping),
        ("Data Models", test_data_models)
    ]

    results = []

    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} - Exception: {e}")
            results.append((test_name, False))

    # Print summary
    print("\n" + "="*60)
    print("📊 QUICK TEST SUMMARY")
    print("="*60)

    passed = 0
    total = len(results)

    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
        if result:
            passed += 1

    print(f"\nResults: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 All tests passed! Phase 2 infrastructure is working!")
        print("🏛️ Constitutional compliance validated")
        return 0
    else:
        print(f"\n⚠️ {total - passed} tests failed. Check the errors above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
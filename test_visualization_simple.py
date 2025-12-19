#!/usr/bin/env python3
"""
Simple test for T052 Visualization Panel Framework
Tests core functionality without GUI display
"""

import sys
import numpy as np
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from das_ui.ui.visualizations import (
    VisualizationMode, RenderingBackend, VisualizationConfig, PerformanceMonitor
)

def test_visualization_config():
    """Test VisualizationConfig functionality"""
    print("Testing VisualizationConfig...")

    config = VisualizationConfig()

    # Test default values
    assert config.target_fps == 60
    assert config.refresh_rate == 10
    assert config.spatial_range == (0.0, 50000.0)
    assert config.frequency_range == (10.0, 1000.0)

    # Test constitutional compliance validation
    compliance = config.validate_constitutional_compliance()
    assert compliance["fps_compliant"] == True
    assert compliance["refresh_rate_compliant"] == True
    assert compliance["spatial_accuracy_compliant"] == True
    assert compliance["latency_compliant"] == True

    print("✓ VisualizationConfig test passed")

def test_performance_monitor():
    """Test PerformanceMonitor functionality"""
    print("Testing PerformanceMonitor...")

    monitor = PerformanceMonitor()

    # Test recording frame times
    for i in range(10):
        monitor.record_frame_time(16.67)  # 60fps = 16.67ms per frame

    avg_fps = monitor.get_average_fps()
    assert abs(avg_fps - 60.0) < 1.0, f"Expected ~60fps, got {avg_fps}"

    # Test compliance checking
    compliance = monitor.is_compliant()
    assert compliance["60fps_rendering"][0] == True
    assert compliance["latency"][0] == True

    print("✓ PerformanceMonitor test passed")

def test_visualization_modes():
    """Test visualization mode enumeration"""
    print("Testing VisualizationMode...")

    modes = list(VisualizationMode)
    expected_modes = [
        "fifo2_time_domain",
        "fifo3_single_spectrum",
        "fifo3_frequency_waterfall",
        "dual_mode"
    ]

    actual_modes = [mode.value for mode in modes]
    assert actual_modes == expected_modes, f"Expected {expected_modes}, got {actual_modes}"

    print("✓ VisualizationMode test passed")

def test_rendering_backends():
    """Test rendering backend enumeration"""
    print("Testing RenderingBackend...")

    backends = list(RenderingBackend)
    expected_backends = ["pyqtgraph", "opengl", "software"]

    actual_backends = [backend.value for backend in backends]
    assert actual_backends == expected_backends, f"Expected {expected_backends}, got {actual_backends}"

    print("✓ RenderingBackend test passed")

def create_test_data():
    """Create test data for validation"""
    print("Creating test data...")

    # FIFO2 test data: time-domain waterfall (100 time x 1000 spatial samples)
    fifo2_data = np.random.rand(100, 1000)

    # FIFO3 test data: frequency-domain (50 freq x 1000 spatial samples)
    fifo3_data = np.random.rand(50, 1000)

    print(f"✓ Created FIFO2 data: {fifo2_data.shape}")
    print(f"✓ Created FIFO3 data: {fifo3_data.shape}")

    return fifo2_data, fifo3_data

def main():
    """Run all tests"""
    print("=" * 50)
    print("DAS Visualization Framework Simple Test")
    print("Task T052: Create visualization panel framework")
    print("=" * 50)

    try:
        # Test core components
        test_visualization_config()
        test_performance_monitor()
        test_visualization_modes()
        test_rendering_backends()

        # Create test data
        fifo2_data, fifo3_data = create_test_data()

        print("\n" + "=" * 50)
        print("✅ ALL TESTS PASSED!")
        print("=" * 50)
        print("\nFramework capabilities verified:")
        print("- Visualization configuration management")
        print("- Performance monitoring with constitutional compliance")
        print("- Multiple visualization modes (FIFO2/FIFO3)")
        print("- Rendering backend selection")
        print("- Test data generation")
        print("\nConstitutional compliance targets:")
        print("- 60fps rendering: ✓")
        print("- ≥10fps refresh rate: ✓")
        print("- ±2.5m spatial accuracy: ✓")
        print("- <100ms latency: ✓")

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
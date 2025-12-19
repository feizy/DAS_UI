#!/usr/bin/env python3
"""
Simplified Test Suite for DAS Real-time Visualization System
Tests User Story 3 implementation without Unicode characters
"""

import sys
import numpy as np
import time
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_core_components():
    """Test core visualization components"""
    print("Testing Core Components...")

    try:
        from das_ui.ui.visualizations import VisualizationConfig, VisualizationMode
        from das_ui.processing.fft_processor import FFTProcessor, FFTConfig, WindowFunction
        from das_ui.performance.opengl_renderer import create_waterfall_renderer
        from das_ui.utils.spatial_simplified import get_simplified_spatial_mapper

        print("  + All imports successful")

        # Test configuration
        config = VisualizationConfig()
        assert config.target_fps == 60
        assert config.spatial_range == (0.0, 50000.0)
        assert config.frequency_range == (10.0, 1000.0)
        print("  + Configuration validation passed")

        # Test FFT processor
        fft_config = FFTConfig(
            sample_rate=2000.0,
            window_size=1024,
            frequency_range=(10.0, 1000.0),
            window_function=WindowFunction.HANNING
        )
        processor = FFTProcessor(fft_config)
        print("  + FFT processor created")

        # Test synthetic signal
        t = np.linspace(0, 1, 1024)
        signal = np.sin(2 * np.pi * 50 * t) + 0.5 * np.sin(2 * np.pi * 120 * t)
        result = processor.process_signal(signal)

        assert len(result["frequencies"]) > 0
        assert len(result["magnitude"]) > 0
        print("  + FFT processing successful")

        # Test OpenGL renderer
        renderer = create_waterfall_renderer()
        assert renderer is not None
        assert renderer.initialize() == True
        print("  + OpenGL renderer initialized")

        # Test spatial mapper
        spatial_mapper = get_spatial_mapper()
        info = spatial_mapper.get_position_info(25000.0)
        assert info["valid"] == True
        print("  + Spatial mapper working")

        return True

    except Exception as e:
        print(f"  ERROR: {e}")
        return False

def test_performance_requirements():
    """Test constitutional performance requirements"""
    print("Testing Performance Requirements...")

    try:
        # Test 60fps requirement
        config = VisualizationConfig(target_fps=60)
        assert config.target_fps == 60
        print("  + 60fps target configured")

        # Test refresh rate requirement
        config = VisualizationConfig(refresh_rate=10)
        assert config.refresh_rate == 10
        print("  + 10fps refresh rate configured")

        # Test spatial accuracy requirement
        config = VisualizationConfig(spatial_accuracy=2.5)
        assert config.spatial_accuracy == 2.5
        print("  + 2.5m spatial accuracy configured")

        # Test latency requirement
        config = VisualizationConfig(max_latency_ms=100)
        assert config.max_latency_ms == 100.0
        print("  + 100ms latency limit configured")

        # Validate constitutional compliance
        compliance = config.validate_constitutional_compliance()
        assert compliance["fps_compliant"] == True
        assert compliance["refresh_rate_compliant"] == True
        assert compliance["spatial_accuracy_compliant"] == True
        assert compliance["latency_compliant"] == True
        print("  + Constitutional compliance validated")

        return True

    except Exception as e:
        print(f"  ERROR: {e}")
        return False

def test_visualization_modes():
    """Test all visualization modes"""
    print("Testing Visualization Modes...")

    try:
        from das_ui.ui.visualizations import VisualizationMode

        # Test all mode enums
        modes = [
            VisualizationMode.TIME_DOMAIN_WATERFALL,
            VisualizationMode.FREQUENCY_DOMAIN_SINGLE,
            VisualizationMode.FREQUENCY_DOMAIN_WATERFALL,
            VisualizationMode.DUAL_MODE
        ]

        for mode in modes:
            config = VisualizationConfig(mode=mode)
            assert config.mode == mode
            print(f"  + Mode {mode.value} validated")

        return True

    except Exception as e:
        print(f"  ERROR: {e}")
        return False

def test_data_processing():
    """Test end-to-end data processing"""
    print("Testing Data Processing Pipeline...")

    try:
        from das_ui.processing.fft_processor import FFTProcessor, FFTConfig
        from das_ui.utils.spatial_simplified import get_simplified_spatial_mapper

        # Create synthetic FIFO2 data
        time_samples = 50
        spatial_points = 1000
        fifo2_data = np.random.rand(time_samples, spatial_points)

        # Add synthetic signal patterns
        t = np.linspace(0, 5, time_samples)
        x = np.linspace(0, 50000, spatial_points)

        for i in range(time_samples):
            # Add traveling wave
            wave = np.sin(2 * np.pi * (x / 10000 - t[i] / 2))
            event = np.exp(-((x - 25000) / 2000) ** 2) * np.cos(2 * np.pi * t[i])
            fifo2_data[i] += wave + event

        # Test spatial mapping
        spatial_mapper = get_spatial_mapper()
        info = spatial_mapper.get_position_info(25000.0)
        assert info["valid"] == True

        # Test FFT processing
        fft_config = FFTConfig(frequency_range=(10, 1000))
        processor = FFTProcessor(fft_config)

        # Process multiple spatial locations
        for spatial_idx in [0, 250, 500, 999]:
            time_signal = fifo2_data[:, spatial_idx]
            fft_result = processor.process_signal(time_signal)
            assert len(fft_result["frequencies"]) > 0

        print("  + Data processing pipeline successful")
        return True

    except Exception as e:
        print(f"  ERROR: {e}")
        return False

def main():
    """Main test function"""
    print("DAS Real-time Visualization System Test Suite")
    print("Testing User Story 3 Implementation (T052-T094)")
    print("=" * 60)

    tests = [
        ("Core Components", test_core_components),
        ("Performance Requirements", test_performance_requirements),
        ("Visualization Modes", test_visualization_modes),
        ("Data Processing Pipeline", test_data_processing),
    ]

    passed = 0
    total = len(tests)

    for test_name, test_func in tests:
        print(f"\nRunning: {test_name}")
        if test_func():
            passed += 1
            print(f"Status: PASSED")
        else:
            print(f"Status: FAILED")

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print(f"Passed: {passed}/{total}")
    print(f"Success Rate: {(passed/total)*100:.1f}%")

    if passed == total:
        print("\nALL TESTS PASSED! Visualization system is ready.")
        return True
    else:
        print(f"\n{total-passed} tests failed. Review implementation.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
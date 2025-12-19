#!/usr/bin/env python3
"""
Core Components Test for DAS Visualization System
Tests basic imports and functionality
"""

import sys
import numpy as np
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_imports():
    """Test basic imports"""
    print("Testing Imports...")

    try:
        # Test FFT processor
        from das_ui.processing.fft_processor import FFTProcessor, FFTConfig, WindowFunction
        print("  + FFT processor imports successful")

        # Test spatial mapper
        from das_ui.utils.spatial_simplified import get_simplified_spatial_mapper
        print("  + Spatial mapper imports successful")

        # Test OpenGL renderer
        from das_ui.performance.opengl_renderer import create_waterfall_renderer
        print("  + OpenGL renderer imports successful")

        # Test visualizations
        from das_ui.ui.visualizations import VisualizationConfig, VisualizationMode
        print("  + Visualization imports successful")

        return True

    except ImportError as e:
        print(f"  ERROR: Import failed - {e}")
        return False
    except Exception as e:
        print(f"  ERROR: Unexpected error - {e}")
        return False

def test_fft_processor():
    """Test FFT processor functionality"""
    print("Testing FFT Processor...")

    try:
        from das_ui.processing.fft_processor import FFTProcessor, FFTConfig, WindowFunction

        # Create configuration
        config = FFTConfig(
            sample_rate=2000.0,
            window_size=1024,
            frequency_range=(10.0, 1000.0),
            window_function=WindowFunction.HANNING
        )

        # Create processor
        processor = FFTProcessor(config)
        print("  + FFT processor created")

        # Test signal processing
        t = np.linspace(0, 1, 1024)
        signal = np.sin(2 * np.pi * 50 * t) + 0.5 * np.sin(2 * np.pi * 120 * t)
        result = processor.process_signal(signal)

        assert len(result["frequencies"]) > 0
        assert len(result["magnitude"]) > 0
        assert result["processing_time_ms"] < 50.0  # Should be fast

        print("  + FFT processing successful")
        return True

    except Exception as e:
        print(f"  ERROR: FFT processor test failed - {e}")
        return False

def test_spatial_mapper():
    """Test spatial mapper functionality"""
    print("Testing Spatial Mapper...")

    try:
        from das_ui.utils.spatial_simplified import get_simplified_spatial_mapper

        # Get mapper
        mapper = get_simplified_spatial_mapper()
        print("  + Spatial mapper created")

        # Test position info
        info = mapper.get_position_info(25000.0)
        assert info["valid"] == True
        assert info["distance"] == 25000.0
        assert "accuracy_m" in info

        print("  + Position mapping successful")
        return True

    except Exception as e:
        print(f"  ERROR: Spatial mapper test failed - {e}")
        return False

def test_opengl_renderer():
    """Test OpenGL renderer functionality"""
    print("Testing OpenGL Renderer...")

    try:
        from das_ui.performance.opengl_renderer import create_waterfall_renderer

        # Create renderer
        renderer = create_waterfall_renderer()
        assert renderer is not None

        # Test initialization
        initialized = renderer.initialize()
        assert initialized == True

        print("  + OpenGL renderer initialized successfully")
        return True

    except Exception as e:
        print(f"  ERROR: OpenGL renderer test failed - {e}")
        return False

def test_visualization_config():
    """Test visualization configuration"""
    print("Testing Visualization Configuration...")

    try:
        from das_ui.ui.visualizations import VisualizationConfig, VisualizationMode

        # Test default configuration
        config = VisualizationConfig()
        assert config.target_fps == 60
        assert config.spatial_range == (0.0, 50000.0)
        assert config.frequency_range == (10.0, 1000.0)

        print("  + Default configuration valid")

        # Test constitutional compliance
        compliance = config.validate_constitutional_compliance()
        assert compliance["fps_compliant"] == True
        assert compliance["refresh_rate_compliant"] == True
        assert compliance["spatial_accuracy_compliant"] == True
        assert compliance["latency_compliant"] == True

        print("  + Constitutional compliance validated")
        return True

    except Exception as e:
        print(f"  ERROR: Configuration test failed - {e}")
        return False

def main():
    """Main test function"""
    print("DAS Core Components Test Suite")
    print("=" * 40)

    tests = [
        ("Basic Imports", test_imports),
        ("FFT Processor", test_fft_processor),
        ("Spatial Mapper", test_spatial_mapper),
        ("OpenGL Renderer", test_opengl_renderer),
        ("Visualization Configuration", test_visualization_config),
    ]

    passed = 0
    total = len(tests)

    for test_name, test_func in tests:
        print(f"\n{test_name}:")
        if test_func():
            passed += 1
            print(f"  Status: PASSED")
        else:
            print(f"  Status: FAILED")

    # Summary
    print("\n" + "=" * 40)
    print("TEST SUMMARY")
    print(f"Passed: {passed}/{total}")
    print(f"Success Rate: {(passed/total)*100:.1f}%")

    if passed == total:
        print("\nAll core components are working correctly!")
        return True
    else:
        print(f"\n{total-passed} tests failed. Check implementation.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
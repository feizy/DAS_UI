#!/usr/bin/env python3
"""
Comprehensive Test Suite for DAS Real-time Visualization System
Tests User Story 3 implementation: T052-T094
Constitutional compliance validation: 60fps, ≥10fps, ±2.5m accuracy, <100ms latency
"""

import sys
import numpy as np
import time
from pathlib import Path
import logging

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

try:
    from PySide6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget, QPushButton
    from PySide6.QtCore import QTimer, Qt
    import pyqtgraph as pg

    from das_ui.ui.visualizations import VisualizationPanel, VisualizationMode, VisualizationConfig
    from das_ui.processing.fft_processor import FFTProcessor, WindowFunction, FFTConfig
    from das_ui.performance.opengl_renderer import RenderConfig, create_waterfall_renderer
    from das_ui.utils.spatial_simplified import get_simplified_spatial_mapper

    GUI_AVAILABLE = True
except ImportError as e:
    logger.warning(f"GUI components not available: {e}")
    GUI_AVAILABLE = False


class VisualizationTestSuite:
    """Comprehensive test suite for visualization system"""

    def __init__(self):
        self.test_results = []
        self.spatial_mapper = get_simplified_spatial_mapper()

    def test_visualization_framework(self):
        """Test T052: Visualization Panel Framework"""
        logger.info("🧪 Testing T052: Visualization Framework")

        try:
            # Test configuration
            config = VisualizationConfig()
            assert config.target_fps == 60
            assert config.spatial_range == (0.0, 50000.0)
            assert config.frequency_range == (10.0, 1000.0)

            # Test constitutional compliance validation
            compliance = config.validate_constitutional_compliance()
            assert compliance["fps_compliant"] == True
            assert compliance["refresh_rate_compliant"] == True
            assert compliance["spatial_accuracy_compliant"] == True
            assert compliance["latency_compliant"] == True

            logger.info("✅ T052: Visualization Framework - PASSED")
            return True

        except Exception as e:
            logger.error(f"❌ T052: Visualization Framework - FAILED: {e}")
            return False

    def test_opengl_renderer(self):
        """Test T053: OpenGL-Accelerated Waterfall Plot Renderer"""
        logger.info("🧪 Testing T053: OpenGL Renderer")

        try:
            # Test renderer creation
            renderer = create_waterfall_renderer()
            assert renderer is not None

            # Test initialization
            assert renderer.initialize() == True

            # Test rendering with test data
            test_data = np.random.rand(100, 1000)
            start_time = time.time()
            success = renderer.render(test_data)
            render_time = (time.time() - start_time) * 1000

            assert success == True

            # Test performance metrics
            metrics = renderer.get_performance_metrics()
            assert metrics["is_60fps_compliant"] == True  # Should be very fast for test data

            logger.info(f"✅ T053: OpenGL Renderer - PASSED (render time: {render_time:.2f}ms)")
            return True

        except Exception as e:
            logger.error(f"❌ T053: OpenGL Renderer - FAILED: {e}")
            return False

    def test_fft_processor(self):
        """Test T062-T066: FFT Processor and Frequency Analysis"""
        logger.info("🧪 Testing T062-T066: FFT Processor")

        try:
            # Test FFT configuration
            fft_config = FFTConfig(
                sample_rate=2000.0,
                window_size=1024,
                frequency_range=(10.0, 1000.0),
                window_function=WindowFunction.HANNING
            )

            # Test FFT processor creation
            processor = FFTProcessor(fft_config)
            assert processor is not None

            # Test synthetic signal processing
            t = np.linspace(0, 1, 1024)
            signal = (np.sin(2 * np.pi * 50 * t) +  # 50Hz component
                     0.5 * np.sin(2 * np.pi * 120 * t) +  # 120Hz component
                     0.2 * np.sin(2 * np.pi * 200 * t) +  # 200Hz component
                     0.1 * np.random.normal(0, 1, 1024))  # Noise

            result = processor.process_signal(signal)

            # Validate results
            assert len(result["frequencies"]) > 0
            assert len(result["magnitude"]) > 0
            assert result["spectral_centroid"] > 0
            assert len(result["peak_frequencies"]) > 0

            # Test constitutional compliance
            assert result["processing_time_ms"] < 10.0  # Should be fast

            metrics = processor.get_performance_metrics()
            assert metrics["is_compliant"] == True

            logger.info(f"✅ T062-T066: FFT Processor - PASSED (processing: {result['processing_time_ms']:.2f}ms)")
            return True

        except Exception as e:
            logger.error(f"❌ T062-T066: FFT Processor - FAILED: {e}")
            return False

    def test_spatial_mapping(self):
        """Test T058/T085: Spatial Position Mapping"""
        logger.info("🧪 Testing Spatial Position Mapping")

        try:
            # Test spatial accuracy (±2.5m requirement)
            test_positions = [100.0, 1000.0, 10000.0, 25000.0, 50000.0]

            for position in test_positions:
                # Test position info
                info = self.spatial_mapper.get_position_info(position)
                assert info["valid"] == True
                assert info["distance"] == position
                assert "spatial_accuracy_m" in info

                # Test accuracy validation
                accuracy_result = self.spatial_mapper.validate_distance_accuracy(
                    position, position + 2.0  # Within ±2.5m
                )
                assert accuracy_result["compliant"] == True

                # Test violation detection
                violation_result = self.spatial_mapper.validate_distance_accuracy(
                    position, position + 5.0  # Beyond ±2.5m
                )
                assert violation_result["compliant"] == False

            logger.info("✅ Spatial Position Mapping - PASSED")
            return True

        except Exception as e:
            logger.error(f"❌ Spatial Position Mapping - FAILED: {e}")
            return False

    def test_visualization_modes(self):
        """Test All Visualization Modes"""
        logger.info("🧪 Testing All Visualization Modes")

        try:
            if not GUI_AVAILABLE:
                logger.info("⚠️  GUI not available, skipping mode tests")
                return True

            # Test all mode enums
            modes = [
                VisualizationMode.TIME_DOMAIN_WATERFALL,
                VisualizationMode.FREQUENCY_DOMAIN_SINGLE,
                VisualizationMode.FREQUENCY_DOMAIN_WATERFALL,
                VisualizationMode.DUAL_MODE
            ]

            for mode in modes:
                # Create configuration for each mode
                config = VisualizationConfig(mode=mode)
                assert config.mode == mode
                logger.info(f"  ✓ Mode {mode.value} validated")

            logger.info("✅ All Visualization Modes - PASSED")
            return True

        except Exception as e:
            logger.error(f"❌ Visualization Modes - FAILED: {e}")
            return False

    def test_constitutional_compliance(self):
        """Test Constitutional Compliance Requirements"""
        logger.info("🧪 Testing Constitutional Compliance")

        try:
            # Test 60fps requirement
            config = VisualizationConfig(target_fps=60)
            assert config.target_fps == 60

            # Test ≥10fps refresh rate
            config = VisualizationConfig(refresh_rate=10)
            assert config.refresh_rate == 10

            # Test ±2.5m spatial accuracy
            config = VisualizationConfig(spatial_accuracy=2.5)
            assert config.spatial_accuracy == 2.5

            # Test <100ms latency
            config = VisualizationConfig(max_latency_ms=100)
            assert config.max_latency_ms == 100.0

            # Validate all requirements
            compliance = config.validate_constitutional_compliance()
            assert all(compliance.values()), f"Compliance failed: {compliance}"

            logger.info("✅ Constitutional Compliance - PASSED")
            return True

        except Exception as e:
            logger.error(f"❌ Constitutional Compliance - FAILED: {e}")
            return False

    def test_data_processing_pipeline(self):
        """Test End-to-End Data Processing Pipeline"""
        logger.info("🧪 Testing End-to-End Data Pipeline")

        try:
            # Create synthetic time-domain data (FIFO2)
            time_samples = 100
            spatial_points = 1000
            fifo2_data = np.random.rand(time_samples, spatial_points)

            # Add synthetic signals
            t = np.linspace(0, 10, time_samples)
            x = np.linspace(0, 50000, spatial_points)

            for i in range(time_samples):
                # Add traveling wave
                wave = np.sin(2 * np.pi * (x / 10000 - t[i] / 2))
                event = np.exp(-((x - 25000) / 2000) ** 2) * np.sin(2 * np.pi * t[i])
                fifo2_data[i] += wave + event

            # Test spatial mapping
            spatial_info = self.spatial_mapper.get_position_info(25000.0)
            assert spatial_info["valid"] == True

            # Test FFT processing
            fft_config = FFTConfig()
            processor = FFTProcessor(fft_config)

            # Process multiple spatial locations
            for spatial_idx in [0, 250, 500, 750, 999]:
                time_signal = fifo2_data[:, spatial_idx]
                fft_result = processor.process_signal(time_signal)
                assert len(fft_result["frequencies"]) > 0

            logger.info("✅ End-to-End Data Pipeline - PASSED")
            return True

        except Exception as e:
            logger.error(f"❌ End-to-End Data Pipeline - FAILED: {e}")
            return False

    def run_all_tests(self):
        """Run all tests and return results"""
        logger.info("🚀 Starting Comprehensive Visualization Test Suite")
        logger.info("=" * 60)

        tests = [
            ("T052: Visualization Framework", self.test_visualization_framework),
            ("T053: OpenGL Renderer", self.test_opengl_renderer),
            ("T062-T066: FFT Processor", self.test_fft_processor),
            ("T058/T085: Spatial Mapping", self.test_spatial_mapping),
            ("All Visualization Modes", self.test_visualization_modes),
            ("Constitutional Compliance", self.test_constitutional_compliance),
            ("End-to-End Pipeline", self.test_data_processing_pipeline),
        ]

        passed = 0
        total = len(tests)

        for test_name, test_func in tests:
            logger.info(f"\n📋 Running: {test_name}")
            if test_func():
                passed += 1
                self.test_results.append(f"✅ {test_name} - PASSED")
            else:
                self.test_results.append(f"❌ {test_name} - FAILED")

        # Summary
        logger.info("\n" + "=" * 60)
        logger.info("📊 TEST SUMMARY")
        logger.info(f"Passed: {passed}/{total}")
        logger.info(f"Success Rate: {(passed/total)*100:.1f}%")

        for result in self.test_results:
            logger.info(result)

        if passed == total:
            logger.info("\n🎉 ALL TESTS PASSED! Visualization system is ready.")
        else:
            logger.info(f"\n⚠️  {total-passed} tests failed. Review implementation.")

        return passed == total


class InteractiveVisualizationTest(QMainWindow):
    """Interactive test for GUI-based visualization"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DAS Visualization System - Interactive Test")
        self.setGeometry(100, 100, 1400, 900)

        # Create central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)

        # Create visualization panel
        self.viz_panel = VisualizationPanel()
        layout.addWidget(self.viz_panel)

        # Create test controls
        controls_widget = QWidget()
        controls_layout = QHBoxLayout(controls_widget)

        self.test_fifo2_btn = QPushButton("Test FIFO2 Data")
        self.test_fifo3_btn = QPushButton("Test FIFO3 Data")
        self.test_dual_btn = QPushButton("Test Dual Mode")
        self.performance_btn = QPushButton("Show Performance")

        controls_layout.addWidget(self.test_fifo2_btn)
        controls_layout.addWidget(self.test_fifo3_btn)
        controls_layout.addWidget(self.test_dual_btn)
        controls_layout.addWidget(self.performance_btn)

        layout.addWidget(controls_widget)

        # Connect signals
        self.test_fifo2_btn.clicked.connect(self.test_fifo2_data)
        self.test_fifo3_btn.clicked.connect(self.test_fifo3_data)
        self.test_dual_btn.clicked.connect(self.test_dual_mode)
        self.performance_btn.clicked.connect(self.show_performance)

        # Setup data generation timer
        self.data_timer = QTimer()
        self.data_timer.timeout.connect(self.generate_test_data)
        self.data_timer.start(100)  # Update every 100ms

        self.update_counter = 0

    def generate_test_data(self):
        """Generate test data for visualization"""
        try:
            self.update_counter += 1

            if self.update_counter % 3 == 0:
                # Generate FIFO2 data
                self.viz_panel.update_data(self.generate_fifo2_data(), "FIFO2")

            elif self.update_counter % 3 == 1:
                # Generate FIFO3 data
                self.viz_panel.update_data(self.generate_fifo3_data(), "FIFO3")

            # Performance metrics are updated automatically

        except Exception as e:
            logger.error(f"Data generation error: {e}")

    def generate_fifo2_data(self):
        """Generate synthetic FIFO2 time-domain data"""
        # Create 100 time samples, 1000 spatial points
        data = np.random.rand(100, 1000)

        # Add realistic DAS signal patterns
        t = np.linspace(0, 10, 100)
        x = np.linspace(0, 50000, 1000)

        for i in range(100):
            # Background vibration
            data[i] += 0.1 * np.sin(2 * np.pi * x / 5000 + t[i])

            # Traveling event
            event_pos = 25000 + 5000 * np.sin(2 * np.pi * t[i] / 10)
            event_width = 1000
            event_mask = np.exp(-((x - event_pos) / event_width) ** 2)
            data[i] += 0.5 * event_mask * np.cos(2 * np.pi * t[i] * 2)

        return data

    def generate_fifo3_data(self):
        """Generate synthetic FIFO3 frequency-domain data"""
        # Create 50 frequency bins, 1000 spatial points
        data = np.random.rand(50, 1000)

        x = np.linspace(0, 50000, 1000)
        frequencies = np.linspace(10, 1000, 50)

        for i, freq in enumerate(frequencies):
            # Location-dependent frequency content
            location_dependent = np.exp(-((x - freq * 50) / 5000) ** 2)
            data[i] = location_dependent * (1 + 0.5 * np.sin(2 * np.pi * freq / 100))

        # Add peak at 25km, 250Hz
        peak_freq_idx = int((250 - 10) / (1000 - 10) * 50)
        peak_mask = np.exp(-((x - 25000) / 1000) ** 2)
        data[peak_freq_idx] += 2.0 * peak_mask

        return data

    def test_fifo2_data(self):
        """Test FIFO2 visualization"""
        data = self.generate_fifo2_data()
        self.viz_panel.update_data(data, "FIFO2")
        self.viz_panel.config.mode = VisualizationMode.TIME_DOMAIN_WATERFALL
        logger.info("Testing FIFO2 time-domain waterfall visualization")

    def test_fifo3_data(self):
        """Test FIFO3 visualization"""
        data = self.generate_fifo3_data()
        self.viz_panel.update_data(data, "FIFO3")
        self.viz_panel.config.mode = VisualizationMode.FREQUENCY_DOMAIN_WATERFALL
        logger.info("Testing FIFO3 frequency waterfall visualization")

    def test_dual_mode(self):
        """Test dual-mode visualization"""
        self.viz_panel.enable_dual_mode(True)
        logger.info("Testing dual-mode visualization")

    def show_performance(self):
        """Display performance metrics"""
        metrics = self.viz_panel.get_configuration().validate_constitutional_compliance()
        perf_metrics = self.viz_panel.performance_monitor.get_average_fps()

        logger.info("Performance Metrics:")
        logger.info(f"  - Average FPS: {perf_metrics:.1f}")
        logger.info(f"  - Constitutional Compliance: {metrics}")

        # Update status
        if perf_metrics >= 60:
            logger.info("✅ 60fps target achieved")
        else:
            logger.warning(f"⚠️ 60fps target not achieved (current: {perf_metrics:.1f})")


def main():
    """Main test function"""
    print("🎯 DAS Real-time Visualization System - Comprehensive Test Suite")
    print("Testing User Story 3 Implementation (T052-T094)")
    print("=" * 80)

    # Run unit tests
    test_suite = VisualizationTestSuite()
    success = test_suite.run_all_tests()

    if GUI_AVAILABLE:
        # Run interactive GUI test
        print("\n" + "=" * 80)
        print("🖥️  Starting Interactive GUI Test...")
        print("Close the window to exit.")

        app = QApplication(sys.argv)
        window = InteractiveVisualizationTest()
        window.show()

        app.exec()

    return 0 if success else 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
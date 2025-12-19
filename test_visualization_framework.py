#!/usr/bin/env python3
"""
Test script for T052 Visualization Panel Framework
Demonstrates the visualization framework with simulated data
"""

import sys
import numpy as np
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from PySide6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget
from PySide6.QtCore import QTimer
import pyqtgraph as pg

from das_ui.ui.visualizations import (
    VisualizationPanel, VisualizationMode, RenderingBackend, VisualizationConfig
)

def create_simulated_fifo2_data():
    """Create simulated FIFO2 time-domain waterfall data"""
    # Simulate 100 time samples, 10000 spatial points (0-50km fiber)
    time_samples = 100
    spatial_points = 10000

    data = np.zeros((time_samples, spatial_points))

    # Add some synthetic signal patterns
    t = np.linspace(0, 10, time_samples)
    x = np.linspace(0, 50000, spatial_points)

    for i in range(time_samples):
        # Create traveling wave pattern
        wave = np.sin(2 * np.pi * (x / 1000 - t[i] / 2))
        # Add some noise
        noise = np.random.normal(0, 0.1, spatial_points)
        # Add localized event at specific location
        event_location = 25000  # 25km
        event_width = 500
        event_mask = np.exp(-((x - event_location) / event_width) ** 2)
        event_signal = 2.0 * event_mask * np.sin(2 * np.pi * t[i])

        data[i] = wave + noise + event_signal

    # Normalize to 0-1 range
    data = (data - data.min()) / (data.max() - data.min())

    return data

def create_simulated_fifo3_data():
    """Create simulated FIFO3 frequency-domain data"""
    # Simulate frequency analysis: 50 frequency bins, 10000 spatial points
    freq_bins = 50
    spatial_points = 10000

    data = np.zeros((freq_bins, spatial_points))

    # Create frequency axis (10-1000Hz)
    frequencies = np.linspace(10, 1000, freq_bins)
    x = np.linspace(0, 50000, spatial_points)

    for i, freq in enumerate(frequencies):
        # Create frequency-dependent amplitude pattern
        # Higher frequencies dominate at certain locations
        location_dependent = np.exp(-((x - freq * 50) / 5000) ** 2)

        # Add frequency content with harmonics
        fundamental = np.sin(2 * np.pi * freq / 100) * location_dependent
        harmonic = 0.5 * np.sin(4 * np.pi * freq / 100) * location_dependent

        # Add some broadband noise
        noise = np.random.exponential(0.1, spatial_points)

        data[i] = np.abs(fundamental + harmonic + noise)

    # Add some localized frequency events
    event_location = 15000  # 15km
    event_freq_range = slice(10, 20)  # 200-400Hz range
    event_mask = np.exp(-((x - event_location) / 1000) ** 2)
    data[event_freq_range] += event_mask * np.random.rand(10, 1) * 2

    return data

class TestMainWindow(QMainWindow):
    """Test main window for visualization framework"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DAS Visualization Framework Test - T052")
        self.setGeometry(100, 100, 1400, 900)

        # Create central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Create layout
        layout = QVBoxLayout(central_widget)

        # Create visualization panel
        self.viz_panel = VisualizationPanel()
        layout.addWidget(self.viz_panel)

        # Setup data simulation timer
        self.data_timer = QTimer()
        self.data_timer.timeout.connect(self.simulate_data_update)
        self.data_timer.start(100)  # Update every 100ms (10Hz)

        # Generate initial data
        print("Generating simulated FIFO2 data...")
        self.fifo2_data = create_simulated_fifo2_data()

        print("Generating simulated FIFO3 data...")
        self.fifo3_data = create_simulated_fifo3_data()

        # Start with FIFO2 data
        self.update_counter = 0
        print("Starting visualization test...")
        print("Constitutional compliance targets:")
        print("- 60fps rendering")
        print("- ≥10fps refresh rate")
        print("- ±2.5m spatial accuracy")
        print("- <100ms latency")

    def simulate_data_update(self):
        """Simulate real-time data updates"""
        try:
            self.update_counter += 1

            # Alternate between FIFO2 and FIFO3 data updates
            if self.update_counter % 2 == 0:
                # Simulate new time slice for FIFO2
                new_slice = np.random.rand(1, self.fifo2_data.shape[1]) * 0.5 + 0.25
                self.fifo2_data = np.roll(self.fifo2_data, -1, axis=0)
                self.fifo2_data[-1] = new_slice

                # Update visualization
                self.viz_panel.update_data(self.fifo2_data, "FIFO2")

                if self.update_counter % 20 == 0:
                    print(f"FIFO2 update #{self.update_counter // 2}")

            else:
                # Simulate new frequency data for FIFO3
                freq_noise = np.random.exponential(0.05, self.fifo3_data.shape)
                self.fifo3_data = np.clip(self.fifo3_data + freq_noise, 0, None)

                # Update visualization
                self.viz_panel.update_data(self.fifo3_data, "FIFO3")

                if self.update_counter % 20 == 0:
                    print(f"FIFO3 update #{self.update_counter // 2}")

            # Log performance every 5 seconds
            if self.update_counter % 50 == 0:
                avg_fps = self.viz_panel.performance_monitor.get_average_fps()
                avg_refresh = self.viz_panel.performance_monitor.get_average_refresh_rate()
                avg_latency = self.viz_panel.performance_monitor.last_frame_time

                print(f"Performance: FPS={avg_fps:.1f}, Refresh={avg_refresh:.1f}Hz, Latency={avg_latency:.1f}ms")

        except Exception as e:
            print(f"Data update error: {e}")

def main():
    """Main test function"""
    print("=" * 60)
    print("DAS Visualization Framework Test")
    print("Task T052: Create visualization panel framework")
    print("=" * 60)

    # Create Qt application
    app = QApplication(sys.argv)

    # Configure PyQtGraph for better performance
    pg.setConfigOptions(antialias=False, enableExperimental=False)

    # Create main window
    window = TestMainWindow()
    window.show()

    print("\nVisualization panel test started!")
    print("Features demonstrated:")
    print("- FIFO2 time-domain waterfall visualization")
    print("- FIFO3 frequency-domain visualization")
    print("- Real-time performance monitoring")
    print("- Constitutional compliance tracking")
    print("- Interactive controls and configuration")
    print("\nClose the window to exit the test.")

    # Run application
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
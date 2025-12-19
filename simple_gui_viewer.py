#!/usr/bin/env python3
"""
Simple DAS Waterfall Viewer - Minimal GUI
Real-time waterfall visualization with simulated DAS data
"""

import sys
import numpy as np
import time
from pathlib import Path
from PySide6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout,
                             QWidget, QPushButton, QHBoxLayout, QLabel)
from PySide6.QtCore import QTimer, Qt
import pyqtgraph as pg

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

class SimpleDASViewer(QMainWindow):
    """Simple DAS visualization GUI"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DAS Real-time Waterfall Viewer")
        self.setGeometry(200, 200, 1200, 800)

        # Data parameters
        self.spatial_points = 1000
        self.time_window = 400
        self.time_counter = 0

        # Initialize data buffer
        self.data_buffer = np.random.rand(self.time_window, self.spatial_points) * 0.1

        self.setup_ui()
        self.setup_timer()

        print("DAS Viewer initialized successfully!")

    def setup_ui(self):
        """Setup the user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout
        layout = QVBoxLayout(central_widget)

        # Control panel
        control_panel = QWidget()
        control_layout = QHBoxLayout(control_panel)

        # Start/Stop button
        self.start_btn = QPushButton("Start Simulation")
        self.start_btn.setCheckable(True)
        self.start_btn.clicked.connect(self.toggle_simulation)
        self.start_btn.setStyleSheet("QPushButton { font-size: 14px; padding: 8px; }")
        control_layout.addWidget(self.start_btn)

        # Mode selector
        self.mode_label = QLabel("Mode: Realistic DAS Data")
        self.mode_label.setStyleSheet("QLabel { font-size: 12px; padding: 8px; }")
        control_layout.addWidget(self.mode_label)

        # Status label
        self.status_label = QLabel("Status: Ready")
        self.status_label.setStyleSheet("QLabel { font-size: 12px; color: green; }")
        control_layout.addWidget(self.status_label)

        layout.addWidget(control_panel)

        # Create plot widget
        self.plot_widget = pg.PlotWidget(title="Real-time DAS Waterfall")
        self.plot_widget.setLabel('left', 'Distance', units='m')
        self.plot_widget.setLabel('bottom', 'Time', units='samples')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)

        # Create image item for waterfall
        self.image_item = pg.ImageItem()
        self.plot_widget.addItem(self.image_item)

        # Set colormap
        colormap = pg.colormap.get('viridis')
        self.image_item.setLookupTable(colormap.getLookupTable())

        layout.addWidget(self.plot_widget)

        # Add info label
        info_label = QLabel("Click 'Start Simulation' to see real-time DAS waterfall visualization")
        info_label.setStyleSheet("QLabel { font-size: 11px; color: gray; }")
        layout.addWidget(info_label)

    def setup_timer(self):
        """Setup the update timer"""
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_data)
        self.timer.setInterval(50)  # 50ms = 20 FPS

    def toggle_simulation(self):
        """Start or stop the simulation"""
        if self.start_btn.isChecked():
            self.timer.start()
            self.start_btn.setText("Stop Simulation")
            self.status_label.setText("Status: Running")
            self.status_label.setStyleSheet("QLabel { font-size: 12px; color: red; }")
            print("Simulation started - Generating real-time DAS data...")
        else:
            self.timer.stop()
            self.start_btn.setText("Start Simulation")
            self.status_label.setText("Status: Stopped")
            self.status_label.setStyleSheet("QLabel { font-size: 12px; color: green; }")
            print("Simulation stopped")

    def generate_realistic_data(self):
        """Generate realistic DAS simulation data"""
        t = self.time_counter / 50.0  # Time in seconds (50ms updates)
        spatial_coords = np.linspace(0, 50000, self.spatial_points)  # 0-50km fiber

        # Initialize new data row
        new_data = np.zeros(self.spatial_points)

        # 1. Background noise
        new_data += np.random.normal(0, 0.05, self.spatial_points)

        # 2. Ground roll (low frequency)
        new_data += 0.03 * np.sin(2 * np.pi * 1 * t + spatial_coords / 15000)

        # 3. Moving vehicle event (appears periodically)
        cycle_time = t % 40  # 40-second cycle
        if 5 <= cycle_time <= 25:  # Vehicle present for 20 seconds
            vehicle_pos = 15000 + 800 * (cycle_time - 5)  # Moving vehicle
            vehicle_width = 400
            vehicle_signal = 0.6 * np.exp(-((spatial_coords - vehicle_pos) / vehicle_width) ** 2)
            vehicle_signal *= np.sin(2 * np.pi * 30 * t)  # 30Hz vibration
            new_data += vehicle_signal

        # 4. Pipeline leak at 35km (continuous)
        leak_signal = 0.2 * np.exp(-((spatial_coords - 35000) / 600) ** 2)
        leak_signal *= (1 + 0.3 * np.sin(2 * np.pi * 0.8 * t))
        new_data += leak_signal

        # 5. Seismic event at 25km (periodic)
        if 10 <= cycle_time <= 20:  # Seismic event for 10 seconds
            seismic_amplitude = 0.8 * np.exp(-((cycle_time - 15) ** 2 / 8))
            seismic_signal = seismic_amplitude * np.exp(-((spatial_coords - 25000) / 1500) ** 2)
            seismic_signal *= np.sin(2 * np.pi * 15 * t)  # 15Hz dominant
            new_data += seismic_signal

        # 6. Temperature drift (very slow)
        new_data += 0.01 * np.sin(2 * np.pi * 0.1 * t)

        return new_data

    def update_data(self):
        """Update the visualization with new data"""
        try:
            # Generate new data row
            new_data = self.generate_realistic_data()

            # Update buffer (shift up and add new data at bottom)
            self.data_buffer[:-1, :] = self.data_buffer[1:, :]
            self.data_buffer[-1, :] = new_data

            # Normalize data for display
            vmin, vmax = np.percentile(self.data_buffer, [5, 95])
            if vmax > vmin:
                normalized_data = (self.data_buffer - vmin) / (vmax - vmin)
            else:
                normalized_data = np.clip(self.data_buffer, -1, 1)
                normalized_data = (normalized_data + 1) / 2

            # Update image
            self.image_item.setImage(normalized_data.T, levels=(0, 1), autoLevels=False)

            # Increment time counter
            self.time_counter += 1

            # Update status with frame count
            self.status_label.setText(f"Status: Running (Frame: {self.time_counter})")

        except Exception as e:
            print(f"Error updating data: {e}")
            self.status_label.setText(f"Status: Error - {str(e)[:20]}...")

def main():
    """Main application entry point"""
    print("Starting DAS Real-time Waterfall Viewer...")
    print("This will display simulated DAS fiber optic sensing data")
    print("Events to watch for:")
    print("  - Moving vehicle at 15km (appears every 40 seconds)")
    print("  - Pipeline leak at 35km (continuous)")
    print("  - Seismic events at 25km (periodic)")
    print()

    app = QApplication(sys.argv)

    # Create and show main window
    window = SimpleDASViewer()
    window.show()

    print("GUI window opened. Click 'Start Simulation' to begin!")

    try:
        sys.exit(app.exec())
    except KeyboardInterrupt:
        print("\nApplication closed by user")

if __name__ == "__main__":
    main()
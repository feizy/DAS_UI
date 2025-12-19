#!/usr/bin/env python3
"""
DAS Waterfall Viewer - GUI Application
Real-time waterfall visualization with simulated DAS data
"""

import sys
import numpy as np
import time
from pathlib import Path
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QVBoxLayout, QHBoxLayout,
    QWidget, QPushButton, QSlider, QLabel, QComboBox,
    QSpinBox, QDoubleSpinBox, QGroupBox, QCheckBox,
    QGridLayout, QTabWidget
)
from PySide6.QtCore import QTimer, Qt, QThread, Signal
from PySide6.QtGui import QFont
import pyqtgraph as pg

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

class DataSimulator(QThread):
    """Thread for generating simulated DAS data"""
    data_ready = Signal(np.ndarray, str)  # signal: data, data_type

    def __init__(self):
        super().__init__()
        self.running = False
        self.spatial_points = 1000
        self.time_window = 500  # Number of time points to display
        self.sample_rate = 2000  # Hz
        self.simulation_mode = "realistic"
        self.update_rate = 50  # ms between updates

        # Data buffer
        self.data_buffer = np.zeros((self.time_window, self.spatial_points))
        self.time_counter = 0

    def set_parameters(self, spatial_points, time_window, sample_rate):
        """Update simulation parameters"""
        self.spatial_points = spatial_points
        self.time_window = time_window
        self.sample_rate = sample_rate
        self.data_buffer = np.zeros((self.time_window, self.spatial_points))

    def set_simulation_mode(self, mode):
        """Set simulation mode"""
        self.simulation_mode = mode

    def generate_realistic_data(self):
        """Generate realistic DAS simulation data"""
        t = self.time_counter / self.sample_rate  # Current time in seconds
        spatial_coords = np.linspace(0, 50000, self.spatial_points)  # 0-50km

        # Initialize new data row
        new_data = np.zeros(self.spatial_points)

        if self.simulation_mode == "realistic":
            # 1. Background noise
            new_data += np.random.normal(0, 0.1, self.spatial_points)

            # 2. Ground roll (low frequency surface waves)
            new_data += 0.05 * np.sin(2 * np.pi * 2 * t + spatial_coords / 10000)

            # 3. Moving vehicle
            if t % 30 < 20:  # Vehicle appears for 20 seconds every 30 seconds
                vehicle_pos = 15000 + 1000 * ((t % 30) - 10)  # Moving vehicle
                vehicle_width = 300
                new_data += 0.8 * np.exp(-((spatial_coords - vehicle_pos) / vehicle_width) ** 2)
                new_data *= np.sin(2 * np.pi * 50 * t)  # 50Hz vibration

            # 4. Pipeline leak at 35km
            leak_signal = 0.3 * np.exp(-((spatial_coords - 35000) / 500) ** 2)
            leak_signal *= (1 + 0.5 * np.sin(2 * np.pi * 0.5 * t))
            new_data += leak_signal

            # 5. Seismic event at 25km
            if 25 <= (t % 60) <= 35:
                seismic_amplitude = 1.2 * np.exp(-((t % 60) - 30) ** 2 / 4)
                seismic_signal = seismic_amplitude * np.exp(-((spatial_coords - 25000) / 2000) ** 2)
                seismic_signal *= np.sin(2 * np.pi * 20 * t)
                new_data += seismic_signal

        elif self.simulation_mode == "traveling_wave":
            # Simple traveling wave
            wave_speed = 5000  # m/s
            wavelength = 2000  # m
            new_data = np.sin(2 * np.pi * (spatial_coords / wavelength - wave_speed * t / wavelength))

        elif self.simulation_mode == "random_events":
            # Random events at different locations
            if np.random.random() < 0.1:  # 10% chance of event
                event_pos = np.random.uniform(5000, 45000)
                event_width = np.random.uniform(500, 2000)
                event_amplitude = np.random.uniform(0.5, 1.5)
                new_data += event_amplitude * np.exp(-((spatial_coords - event_pos) / event_width) ** 2)

        return new_data

    def run(self):
        """Main simulation loop"""
        self.running = True

        while self.running:
            # Generate new data
            new_data = self.generate_realistic_data()

            # Update buffer (shift and add new data)
            self.data_buffer[:-1, :] = self.data_buffer[1:, :]
            self.data_buffer[-1, :] = new_data

            # Emit data signal
            self.data_ready.emit(self.data_buffer.copy(), "fifo2")

            # Increment time counter
            self.time_counter += 1

            # Sleep for update rate
            self.msleep(self.update_rate)

    def stop(self):
        """Stop the simulation"""
        self.running = False
        self.wait()

class WaterfallViewer(QMainWindow):
    """Main GUI application for DAS waterfall visualization"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DAS Waterfall Viewer - Real-time Simulation")
        self.setGeometry(100, 100, 1400, 900)

        # Initialize data simulator
        self.simulator = DataSimulator()
        self.simulator.data_ready.connect(self.update_visualization)

        # Initialize visualization components
        self.setup_ui()
        self.setup_plots()

        # Performance tracking
        self.frame_count = 0
        self.start_time = time.time()

    def setup_ui(self):
        """Setup the user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout
        main_layout = QVBoxLayout(central_widget)

        # Control panel
        control_panel = self.create_control_panel()
        main_layout.addWidget(control_panel)

        # Plot area
        self.plot_widget = QTabWidget()
        main_layout.addWidget(self.plot_widget)

        # Status bar
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("Ready")

    def create_control_panel(self):
        """Create the control panel"""
        control_panel = QGroupBox("Simulation Controls")
        control_layout = QHBoxLayout(control_panel)

        # Start/Stop button
        self.start_btn = QPushButton("Start Simulation")
        self.start_btn.clicked.connect(self.toggle_simulation)
        control_layout.addWidget(self.start_btn)

        # Simulation mode
        control_layout.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["realistic", "traveling_wave", "random_events"])
        self.mode_combo.currentTextChanged.connect(self.simulator.set_simulation_mode)
        control_layout.addWidget(self.mode_combo)

        # Spatial points
        control_layout.addWidget(QLabel("Points:"))
        self.spatial_spin = QSpinBox()
        self.spatial_spin.setRange(100, 2000)
        self.spatial_spin.setValue(1000)
        self.spatial_spin.valueChanged.connect(self.update_parameters)
        control_layout.addWidget(self.spatial_spin)

        # Time window
        control_layout.addWidget(QLabel("Time Window:"))
        self.time_spin = QSpinBox()
        self.time_spin.setRange(100, 1000)
        self.time_spin.setValue(500)
        self.time_spin.valueChanged.connect(self.update_parameters)
        control_layout.addWidget(self.time_spin)

        # Update rate
        control_layout.addWidget(QLabel("Update Rate (ms):"))
        self.rate_spin = QSpinBox()
        self.rate_spin.setRange(10, 500)
        self.rate_spin.setValue(50)
        self.rate_spin.valueChanged.connect(self.update_parameters)
        control_layout.addWidget(self.rate_spin)

        # Auto scale checkbox
        self.autoscale_check = QCheckBox("Auto Scale")
        self.autoscale_check.setChecked(True)
        control_layout.addWidget(self.autoscale_check)

        # Reset button
        reset_btn = QPushButton("Reset")
        reset_btn.clicked.connect(self.reset_display)
        control_layout.addWidget(reset_btn)

        return control_panel

    def setup_plots(self):
        """Setup the visualization plots"""
        # Time domain waterfall plot
        self.time_plot = pg.PlotWidget(title="Time Domain Waterfall (FIFO2)")
        self.time_plot.setLabel('left', 'Time', units='samples')
        self.time_plot.setLabel('bottom', 'Distance', units='m')
        self.time_plot.showGrid(x=True, y=True)

        # Create ImageItem for waterfall
        self.time_image = pg.ImageItem()
        self.time_plot.addItem(self.time_image)

        # Add color bar
        self.time_color_bar = pg.ColorBarItem(values=(0, 1), colorMap='viridis')
        self.time_color_bar.setImageItem(self.time_image)

        self.plot_widget.addTab(self.time_plot, "Time Domain")

        # Frequency domain plot (if available)
        from das_ui.processing.fft_processor import FFTProcessor, FFTConfig
        try:
            self.fft_processor = FFTProcessor(FFTConfig())

            # Frequency spectrum plot
            self.freq_plot = pg.PlotWidget(title="Frequency Spectrum")
            self.freq_plot.setLabel('left', 'Frequency', units='Hz')
            self.freq_plot.setLabel('bottom', 'Distance', units='m')
            self.freq_plot.showGrid(x=True, y=True)

            self.freq_image = pg.ImageItem()
            self.freq_plot.addItem(self.freq_image)

            self.freq_color_bar = pg.ColorBarItem(values=(0, 1), colorMap='plasma')
            self.freq_color_bar.setImageItem(self.freq_image)

            self.plot_widget.addTab(self.freq_plot, "Frequency Domain")
        except Exception as e:
            print(f"Warning: Could not setup frequency plot: {e}")

        # Single location spectrum plot
        self.spectrum_plot = pg.PlotWidget(title="Single Location Spectrum")
        self.spectrum_plot.setLabel('left', 'Magnitude', units='')
        self.spectrum_plot.setLabel('bottom', 'Frequency', units='Hz')
        self.spectrum_plot.showGrid(x=True, y=True)
        self.spectrum_curve = self.spectrum_plot.plot(pen='y')

        self.plot_widget.addTab(self.spectrum_plot, "Spectrum")

    def toggle_simulation(self):
        """Start or stop the simulation"""
        if self.simulator.running:
            self.simulator.stop()
            self.start_btn.setText("Start Simulation")
            self.status_bar.showMessage("Simulation stopped")
        else:
            self.update_parameters()
            self.simulator.start()
            self.start_btn.setText("Stop Simulation")
            self.status_bar.showMessage("Simulation running")

    def update_parameters(self):
        """Update simulation parameters"""
        self.simulator.set_parameters(
            self.spatial_spin.value(),
            self.time_spin.value(),
            2000  # Sample rate
        )
        self.simulator.update_rate = self.rate_spin.value()

    def update_visualization(self, data, data_type):
        """Update the visualization with new data"""
        try:
            if data_type == "fifo2":
                # Update time domain waterfall
                self.update_time_waterfall(data)

                # Update single location spectrum
                self.update_single_spectrum(data)

            # Update performance metrics
            self.update_performance_metrics()

        except Exception as e:
            print(f"Error updating visualization: {e}")

    def update_time_waterfall(self, data):
        """Update time domain waterfall plot"""
        # Apply auto-scaling if enabled
        if self.autoscale_check.isChecked():
            vmin, vmax = np.percentile(data, [1, 99])
            if vmax > vmin:
                normalized_data = (data - vmin) / (vmax - vmin)
            else:
                normalized_data = data
        else:
            normalized_data = np.clip(data, -1, 1)
            normalized_data = (normalized_data + 1) / 2

        # Update image
        self.time_image.setImage(normalized_data.T, autoLevels=False)

        # Set appropriate scale
        self.time_image.resetTransform()  # Reset any previous transforms

    def update_single_spectrum(self, data):
        """Update single location spectrum"""
        try:
            # Get spectrum for center spatial location
            center_idx = data.shape[1] // 2
            time_signal = data[:, center_idx]

            # Process with FFT
            fft_result = self.fft_processor.process_signal(time_signal)

            # Update spectrum plot
            self.spectrum_curve.setData(fft_result['frequencies'], fft_result['magnitude'])

        except Exception as e:
            print(f"Error updating spectrum: {e}")

    def update_performance_metrics(self):
        """Update performance metrics"""
        self.frame_count += 1
        elapsed_time = time.time() - self.start_time

        if elapsed_time > 0:
            fps = self.frame_count / elapsed_time
            self.status_bar.showMessage(f"FPS: {fps:.1f} | Frames: {self.frame_count}")

    def reset_display(self):
        """Reset the display"""
        self.frame_count = 0
        self.start_time = time.time()
        self.simulator.data_buffer.fill(0)

    def closeEvent(self, event):
        """Handle window close event"""
        if self.simulator.running:
            self.simulator.stop()
        event.accept()

def main():
    """Main application entry point"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # Modern look

    # Set application font
    font = QFont("Arial", 10)
    app.setFont(font)

    # Create and show main window
    window = WaterfallViewer()
    window.show()

    print("DAS Waterfall Viewer Started")
    print("Click 'Start Simulation' to begin real-time visualization")

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
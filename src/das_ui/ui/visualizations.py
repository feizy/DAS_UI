"""
Real-time Data Visualization Framework for DAS UI System
Constitutional compliance: 60fps rendering, ≥10fps refresh rates, ±2.5m accuracy
Supports FIFO2 (time-domain waterfall) and FIFO3 (frequency-domain) visualizations
"""

import logging
import time
from typing import Dict, List, Optional, Tuple, Any, Callable
from enum import Enum
from dataclasses import dataclass
import numpy as np
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QSplitter, QFrame, QLabel, QPushButton,
    QSlider, QComboBox, QCheckBox, QSpinBox, QDoubleSpinBox,
    QGroupBox, QToolBar, QStatusBar
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QThread, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QFont
import pyqtgraph as pg

logger = logging.getLogger(__name__)


class VisualizationMode(Enum):
    """Visualization mode enumeration"""
    TIME_DOMAIN_WATERFALL = "fifo2_time_domain"
    FREQUENCY_DOMAIN_SINGLE = "fifo3_single_spectrum"
    FREQUENCY_DOMAIN_WATERFALL = "fifo3_frequency_waterfall"
    DUAL_MODE = "dual_mode"


class RenderingBackend(Enum):
    """Rendering backend options"""
    PYQTGRAPH = "pyqtgraph"
    OPENGL_ACCELERATED = "opengl"
    SOFTWARE_FALLBACK = "software"


@dataclass
class VisualizationConfig:
    """Configuration for visualization parameters"""
    mode: VisualizationMode = VisualizationMode.TIME_DOMAIN_WATERFALL
    rendering_backend: RenderingBackend = RenderingBackend.PYQTGRAPH
    target_fps: int = 60
    refresh_rate: int = 10  # Minimum fps for waterfall plots
    spatial_range: Tuple[float, float] = (0.0, 50000.0)  # 0-50km fiber
    frequency_range: Tuple[float, float] = (10.0, 1000.0)  # 10-1000Hz
    color_scale: str = "viridis"
    amplitude_range: Tuple[float, float] = (0.0, 1.0)
    auto_scale: bool = True

    # Constitutional compliance parameters
    spatial_accuracy: float = 2.5  # ±2.5m accuracy requirement
    max_latency_ms: float = 100.0  # <100ms latency requirement

    def validate_constitutional_compliance(self) -> Dict[str, bool]:
        """Validate constitutional requirements"""
        return {
            "fps_compliant": self.target_fps >= 60,
            "refresh_rate_compliant": self.refresh_rate >= 10,
            "spatial_accuracy_compliant": self.spatial_accuracy <= 2.5,
            "latency_compliant": self.max_latency_ms <= 100.0
        }


class PerformanceMonitor:
    """Real-time performance monitoring for constitutional compliance"""

    def __init__(self):
        self.frame_times: List[float] = []
        self.refresh_times: List[float] = []
        self.last_frame_time = 0.0
        self.last_refresh_time = 0.0
        self.max_samples = 100

    def record_frame_time(self, duration_ms: float):
        """Record frame rendering time"""
        self.last_frame_time = duration_ms
        self.frame_times.append(duration_ms)
        if len(self.frame_times) > self.max_samples:
            self.frame_times.pop(0)

    def record_refresh_time(self, duration_ms: float):
        """Record data refresh time"""
        self.last_refresh_time = duration_ms
        self.refresh_times.append(duration_ms)
        if len(self.refresh_times) > self.max_samples:
            self.refresh_times.pop(0)

    def get_average_fps(self) -> float:
        """Calculate current average FPS"""
        if not self.frame_times:
            return 0.0
        avg_frame_time = sum(self.frame_times) / len(self.frame_times)
        return 1000.0 / avg_frame_time if avg_frame_time > 0 else 0.0

    def get_average_refresh_rate(self) -> float:
        """Calculate current average refresh rate"""
        if not self.refresh_times:
            return 0.0
        avg_refresh_time = sum(self.refresh_times) / len(self.refresh_times)
        return 1000.0 / avg_refresh_time if avg_refresh_time > 0 else 0.0

    def is_compliant(self) -> Dict[str, Tuple[bool, float]]:
        """Check constitutional compliance"""
        avg_fps = self.get_average_fps()
        avg_refresh = self.get_average_refresh_rate()

        return {
            "60fps_rendering": (avg_fps >= 60.0, avg_fps),
            "10fps_refresh": (avg_refresh >= 10.0, avg_refresh),
            "latency": (self.last_frame_time <= 100.0, self.last_frame_time)
        }


class VisualizationPanel(QWidget):
    """Main visualization panel for DAS system"""

    # Signals for real-time data updates
    data_updated = Signal(np.ndarray, str)  # data, fifo_type
    performance_updated = Signal(dict)  # performance metrics

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = VisualizationConfig()
        self.performance_monitor = PerformanceMonitor()

        # Data storage
        self.fifo2_data = None  # Time-domain waterfall data
        self.fifo3_data = None  # Frequency-domain data
        self.spatial_mapping = None

        # UI components
        self.setup_ui()
        self.setup_timer()

        # Performance tracking
        self.frame_count = 0
        self.last_performance_update = time.time()

        logger.info("Visualization panel initialized with 60fps target")

    def setup_ui(self):
        """Setup the user interface"""
        main_layout = QVBoxLayout(self)

        # Create toolbar with controls
        toolbar = self._create_toolbar()
        main_layout.addWidget(toolbar)

        # Create central area with tabs
        central_widget = QTabWidget()

        # Time-domain waterfall tab (FIFO2)
        self.fifo2_widget = self._create_fifo2_widget()
        central_widget.addTab(self.fifo2_widget, "FIFO2 Time-Domain Waterfall")

        # Frequency-domain tabs (FIFO3)
        self.fifo3_single_widget = self._create_fifo3_single_widget()
        central_widget.addTab(self.fifo3_single_widget, "FIFO3 Single-Point Spectrum")

        self.fifo3_waterfall_widget = self._create_fifo3_waterfall_widget()
        central_widget.addTab(self.fifo3_waterfall_widget, "FIFO3 Frequency Waterfall")

        # Dual mode tab
        self.dual_mode_widget = self._create_dual_mode_widget()
        central_widget.addTab(self.dual_mode_widget, "Dual Mode")

        main_layout.addWidget(central_widget)

        # Create status bar with performance metrics
        self.status_bar = self._create_status_bar()
        main_layout.addWidget(self.status_bar)

    def setup_timer(self):
        """Setup real-time update timer"""
        # High-frequency timer for 60fps rendering
        self.render_timer = QTimer()
        self.render_timer.timeout.connect(self._update_visualization)
        self.render_timer.start(16)  # ~60fps (16ms intervals)

        # Lower frequency timer for performance monitoring
        self.performance_timer = QTimer()
        self.performance_timer.timeout.connect(self._update_performance_display)
        self.performance_timer.start(1000)  # Update every second

    def _create_toolbar(self) -> QToolBar:
        """Create toolbar with visualization controls"""
        toolbar = QToolBar("Visualization Controls")

        # Mode selection
        toolbar.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([mode.value for mode in VisualizationMode])
        self.mode_combo.currentTextChanged.connect(self._on_mode_changed)
        toolbar.addWidget(self.mode_combo)

        toolbar.addSeparator()

        # Rendering backend
        toolbar.addWidget(QLabel("Renderer:"))
        self.backend_combo = QComboBox()
        self.backend_combo.addItems([backend.value for backend in RenderingBackend])
        self.backend_combo.currentTextChanged.connect(self._on_backend_changed)
        toolbar.addWidget(self.backend_combo)

        toolbar.addSeparator()

        # Performance controls
        self.fps_spinbox = QSpinBox()
        self.fps_spinbox.setRange(1, 120)
        self.fps_spinbox.setValue(60)
        self.fps_spinbox.setSuffix(" fps")
        self.fps_spinbox.valueChanged.connect(self._on_fps_changed)
        toolbar.addWidget(self.fps_spinbox)

        # Auto-scale checkbox
        self.autoscale_checkbox = QCheckBox("Auto-scale")
        self.autoscale_checkbox.setChecked(True)
        self.autoscale_checkbox.toggled.connect(self._on_autoscale_toggled)
        toolbar.addWidget(self.autoscale_checkbox)

        toolbar.addSeparator()

        # Constitutional compliance indicator
        self.compliance_label = QLabel("✓ Compliant")
        self.compliance_label.setStyleSheet("color: green; font-weight: bold;")
        toolbar.addWidget(self.compliance_label)

        return toolbar

    def _create_fifo2_widget(self) -> QWidget:
        """Create FIFO2 time-domain waterfall visualization widget"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Spatial position controls
        spatial_controls = QGroupBox("Spatial Mapping (0-50000m)")
        spatial_layout = QHBoxLayout(spatial_controls)

        spatial_layout.addWidget(QLabel("Range:"))
        self.spatial_min_spinbox = QDoubleSpinBox()
        self.spatial_min_spinbox.setRange(0, 50000)
        self.spatial_min_spinbox.setValue(0)
        self.spatial_min_spinbox.setSuffix(" m")
        spatial_layout.addWidget(self.spatial_min_spinbox)

        spatial_layout.addWidget(QLabel("to"))
        self.spatial_max_spinbox = QDoubleSpinBox()
        self.spatial_max_spinbox.setRange(0, 50000)
        self.spatial_max_spinbox.setValue(50000)
        self.spatial_max_spinbox.setSuffix(" m")
        spatial_layout.addWidget(self.spatial_max_spinbox)

        spatial_layout.addStretch()
        layout.addWidget(spatial_controls)

        # Main waterfall plot
        self.fifo2_plot = pg.PlotWidget(title="FIFO2 Time-Domain Waterfall")
        self.fifo2_plot.setLabel('bottom', 'Spatial Position', units='m')
        self.fifo2_plot.setLabel('left', 'Time', units='s')
        self.fifo2_plot.showGrid(x=True, y=True)

        # Create ImageItem for waterfall display
        self.fifo2_image = pg.ImageItem()
        self.fifo2_plot.addItem(self.fifo2_image)

        # Add color bar
        self.fifo2_colorbar = pg.ColorBarItem(values=(0, 1), colorMap='viridis')
        self.fifo2_colorbar.setImageItem(self.fifo2_image)

        layout.addWidget(self.fifo2_plot)

        return widget

    def _create_fifo3_single_widget(self) -> QWidget:
        """Create FIFO3 single-point spectrum visualization widget"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Frequency range controls
        freq_controls = QGroupBox("Frequency Range (10-1000Hz)")
        freq_layout = QHBoxLayout(freq_controls)

        freq_layout.addWidget(QLabel("Range:"))
        self.freq_min_spinbox = QDoubleSpinBox()
        self.freq_min_spinbox.setRange(1, 1000)
        self.freq_min_spinbox.setValue(10)
        self.freq_min_spinbox.setSuffix(" Hz")
        freq_layout.addWidget(self.freq_min_spinbox)

        freq_layout.addWidget(QLabel("to"))
        self.freq_max_spinbox = QDoubleSpinBox()
        self.freq_max_spinbox.setRange(1, 1000)
        self.freq_max_spinbox.setValue(1000)
        self.freq_max_spinbox.setSuffix(" Hz")
        freq_layout.addWidget(self.freq_max_spinbox)

        freq_layout.addStretch()
        layout.addWidget(freq_controls)

        # Single-point spectrum plot
        self.spectrum_plot = pg.PlotWidget(title="Single-Point Frequency Spectrum")
        self.spectrum_plot.setLabel('bottom', 'Frequency', units='Hz')
        self.spectrum_plot.setLabel('left', 'Amplitude')
        self.spectrum_plot.showGrid(x=True, y=True)

        self.spectrum_curve = self.spectrum_plot.plot(pen='cyan', width=2)

        layout.addWidget(self.spectrum_plot)

        # Spatial location selector
        location_controls = QGroupBox("Spatial Location")
        location_layout = QHBoxLayout(location_controls)

        location_layout.addWidget(QLabel("Position:"))
        self.location_spinbox = QDoubleSpinBox()
        self.location_spinbox.setRange(0, 50000)
        self.location_spinbox.setValue(25000)
        self.location_spinbox.setSuffix(" m")
        self.location_spinbox.setSingleStep(100)
        location_layout.addWidget(self.location_spinbox)

        location_layout.addStretch()
        layout.addWidget(location_controls)

        return widget

    def _create_fifo3_waterfall_widget(self) -> QWidget:
        """Create FIFO3 frequency waterfall visualization widget"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Frequency waterfall plot
        self.freq_waterfall_plot = pg.PlotWidget(title="FIFO3 Frequency Waterfall")
        self.freq_waterfall_plot.setLabel('bottom', 'Spatial Position', units='m')
        self.freq_waterfall_plot.setLabel('left', 'Frequency', units='Hz')
        self.freq_waterfall_plot.showGrid(x=True, y=True)

        # Create ImageItem for frequency waterfall
        self.freq_waterfall_image = pg.ImageItem()
        self.freq_waterfall_plot.addItem(self.freq_waterfall_image)

        # Add frequency color bar
        self.freq_colorbar = pg.ColorBarItem(values=(0, 1), colorMap='plasma')
        self.freq_colorbar.setImageItem(self.freq_waterfall_image)

        layout.addWidget(self.freq_waterfall_plot)

        return widget

    def _create_dual_mode_widget(self) -> QWidget:
        """Create dual-mode visualization widget"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Create splitter for dual visualization
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Top: Time-domain waterfall
        self.dual_fifo2_plot = pg.PlotWidget(title="Time-Domain Waterfall")
        self.dual_fifo2_plot.setLabel('bottom', 'Spatial Position', units='m')
        self.dual_fifo2_image = pg.ImageItem()
        self.dual_fifo2_plot.addItem(self.dual_fifo2_image)

        # Bottom: Frequency spectrum
        self.dual_spectrum_plot = pg.PlotWidget(title="Frequency Spectrum")
        self.dual_spectrum_plot.setLabel('bottom', 'Frequency', units='Hz')
        self.dual_spectrum_curve = self.dual_spectrum_plot.plot(pen='yellow', width=2)

        splitter.addWidget(self.dual_fifo2_plot)
        splitter.addWidget(self.dual_spectrum_plot)

        layout.addWidget(splitter)

        return widget

    def _create_status_bar(self) -> QStatusBar:
        """Create status bar with performance metrics"""
        status_bar = QStatusBar()

        # Performance labels
        self.fps_label = QLabel("FPS: 0")
        status_bar.addWidget(self.fps_label)

        self.refresh_label = QLabel("Refresh: 0 Hz")
        status_bar.addWidget(self.refresh_label)

        self.latency_label = QLabel("Latency: 0 ms")
        status_bar.addWidget(self.latency_label)

        # Constitutional compliance status
        self.compliance_status = QLabel("Compliance: Checking...")
        status_bar.addWidget(self.compliance_status)

        return status_bar

    @Slot(np.ndarray, str)
    def update_data(self, data: np.ndarray, fifo_type: str):
        """Update visualization data"""
        start_time = time.time()

        if fifo_type == "FIFO2":
            self.fifo2_data = data
        elif fifo_type == "FIFO3":
            self.fifo3_data = data
        else:
            logger.warning(f"Unknown FIFO type: {fifo_type}")
            return

        # Emit signal for UI update
        self.data_updated.emit(data, fifo_type)

        # Record performance
        update_time = (time.time() - start_time) * 1000
        self.performance_monitor.record_refresh_time(update_time)

    def _update_visualization(self):
        """Update visualization at target frame rate"""
        start_time = time.time()

        try:
            current_mode = VisualizationMode(self.mode_combo.currentText())

            if current_mode == VisualizationMode.TIME_DOMAIN_WATERFALL and self.fifo2_data is not None:
                self._update_fifo2_display()
            elif current_mode == VisualizationMode.FREQUENCY_DOMAIN_SINGLE and self.fifo3_data is not None:
                self._update_fifo3_single_display()
            elif current_mode == VisualizationMode.FREQUENCY_DOMAIN_WATERFALL and self.fifo3_data is not None:
                self._update_fifo3_waterfall_display()
            elif current_mode == VisualizationMode.DUAL_MODE:
                if self.fifo2_data is not None:
                    self._update_fifo2_display(dual_mode=True)
                if self.fifo3_data is not None:
                    self._update_fifo3_single_display(dual_mode=True)

        except Exception as e:
            logger.error(f"Visualization update failed: {e}")

        # Record frame performance
        frame_time = (time.time() - start_time) * 1000
        self.performance_monitor.record_frame_time(frame_time)

        self.frame_count += 1

    def _update_fifo2_display(self, dual_mode: bool = False):
        """Update FIFO2 time-domain waterfall display"""
        if self.fifo2_data is None:
            return

        try:
            # Select appropriate plot
            if dual_mode:
                plot = self.dual_fifo2_plot
                image_item = self.dual_fifo2_image
            else:
                plot = self.fifo2_plot
                image_item = self.fifo2_image

            # Update spatial range
            spatial_min = self.spatial_min_spinbox.value()
            spatial_max = self.spatial_max_spinbox.value()

            # Process data for display
            display_data = self._process_fifo2_data(self.fifo2_data)

            # Update image
            image_item.setImage(display_data.T, autoLevels=self.autoscale_checkbox.isChecked())

            # Update axes
            image_item.setRect(QRectF(spatial_min, 0, spatial_max - spatial_min, display_data.shape[0]))

        except Exception as e:
            logger.error(f"FIFO2 display update failed: {e}")

    def _update_fifo3_single_display(self, dual_mode: bool = False):
        """Update FIFO3 single-point spectrum display"""
        if self.fifo3_data is None:
            return

        try:
            # Select appropriate plot
            if dual_mode:
                curve = self.dual_spectrum_curve
            else:
                curve = self.spectrum_curve

            # Get spatial location
            location = self.location_spinbox.value()

            # Extract spectrum at location
            spectrum_data = self._extract_spectrum_at_location(self.fifo3_data, location)

            # Create frequency axis
            freq_min = self.freq_min_spinbox.value()
            freq_max = self.freq_max_spinbox.value()
            frequencies = np.linspace(freq_min, freq_max, len(spectrum_data))

            # Update curve
            curve.setData(frequencies, spectrum_data)

        except Exception as e:
            logger.error(f"FIFO3 single spectrum update failed: {e}")

    def _update_fifo3_waterfall_display(self):
        """Update FIFO3 frequency waterfall display"""
        if self.fifo3_data is None:
            return

        try:
            # Process frequency domain data for waterfall display
            display_data = self._process_fifo3_waterfall_data(self.fifo3_data)

            # Update image
            self.freq_waterfall_image.setImage(display_data.T, autoLevels=self.autoscale_checkbox.isChecked())

            # Update axes
            spatial_min = self.spatial_min_spinbox.value()
            spatial_max = self.spatial_max_spinbox.value()
            freq_min = self.freq_min_spinbox.value()
            freq_max = self.freq_max_spinbox.value()

            self.freq_waterfall_image.setRect(QRectF(
                spatial_min, freq_min,
                spatial_max - spatial_min,
                freq_max - freq_min
            ))

        except Exception as e:
            logger.error(f"FIFO3 waterfall update failed: {e}")

    def _process_fifo2_data(self, data: np.ndarray) -> np.ndarray:
        """Process FIFO2 data for display"""
        # Apply spatial filtering if needed
        spatial_min = self.spatial_min_spinbox.value()
        spatial_max = self.spatial_max_spinbox.value()

        # Convert distance indices to spatial positions (assuming 5m per sample)
        spatial_samples = int((spatial_max - spatial_min) / 5.0)

        if data.shape[1] != spatial_samples:
            # Resample data to fit display range
            indices = np.linspace(0, data.shape[1]-1, spatial_samples, dtype=int)
            data = data[:, indices]

        # Apply amplitude scaling if auto-scale is disabled
        if not self.autoscale_checkbox.isChecked():
            data = np.clip(data, self.config.amplitude_range[0], self.config.amplitude_range[1])

        return data

    def _extract_spectrum_at_location(self, freq_data: np.ndarray, location: float) -> np.ndarray:
        """Extract frequency spectrum at specific spatial location"""
        # Convert location to data index
        spatial_min = self.spatial_min_spinbox.value()
        spatial_max = self.spatial_max_spinbox.value()

        # Assuming freq_data is organized as [time, frequency, spatial]
        if len(freq_data.shape) == 3:
            spatial_idx = int((location - spatial_min) / (spatial_max - spatial_min) * freq_data.shape[2])
            spatial_idx = np.clip(spatial_idx, 0, freq_data.shape[2] - 1)

            # Return latest time slice
            return freq_data[-1, :, spatial_idx]
        else:
            # Handle 2D data [frequency, spatial]
            spatial_idx = int((location - spatial_min) / (spatial_max - spatial_min) * freq_data.shape[1])
            spatial_idx = np.clip(spatial_idx, 0, freq_data.shape[1] - 1)

            return freq_data[:, spatial_idx]

    def _process_fifo3_waterfall_data(self, freq_data: np.ndarray) -> np.ndarray:
        """Process frequency domain data for waterfall display"""
        # Extract dominant frequency across spatial positions
        freq_min = self.freq_min_spinbox.value()
        freq_max = self.freq_max_spinbox.value()

        if len(freq_data.shape) == 3:
            # [time, frequency, spatial] -> [time, spatial] using dominant frequency
            # Find frequency with maximum amplitude at each spatial location
            dominant_freq_idx = np.argmax(np.abs(freq_data[-1]), axis=0)
            waterfall_data = np.abs(freq_data[-1, dominant_freq_idx, :])
        else:
            # [frequency, spatial] -> [spatial]
            waterfall_data = np.max(np.abs(freq_data), axis=0)

        return waterfall_data.reshape(1, -1)  # Ensure 2D for display

    def _update_performance_display(self):
        """Update performance metrics display"""
        compliance = self.performance_monitor.is_compliant()
        avg_fps = self.performance_monitor.get_average_fps()
        avg_refresh = self.performance_monitor.get_average_refresh_rate()
        avg_latency = self.performance_monitor.last_frame_time

        # Update status labels
        self.fps_label.setText(f"FPS: {avg_fps:.1f}")
        self.refresh_label.setText(f"Refresh: {avg_refresh:.1f} Hz")
        self.latency_label.setText(f"Latency: {avg_latency:.1f} ms")

        # Update compliance status
        fps_compliant, fps_val = compliance["60fps_rendering"]
        refresh_compliant, refresh_val = compliance["10fps_refresh"]
        latency_compliant, latency_val = compliance["latency"]

        if all([fps_compliant, refresh_compliant, latency_compliant]):
            self.compliance_status.setText("✓ Compliant")
            self.compliance_status.setStyleSheet("color: green; font-weight: bold;")
            self.compliance_label.setText("✓ Compliant")
            self.compliance_label.setStyleSheet("color: green; font-weight: bold;")
        else:
            violations = []
            if not fps_compliant:
                violations.append(f"FPS {fps_val:.1f}")
            if not refresh_compliant:
                violations.append(f"Refresh {refresh_val:.1f}")
            if not latency_compliant:
                violations.append(f"Latency {latency_val:.1f}ms")

            violation_text = ", ".join(violations)
            self.compliance_status.setText(f"⚠ Non-Compliant ({violation_text})")
            self.compliance_status.setStyleSheet("color: red; font-weight: bold;")
            self.compliance_label.setText("⚠ Non-Compliant")
            self.compliance_label.setStyleSheet("color: red; font-weight: bold;")

        # Emit performance signal
        self.performance_updated.emit({
            "fps": avg_fps,
            "refresh_rate": avg_refresh,
            "latency_ms": avg_latency,
            "compliance": compliance
        })

    # Event handlers
    def _on_mode_changed(self, mode_text: str):
        """Handle visualization mode change"""
        self.config.mode = VisualizationMode(mode_text)
        logger.info(f"Visualization mode changed to: {mode_text}")

    def _on_backend_changed(self, backend_text: str):
        """Handle rendering backend change"""
        self.config.rendering_backend = RenderingBackend(backend_text)

        if backend_text == RenderingBackend.OPENGL_ACCELERATED.value:
            # Initialize OpenGL renderer from T053
            try:
                from ..performance.opengl_renderer import create_waterfall_renderer
                self.opengl_renderer = create_waterfall_renderer()
                logger.info("OpenGL acceleration initialized successfully")
            except Exception as e:
                logger.warning(f"OpenGL acceleration failed, falling back: {e}")

        logger.info(f"Rendering backend changed to: {backend_text}")

    def enable_dual_mode(self, enabled: bool = True):
        """Enable or disable dual-mode visualization"""
        if enabled:
            self.config.mode = VisualizationMode.DUAL_MODE
            self.mode_combo.setCurrentText(VisualizationMode.DUAL_MODE.value)
            logger.info("Dual-mode visualization enabled")
        else:
            self.config.mode = VisualizationMode.TIME_DOMAIN_WATERFALL
            self.mode_combo.setCurrentText(VisualizationMode.TIME_DOMAIN_WATERFALL.value)
            logger.info("Dual-mode visualization disabled")

    def synchronize_dual_plots(self):
        """Synchronize dual-mode plots for consistent display"""
        if self.config.mode == VisualizationMode.DUAL_MODE:
            # Sync spatial ranges between plots
            spatial_min = self.spatial_min_spinbox.value()
            spatial_max = self.spatial_max_spinbox.value()

            # Sync zoom levels and view ranges
            if hasattr(self, 'dual_fifo2_plot') and hasattr(self, 'dual_spectrum_plot'):
                self.dual_fifo2_plot.setXRange(spatial_min, spatial_max)
                logger.info(f"Dual-mode plots synchronized to {spatial_min}-{spatial_max}m")

    def _on_fps_changed(self, fps: int):
        """Handle target FPS change"""
        self.config.target_fps = fps
        self.render_timer.setInterval(int(1000 / fps))  # Convert to milliseconds
        logger.info(f"Target FPS changed to: {fps}")

    def _on_autoscale_toggled(self, checked: bool):
        """Handle auto-scale toggle"""
        self.config.auto_scale = checked
        logger.info(f"Auto-scale changed to: {checked}")

    def get_configuration(self) -> VisualizationConfig:
        """Get current visualization configuration"""
        return self.config

    def set_configuration(self, config: VisualizationConfig):
        """Set visualization configuration"""
        self.config = config

        # Update UI controls
        self.mode_combo.setCurrentText(config.mode.value)
        self.backend_combo.setCurrentText(config.rendering_backend.value)
        self.fps_spinbox.setValue(config.target_fps)
        self.autoscale_checkbox.setChecked(config.auto_scale)

        self.spatial_min_spinbox.setValue(config.spatial_range[0])
        self.spatial_max_spinbox.setValue(config.spatial_range[1])
        self.freq_min_spinbox.setValue(config.frequency_range[0])
        self.freq_max_spinbox.setValue(config.frequency_range[1])

        logger.info("Visualization configuration updated")


# Convenience functions for creating visualization widgets
def create_waterfall_widget(title: str = "Waterfall Plot") -> Tuple[pg.PlotWidget, pg.ImageItem]:
    """Create a standard waterfall plot widget"""
    plot = pg.PlotWidget(title=title)
    plot.setLabel('bottom', 'Spatial Position', units='m')
    plot.setLabel('left', 'Time', units='s')
    plot.showGrid(x=True, y=True)

    image_item = pg.ImageItem()
    plot.addItem(image_item)

    return plot, image_item


def create_spectrum_widget(title: str = "Frequency Spectrum") -> Tuple[pg.PlotWidget, pg.PlotDataItem]:
    """Create a standard frequency spectrum plot widget"""
    plot = pg.PlotWidget(title=title)
    plot.setLabel('bottom', 'Frequency', units='Hz')
    plot.setLabel('left', 'Amplitude')
    plot.showGrid(x=True, y=True)

    curve = plot.plot(pen='cyan', width=2)

    return plot, curve


def setup_colormap(image_item: pg.ImageItem, colormap: str = 'viridis') -> pg.ColorBarItem:
    """Setup colormap for image item"""
    colorbar = pg.ColorBarItem(values=(0, 1), colorMap=colormap)
    colorbar.setImageItem(image_item)
    return colorbar


# Legacy compatibility - keep the old class name
class VisualizationsPanel(VisualizationPanel):
    """Legacy compatibility class - now redirects to VisualizationPanel"""
    pass
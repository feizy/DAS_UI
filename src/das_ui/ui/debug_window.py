"""
Signal Debug Window for DAS System
Oscilloscope-style signal debugging window with <100ms response time
Constitution-compliant real-time parameter adjustment capability
"""

import logging
import time
import numpy as np
from typing import Dict, Any, Optional, Callable, List, Tuple
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QGroupBox, QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox,
    QLineEdit, QFrame, QSplitter
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QThread
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QAction

try:
    import pyqtgraph as pg
    import pyqtgraph.opengl as gl
    PYQTGRAPH_AVAILABLE = True
except ImportError:
    logging.warning("PyQtGraph not available - using fallback rendering")
    PYQTGRAPH_AVAILABLE = False

from ..hardware.interfaces.pcie_interface import get_pcie_interface, AcquisitionMode, FIFOType
from ..hardware.interfaces.rs232_interface import get_rs232_interface, DeviceType
from ..data.models import SignalWaveform, HardwareConfiguration
from ..performance.threading import get_thread_manager, performance_context, ThreadPriority
from ..utils.logging import get_performance_logger

logger = logging.getLogger(__name__)
perf_logger = get_performance_logger()


class WaveformWidget(QWidget):
    """
    Oscilloscope-style waveform display widget
    Constitutional requirement: Real-time display with <100ms parameter response
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.waveform_data: Optional[np.ndarray] = None
        self.distance_array: Optional[np.ndarray] = None
        self.auto_scale = True
        self.y_range = (-1.0, 1.0)
        self.x_range = (0.0, 50000.0)
        self.cursor_position = None
        self.grid_enabled = True
        self.coordinate_callback = None
        self.colors = {
            'background': QColor(10, 10, 20),
            'grid': QColor(50, 50, 60),
            'waveform': QColor(0, 255, 100),
            'cursor': QColor(255, 255, 0),
            'text': QColor(200, 200, 200)
        }
        self.performance_stats = {
            'render_time_ms': 0.0,
            'fps': 0.0,
            'points_rendered': 0
        }

        if PYQTGRAPH_AVAILABLE:
            self._setup_pyqtgraph_widget()
        else:
            self._setup_fallback_widget()

        self.setMinimumSize(800, 400)

    def _setup_pyqtgraph_widget(self):
        """Setup PyQtGraph widget for high-performance rendering"""
        # Create plot widget
        self.plot_widget = pg.PlotWidget(title="Signal Waveform")
        self.plot_widget.setBackground('k')
        self.plot_widget.setLabel('left', 'Amplitude', units='V')
        self.plot_widget.setLabel('bottom', 'Distance', units='m')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.enableAutoRange(axis='xy')

        # Create plot item
        self.plot_item = self.plot_widget.plotItem
        self.plot_item.setDownsampling(auto=True, mode='peak')
        self.plot_item.setClipToView(True)

        # Create waveform curve
        self.waveform_curve = self.plot_item.plot(
            pen=pg.mkPen(color=self.colors['waveform'], width=2),
            antialias=True,
            name='Signal'
        )

        # Add crosshair cursor
        self.v_line = pg.InfiniteLine(angle=90, movable=False)
        self.h_line = pg.InfiniteLine(angle=0, movable=False)
        self.plot_item.addItem(self.v_line, ignoreBounds=True)
        self.plot_item.addItem(self.h_line, ignoreBounds=True)

        # Setup layout
        layout = QVBoxLayout()
        layout.addWidget(self.plot_widget)
        self.setLayout(layout)

        # Connect mouse events
        self.plot_widget.scene().sigMouseMoved.connect(self._mouse_moved)

    def _setup_fallback_widget(self):
        """Setup fallback widget for systems without PyQtGraph"""
        layout = QVBoxLayout()
        self.setLayout(layout)
        logger.warning("Using fallback waveform widget - performance may not meet constitutional requirements")

    def update_waveform(self, waveform: SignalWaveform):
        """Update waveform display with new data"""
        start_time = time.time()

        try:
            self.waveform_data = waveform.data_points
            self.distance_array = waveform.get_distance_array()

            if PYQTGRAPH_AVAILABLE and hasattr(self, 'waveform_curve'):
                # Update PyQtGraph curve
                self.waveform_curve.setData(self.distance_array, self.waveform_data)
                self.performance_stats['points_rendered'] = len(self.waveform_data)

                # Auto-scale if enabled
                if self.auto_scale:
                    self.plot_item.enableAutoRange()
                else:
                    self.plot_item.setRange(xRange=self.x_range, yRange=self.y_range)

            # Update performance statistics
            render_time = (time.time() - start_time) * 1000  # Convert to ms
            self.performance_stats['render_time_ms'] = render_time

            # Check constitutional compliance (<100ms response)
            if render_time > 100:
                logger.error(f"Constitutional violation: Waveform rendering took {render_time:.2f}ms > 100ms")

        except Exception as e:
            logger.error(f"Failed to update waveform: {e}")

    def set_coordinate_callback(self, callback):
        """Set callback function for coordinate updates"""
        self.coordinate_callback = callback

    def _mouse_moved(self, pos):
        """Handle mouse movement for cursor display"""
        if hasattr(self, 'plot_item') and self.waveform_data is not None:
            mouse_point = self.plot_item.vb.mapSceneToView(pos)
            x, y = mouse_point.x(), mouse_point.y()

            if self.distance_array is not None:
                # Find closest point on waveform
                idx = np.argmin(np.abs(self.distance_array - x))
                if 0 <= idx < len(self.waveform_data):
                    amplitude = self.waveform_data[idx]
                    distance = self.distance_array[idx]

                    # Update cursor lines
                    self.v_line.setPos(x)
                    self.h_line.setPos(y)

                    self.cursor_position = (distance, amplitude)

                    # Call coordinate callback if set
                    if self.coordinate_callback:
                        self.coordinate_callback(distance, amplitude, idx)

    def get_cursor_position(self) -> Optional[Tuple[float, float]]:
        """Get current cursor position (distance, amplitude)"""
        return self.cursor_position

    def set_display_range(self, x_range: Tuple[float, float], y_range: Tuple[float, float]):
        """Set manual display range"""
        self.x_range = x_range
        self.y_range = y_range
        self.auto_scale = False

        if PYQTGRAPH_AVAILABLE and hasattr(self, 'plot_item'):
            self.plot_item.setRange(xRange=x_range, yRange=y_range)

    def enable_grid(self, enabled: bool):
        """Enable/disable grid display"""
        self.grid_enabled = enabled
        if PYQTGRAPH_AVAILABLE and hasattr(self, 'plot_item'):
            self.plot_item.showGrid(x=enabled, y=enabled, alpha=0.3)

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get rendering performance statistics"""
        return self.performance_stats.copy()

    def paintEvent(self, event):
        """Override paint event for custom drawing if needed"""
        super().paintEvent(event)


class ParameterControlWidget(QWidget):
    """
    Parameter adjustment control widget
    Constitutional requirement: Real-time parameter adjustment with immediate effect
    """

    parameter_changed = Signal(str, float)  # parameter_name, value

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parameter_values = {}
        self.parameter_callbacks: Dict[str, Callable] = {}
        self._setup_ui()

    def _setup_ui(self):
        """Setup parameter control UI"""
        layout = QVBoxLayout()
        self.setLayout(layout)

        # EDFA Gain Control
        edfa_group = QGroupBox("EDFA Parameters")
        edfa_layout = QVBoxLayout()
        edfa_group.setLayout(edfa_layout)

        # Forward Gain
        forward_gain_layout = QHBoxLayout()
        forward_gain_layout.addWidget(QLabel("Forward Gain (dB):"))
        self.forward_gain_spin = QDoubleSpinBox()
        self.forward_gain_spin.setRange(0.0, 30.0)
        self.forward_gain_spin.setSingleStep(0.5)
        self.forward_gain_spin.setValue(15.0)
        self.forward_gain_spin.valueChanged.connect(
            lambda v: self._on_parameter_changed('edfa_forward_gain', v)
        )
        forward_gain_layout.addWidget(self.forward_gain_spin)
        edfa_layout.addLayout(forward_gain_layout)

        # Backward Gain
        backward_gain_layout = QHBoxLayout()
        backward_gain_layout.addWidget(QLabel("Backward Gain (dB):"))
        self.backward_gain_spin = QDoubleSpinBox()
        self.backward_gain_spin.setRange(0.0, 30.0)
        self.backward_gain_spin.setSingleStep(0.5)
        self.backward_gain_spin.setValue(15.0)
        self.backward_gain_spin.valueChanged.connect(
            lambda v: self._on_parameter_changed('edfa_backward_gain', v)
        )
        backward_gain_layout.addWidget(self.backward_gain_spin)
        edfa_layout.addLayout(backward_gain_layout)

        layout.addWidget(edfa_group)

        # Laser Parameters
        laser_group = QGroupBox("Laser Parameters")
        laser_layout = QVBoxLayout()
        laser_group.setLayout(laser_layout)

        # Output Power
        power_layout = QHBoxLayout()
        power_layout.addWidget(QLabel("Output Power (mW):"))
        self.power_spin = QDoubleSpinBox()
        self.power_spin.setRange(0.0, 100.0)
        self.power_spin.setSingleStep(1.0)
        self.power_spin.setValue(50.0)
        self.power_spin.valueChanged.connect(
            lambda v: self._on_parameter_changed('laser_power', v)
        )
        power_layout.addWidget(self.power_spin)
        laser_layout.addLayout(power_layout)

        layout.addWidget(laser_group)

        # FPGA Parameters
        fpga_group = QGroupBox("FPGA Parameters")
        fpga_layout = QVBoxLayout()
        fpga_group.setLayout(fpga_layout)

        # Pulse Width
        pulse_width_layout = QHBoxLayout()
        pulse_width_layout.addWidget(QLabel("Pulse Width:"))
        self.pulse_width_spin = QSpinBox()
        self.pulse_width_spin.setRange(1, 1000)
        self.pulse_width_spin.setValue(100)
        self.pulse_width_spin.valueChanged.connect(
            lambda v: self._on_parameter_changed('fpga_pulse_width', v)
        )
        pulse_width_layout.addWidget(self.pulse_width_spin)
        fpga_layout.addLayout(pulse_width_layout)

        layout.addWidget(fpga_group)

        # Apply and Reset buttons
        button_layout = QHBoxLayout()
        self.apply_button = QPushButton("Apply")
        self.apply_button.clicked.connect(self._apply_parameters)
        self.reset_button = QPushButton("Reset")
        self.reset_button.clicked.connect(self._reset_parameters)
        button_layout.addWidget(self.apply_button)
        button_layout.addWidget(self.reset_button)
        layout.addLayout(button_layout)

    def _on_parameter_changed(self, parameter_name: str, value: float):
        """Handle parameter change"""
        self.parameter_values[parameter_name] = value
        logger.debug(f"Parameter changed: {parameter_name} = {value}")

    @Slot()
    def _apply_parameters(self):
        """Apply parameter changes to hardware"""
        with performance_context("apply_parameters", ThreadPriority.HIGH):
            try:
                rs232_interface = get_rs232_interface()

                # Apply EDFA parameters
                if 'edfa_forward_gain' in self.parameter_values:
                    success = rs232_interface.send_command_sync(
                        'laser',  # Assuming laser interface manages EDFA
                        'set_parameter',
                        {'name': 'gain_forward', 'value': self.parameter_values['edfa_forward_gain']}
                    )
                    if not success.success:
                        logger.error(f"Failed to set EDFA forward gain: {success.error_message}")

                if 'edfa_backward_gain' in self.parameter_values:
                    success = rs232_interface.send_command_sync(
                        'laser',
                        'set_parameter',
                        {'name': 'gain_backward', 'value': self.parameter_values['edfa_backward_gain']}
                    )
                    if not success.success:
                        logger.error(f"Failed to set EDFA backward gain: {success.error_message}")

                # Apply laser parameters
                if 'laser_power' in self.parameter_values:
                    success = rs232_interface.send_command_sync(
                        'laser',
                        'set_parameter',
                        {'name': 'output_power', 'value': self.parameter_values['laser_power']}
                    )
                    if not success.success:
                        logger.error(f"Failed to set laser power: {success.error_message}")

                # Apply FPGA parameters
                if 'fpga_pulse_width' in self.parameter_values:
                    pcie_interface = get_pcie_interface()
                    from ..hardware.interfaces.pcie_interface import FPGAConfiguration
                    config = FPGAConfiguration(pulse_width=int(self.parameter_values['fpga_pulse_width']))
                    success = pcie_interface.configure_fpga(config)
                    if not success:
                        logger.error("Failed to configure FPGA parameters")

                logger.info("Parameters applied successfully")

            except Exception as e:
                logger.error(f"Failed to apply parameters: {e}")

    @Slot()
    def _reset_parameters(self):
        """Reset parameters to default values"""
        self.forward_gain_spin.setValue(15.0)
        self.backward_gain_spin.setValue(15.0)
        self.power_spin.setValue(50.0)
        self.pulse_width_spin.setValue(100)
        logger.info("Parameters reset to defaults")

    def set_parameter(self, parameter_name: str, value: float):
        """Set parameter value programmatically"""
        if parameter_name == 'edfa_forward_gain':
            self.forward_gain_spin.setValue(value)
        elif parameter_name == 'edfa_backward_gain':
            self.backward_gain_spin.setValue(value)
        elif parameter_name == 'laser_power':
            self.power_spin.setValue(value)
        elif parameter_name == 'fpga_pulse_width':
            self.pulse_width_spin.setValue(int(value))


class DebugWindow(QWidget):
    """
    Main debug window for signal analysis
    Constitutional requirement: <3 second startup time and <100ms parameter response
    """

    # Signal emitted when window is closed
    window_closed = Signal()
    # Signal emitted when debug mode state changes
    debug_mode_changed = Signal(bool)  # debug_mode_enabled

    def __init__(self, parent=None):
        super().__init__(parent)
        self.is_debug_mode = False
        self.acquisition_active = False
        self.refresh_rate = 1.0  # Hz (1-10 fps range)
        self.session_id = None
        self.performance_stats = {}

        self._setup_ui()
        # Don't auto-connect hardware or start timers
        # Only connect when debug mode is explicitly enabled

    def _setup_ui(self):
        """Setup debug window UI"""
        self.setWindowTitle("DAS Signal Debug Window - Click 'Enable Debug Mode' to start")
        self.setGeometry(100, 100, 1200, 800)

        # Create main layout
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        # Create splitter for resizable panels
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)

        # Left panel - Controls
        left_panel = QWidget()
        left_layout = QVBoxLayout()
        left_panel.setLayout(left_layout)

        # Debug mode controls
        debug_group = QGroupBox("Debug Mode Control")
        debug_layout = QVBoxLayout()
        debug_group.setLayout(debug_layout)

        self.debug_mode_checkbox = QCheckBox("Enable Debug Mode")
        self.debug_mode_checkbox.stateChanged.connect(self._toggle_debug_mode)
        debug_layout.addWidget(self.debug_mode_checkbox)

        self.auto_refresh_checkbox = QCheckBox("Auto Refresh")
        self.auto_refresh_checkbox.setChecked(True)
        debug_layout.addWidget(self.auto_refresh_checkbox)

        refresh_layout = QHBoxLayout()
        refresh_layout.addWidget(QLabel("Refresh Rate (Hz):"))
        self.refresh_spin = QSpinBox()
        self.refresh_spin.setRange(1, 10)
        self.refresh_spin.setValue(1)
        self.refresh_spin.valueChanged.connect(self._update_refresh_rate)
        refresh_layout.addWidget(self.refresh_spin)
        debug_layout.addLayout(refresh_layout)

        self.manual_trigger_button = QPushButton("Manual Trigger")
        self.manual_trigger_button.clicked.connect(self._manual_trigger)
        self.manual_trigger_button.setEnabled(False)
        debug_layout.addWidget(self.manual_trigger_button)

        left_layout.addWidget(debug_group)

        # Parameter controls
        self.parameter_widget = ParameterControlWidget()
        left_layout.addWidget(self.parameter_widget)

        # Status display
        status_group = QGroupBox("Status")
        status_layout = QVBoxLayout()
        status_group.setLayout(status_layout)

        self.status_label = QLabel("Status: Normal Mode")
        status_layout.addWidget(self.status_label)

        self.performance_label = QLabel("Performance: --")
        status_layout.addWidget(self.performance_label)

        left_layout.addWidget(status_group)
        left_layout.addStretch()

        splitter.addWidget(left_panel)

        # Right panel - Waveform display
        right_panel = QWidget()
        right_layout = QVBoxLayout()
        right_panel.setLayout(right_layout)

        # Waveform widget
        self.waveform_widget = WaveformWidget()
        # Set coordinate update callback
        self.waveform_widget.set_coordinate_callback(self._update_coordinate_display)
        right_layout.addWidget(self.waveform_widget)

        # Coordinate display
        coord_container = QWidget()
        coord_layout = QHBoxLayout()
        coord_container.setLayout(coord_layout)

        # Distance coordinate label
        self.distance_label = QLabel("Distance: --")
        self.distance_label.setStyleSheet("QLabel { color: #00ff00; font-family: monospace; padding: 2px; }")
        coord_layout.addWidget(self.distance_label)

        coord_layout.addStretch()

        # Amplitude coordinate label
        self.amplitude_label = QLabel("Amplitude: --")
        self.amplitude_label.setStyleSheet("QLabel { color: #00ff00; font-family: monospace; padding: 2px; }")
        coord_layout.addWidget(self.amplitude_label)

        coord_layout.addStretch()

        # Sample index label
        self.sample_index_label = QLabel("Sample: --")
        self.sample_index_label.setStyleSheet("QLabel { color: #00ff00; font-family: monospace; padding: 2px; }")
        coord_layout.addWidget(self.sample_index_label)

        right_layout.addWidget(coord_container)

        splitter.addWidget(right_panel)

        # Set splitter sizes
        splitter.setSizes([300, 900])

        # Create button container at bottom
        button_container = QWidget()
        button_layout = QHBoxLayout()
        button_container.setLayout(button_layout)

        # Add exit debug button
        self.exit_debug_action = QAction("Exit Debug", self)
        exit_debug_button = QPushButton("Exit Debug")
        exit_debug_button.clicked.connect(self._close_debug_window)
        button_layout.addWidget(exit_debug_button)
        button_layout.addStretch()

        # Add button container to main layout
        main_layout.addWidget(button_container)

    def _setup_timer(self):
        """Setup refresh timer for auto-update"""
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self._refresh_display)
        self.refresh_timer.start(int(1000 / self.refresh_rate))

    def _connect_hardware(self):
        """Connect to hardware interfaces"""
        try:
            # Get PCIe interface (will auto-connect)
            pcie_interface = get_pcie_interface()

            # Get RS232 interface
            rs232_interface = get_rs232_interface()

            logger.info("Hardware interfaces connected for debug mode")

        except Exception as e:
            logger.error(f"Failed to connect hardware interfaces: {e}")

    def _toggle_debug_mode(self, state):
        """Toggle debug mode on/off"""
        new_debug_mode = (state == 2)  # 2 is Qt.CheckState.Checked

        # Prevent recursive calls
        if new_debug_mode == self.is_debug_mode:
            return

        self.is_debug_mode = new_debug_mode

        if self.is_debug_mode:
            self._enter_debug_mode()
        else:
            self._exit_debug_mode()

        # Emit debug mode state change signal
        logger.info(f"Emitting debug mode changed signal: {self.is_debug_mode}")
        self.debug_mode_changed.emit(self.is_debug_mode)

    def _enter_debug_mode(self):
        """Enter debug mode"""
        start_time = time.time()

        try:
            # Connect hardware interfaces only when debug mode is enabled
            self._connect_hardware()
            self._setup_timer()

            pcie_interface = get_pcie_interface()

            # Start single-frame acquisition
            session_id = f"debug_{int(time.time())}"
            success = pcie_interface.start_acquisition(
                session_id,
                AcquisitionMode.SINGLE_FRAME
            )

            if success:
                self.session_id = session_id
                self.acquisition_active = True
                self.manual_trigger_button.setEnabled(True)
                self.status_label.setText("Status: Debug Mode - Single Frame")
                # Emit signal to confirm debug mode is active
                self.debug_mode_changed.emit(True)
            else:
                self.is_debug_mode = False  # Don't trigger checkbox state change
                self.debug_mode_checkbox.blockSignals(True)
                self.debug_mode_checkbox.setChecked(False)
                self.debug_mode_checkbox.blockSignals(False)
                # Emit debug mode changed signal to reflect failure
                self.debug_mode_changed.emit(False)

            # Check constitutional compliance (<3 second startup)
            startup_time = (time.time() - start_time) * 1000
            if startup_time > 3000:
                logger.error(f"Constitutional violation: Debug mode startup took {startup_time:.2f}ms > 3s")

        except Exception as e:
            logger.error(f"Failed to enter debug mode: {e}")
            self.is_debug_mode = False  # Don't trigger checkbox state change
            self.debug_mode_checkbox.blockSignals(True)
            self.debug_mode_checkbox.setChecked(False)
            self.debug_mode_checkbox.blockSignals(False)
            # Emit debug mode changed signal to reflect failure
            self.debug_mode_changed.emit(False)

    def _update_coordinate_display(self, distance: float, amplitude: float, sample_index: int):
        """Update coordinate display labels"""
        # Update distance label
        self.distance_label.setText(f"Distance: {distance:.1f} m")

        # Update amplitude label
        self.amplitude_label.setText(f"Amplitude: {amplitude:.4f}")

        # Update sample index label
        total_samples = len(self.waveform_widget.waveform_data) if self.waveform_widget.waveform_data is not None else 0
        if total_samples > 0:
            self.sample_index_label.setText(f"Sample: {sample_index}/{total_samples}")
        else:
            self.sample_index_label.setText("Sample: --")

    def _close_debug_window(self):
        """Close debug window and exit debug mode"""
        # First exit debug mode properly
        if self.is_debug_mode:
            self._exit_debug_mode()

        # Then close the window
        self.close()

    def _exit_debug_mode(self):
        """Exit debug mode and resume normal operation"""
        try:
            pcie_interface = get_pcie_interface()

            if self.acquisition_active:
                # Stop current session
                pcie_interface.stop_acquisition()
                self.acquisition_active = False
                self.session_id = None

            self.manual_trigger_button.setEnabled(False)
            self.status_label.setText("Status: Normal Mode")
            self.is_debug_mode = False
            # Block signals to prevent triggering toggle again
            self.debug_mode_checkbox.blockSignals(True)
            self.debug_mode_checkbox.setChecked(False)
            self.debug_mode_checkbox.blockSignals(False)

            # Stop the refresh timer when exiting debug mode
            if hasattr(self, 'refresh_timer'):
                self.refresh_timer.stop()

            logger.info("Exited debug mode")

        except Exception as e:
            logger.error(f"Failed to exit debug mode: {e}")

    def _manual_trigger(self):
        """Manual trigger for single frame acquisition"""
        if not self.is_debug_mode:
            return

        with performance_context("manual_trigger", ThreadPriority.HIGH):
            try:
                pcie_interface = get_pcie_interface()

                # Read single frame from FIFO2
                data = pcie_interface.read_fifo_sync(
                    FIFOType.FIFO2,
                    10000  # 10,000 points
                )

                if len(data) > 0:
                    # Create waveform and update display
                    waveform = SignalWaveform(
                        data_points=data,
                        timestamp=time.time(),
                        distance_range=(0.0, 50000.0),
                        session_id=self.session_id
                    )
                    self.waveform_widget.update_waveform(waveform)
                    logger.info("Manual trigger completed")
                else:
                    logger.warning("No data received from manual trigger")

            except Exception as e:
                logger.error(f"Manual trigger failed: {e}")

    def _refresh_display(self):
        """Auto-refresh display"""
        if not self.is_debug_mode or not self.auto_refresh_checkbox.isChecked():
            return

        self._manual_trigger()

    def _update_refresh_rate(self, rate: int):
        """Update refresh rate"""
        self.refresh_rate = rate
        # Only update timer if it exists (i.e., debug mode is active)
        if hasattr(self, 'refresh_timer'):
            self.refresh_timer.setInterval(int(1000 / rate))

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get debug window performance statistics"""
        stats = {
            'debug_mode_active': self.is_debug_mode,
            'refresh_rate_hz': self.refresh_rate,
            'acquisition_active': self.acquisition_active,
            'session_id': self.session_id
        }

        # Add waveform widget performance stats
        if hasattr(self.waveform_widget, 'get_performance_stats'):
            stats['waveform_rendering'] = self.waveform_widget.get_performance_stats()

        return stats

    def closeEvent(self, event):
        """Handle window close event"""
        self._exit_debug_mode()
        self.window_closed.emit()
        # Ensure debug mode state is set to false when closing
        if self.is_debug_mode:
            self.is_debug_mode = False
            self.debug_mode_changed.emit(False)
        super().closeEvent(event)
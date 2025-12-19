"""
Base Data Models for DAS System
Constitution-compliant data structures for <100ms latency processing
"""

import numpy as np
from typing import Dict, Any, Optional, List, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import time
import uuid

# Import hardware configuration from plan
from . import processors


class AcquisitionStatus(Enum):
    """Data acquisition status"""
    IDLE = "idle"
    RUNNING = "running"
    DEBUG = "debug"
    ERROR = "error"
    STOPPING = "stopping"


class AlertSeverity(Enum):
    """Alert severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class HardwareHealth(Enum):
    """Hardware health status"""
    OK = "ok"
    WARNING = "warning"
    ERROR = "error"
    UNKNOWN = "unknown"


@dataclass
class LaserConfiguration:
    """Laser parameter configuration"""
    output_power: float = 50.0      # Output power in mW (0-100)
    wavelength: float = 1550.0     # Wavelength in nm (1520-1570)
    temperature: float = 25.0      # Temperature in °C (10-40)
    status: HardwareHealth = HardwareHealth.OK

    def validate(self) -> bool:
        """Validate laser configuration parameters"""
        return (0 <= self.output_power <= 100 and
                1520 <= self.wavelength <= 1570 and
                10 <= self.temperature <= 40)


@dataclass
class EDFAConfiguration:
    """EDFA amplifier configuration"""
    gain_forward: float = 15.0     # Forward gain in dB (0-30)
    gain_backward: float = 15.0    # Backward gain in dB (0-30)
    mode: str = "APC"              # Gain control mode ('APC' or 'ACC')
    pump_current: float = 1000.0   # Pump current in mA (0-2000)
    status: HardwareHealth = HardwareHealth.OK

    def validate(self) -> bool:
        """Validate EDFA configuration parameters"""
        return (0 <= self.gain_forward <= 30 and
                0 <= self.gain_backward <= 30 and
                0 <= self.pump_current <= 2000 and
                self.mode in ['APC', 'ACC'])


@dataclass
class FBGConfiguration:
    """FBG temperature control configuration"""
    target_temperature: float = 25.0   # Target temperature in °C (10-40)
    current_temperature: float = 25.0  # Current temperature in °C
    tec_enabled: bool = True           # TEC controller state
    status: HardwareHealth = HardwareHealth.OK

    def validate(self) -> bool:
        """Validate FBG configuration parameters"""
        return 10 <= self.target_temperature <= 40


@dataclass
class FPGAConfiguration:
    """FPGA acquisition configuration"""
    pulse_width: int = 100               # Pulse width in clock cycles
    pulse_period: int = 1000            # Pulse period in clock cycles
    acquisition_start: int = 0          # Acquisition window start point
    acquisition_length: int = 10000     # Acquisition window length
    sampling_ratio: float = 1.0         # Time sampling ratio (0-1)
    spatial_interval: int = 1           # Spatial sampling interval
    differential_mode: str = "reference" # 'reference' or 'adjacent'
    status: HardwareHealth = HardwareHealth.OK

    def validate(self) -> bool:
        """Validate FPGA configuration parameters"""
        return (self.acquisition_length > 0 and
                0 <= self.sampling_ratio <= 1 and
                self.differential_mode in ['reference', 'adjacent'])


@dataclass
class HardwareConfiguration:
    """Complete hardware configuration for all components"""
    laser_config: LaserConfiguration = field(default_factory=LaserConfiguration)
    edfa_config: EDFAConfiguration = field(default_factory=EDFAConfiguration)
    fbg_config: FBGConfiguration = field(default_factory=FBGConfiguration)
    fpga_config: FPGAConfiguration = field(default_factory=FPGAConfiguration)
    updated_at: float = field(default_factory=time.time)

    def validate(self) -> bool:
        """Validate all hardware configurations"""
        return (self.laser_config.validate() and
                self.edfa_config.validate() and
                self.fbg_config.validate() and
                self.fpga_config.validate())

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'laser_config': self.laser_config.__dict__,
            'edfa_config': self.edfa_config.__dict__,
            'fbg_config': self.fbg_config.__dict__,
            'fpga_config': self.fpga_config.__dict__,
            'updated_at': self.updated_at
        }


@dataclass
class SignalWaveform:
    """
    Raw Rayleigh backscatter signal data
    Constitutional requirement: 10,000 sampling points for <100ms processing
    """
    data_points: np.ndarray
    timestamp: float
    distance_range: Tuple[float, float] = (0.0, 50000.0)  # 50km fiber
    sample_rate: float = 1000000.0  # 1 MHz sample rate
    pulse_width: float = 100e-9     # 100ns pulse width
    fiber_length: float = 50000.0   # 50km fiber length
    session_id: Optional[str] = None

    def __post_init__(self):
        """Validate waveform data after initialization"""
        if self.data_points is None:
            self.data_points = np.array([], dtype=np.float32)
        elif len(self.data_points) != 10000:
            # Pad or truncate to meet constitutional requirement
            if len(self.data_points) > 10000:
                self.data_points = self.data_points[:10000]
            else:
                padding = np.zeros(10000 - len(self.data_points), dtype=np.float32)
                self.data_points = np.concatenate([self.data_points, padding])

        # Ensure float32 type for performance
        self.data_points = self.data_points.astype(np.float32)

    def validate(self) -> bool:
        """Validate waveform data for constitutional compliance"""
        return (len(self.data_points) == 10000 and
                self.data_points.dtype == np.float32 and
                self.distance_range[1] > self.distance_range[0] and
                self.sample_rate > 0 and
                self.pulse_width > 0 and
                self.fiber_length > 0)

    def get_distance_array(self) -> np.ndarray:
        """Get distance array for the waveform"""
        return np.linspace(self.distance_range[0], self.distance_range[1], len(self.data_points))

    def get_amplitude_stats(self) -> Dict[str, float]:
        """Get amplitude statistics"""
        return {
            'peak_amplitude': float(np.max(np.abs(self.data_points))),
            'rms_amplitude': float(np.sqrt(np.mean(self.data_points**2))),
            'mean_amplitude': float(np.mean(self.data_points)),
            'std_amplitude': float(np.std(self.data_points))
        }


@dataclass
class AcquisitionData:
    """Time-domain data streams from acquisition system"""
    fifo1_data: Optional[np.ndarray] = None  # Full raw data stream
    fifo2_data: Optional[np.ndarray] = None  # Time-domain processed data
    fifo3_data: Optional[np.ndarray] = None  # Frequency-domain data
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Validate acquisition data after initialization"""
        # Convert to float32 arrays if provided
        if self.fifo1_data is not None:
            self.fifo1_data = self.fifo1_data.astype(np.float32)
        if self.fifo2_data is not None:
            self.fifo2_data = self.fifo2_data.astype(np.float32)
        if self.fifo3_data is not None:
            self.fifo3_data = self.fifo3_data.astype(np.float32)

    def is_complete(self) -> bool:
        """Check if acquisition is complete"""
        return self.end_time is not None

    def get_duration(self) -> float:
        """Get acquisition duration in seconds"""
        if self.end_time is not None:
            return self.end_time - self.start_time
        return time.time() - self.start_time


@dataclass
class AlertEvent:
    """
    Alert event data with constitutional ±2.5m accuracy requirement
    Generated within 500ms of threshold violation
    """
    alert_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=time.time)
    location_meters: float = 0.0      # Location along fiber with ±2.5m accuracy
    severity: AlertSeverity = AlertSeverity.MEDIUM
    alert_type: str = "threshold"
    message: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[float] = None
    session_id: Optional[str] = None

    def validate(self) -> bool:
        """Validate alert event data"""
        return (self.location_meters >= 0 and
                self.severity in AlertSeverity and
                len(self.message) > 0)

    def acknowledge(self, user: str):
        """Acknowledge the alert"""
        self.acknowledged = True
        self.acknowledged_by = user
        self.acknowledged_at = time.time()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'alert_id': self.alert_id,
            'timestamp': self.timestamp,
            'location_meters': self.location_meters,
            'severity': self.severity.value,
            'alert_type': self.alert_type,
            'message': self.message,
            'data': self.data,
            'acknowledged': self.acknowledged,
            'acknowledged_by': self.acknowledged_by,
            'acknowledged_at': self.acknowledged_at,
            'session_id': self.session_id
        }


@dataclass
class VisualizationState:
    """Current visualization and display parameters"""
    plot_configurations: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    zoom_levels: Dict[str, float] = field(default_factory=dict)
    pan_positions: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    color_maps: Dict[str, str] = field(default_factory=dict)
    frequency_ranges: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    display_mode: str = "waterfall"
    updated_at: float = field(default_factory=time.time)

    def set_plot_config(self, plot_id: str, config: Dict[str, Any]):
        """Set configuration for specific plot"""
        self.plot_configurations[plot_id] = config
        self.updated_at = time.time()

    def get_plot_config(self, plot_id: str) -> Optional[Dict[str, Any]]:
        """Get configuration for specific plot"""
        return self.plot_configurations.get(plot_id)


@dataclass
class SystemStatus:
    """Real-time system performance and health metrics"""
    acquisition_status: AcquisitionStatus = AcquisitionStatus.IDLE
    sampling_rate: float = 0.0                    # Current sampling rate in Hz
    pulse_frequency: float = 0.0                 # Current pulse frequency in Hz
    data_throughput: float = 0.0                 # Data throughput in MB/s
    fifo_utilization: Dict[str, float] = field(default_factory=dict)
    disk_space_used: float = 0.0                  # Disk space used in GB
    disk_space_free: float = 0.0                  # Disk space free in GB
    hardware_health: Dict[str, HardwareHealth] = field(default_factory=dict)
    error_count: int = 0
    last_error: Optional[str] = None
    last_update: float = field(default_factory=time.time)
    performance_metrics: Dict[str, float] = field(default_factory=dict)

    def update_hardware_health(self, component: str, health: HardwareHealth):
        """Update hardware component health status"""
        self.hardware_health[component] = health
        self.last_update = time.time()

    def set_error(self, error_message: str):
        """Set error state"""
        self.error_count += 1
        self.last_error = error_message
        self.last_update = time.time()

    def clear_error(self):
        """Clear error state"""
        self.last_error = None
        self.last_update = time.time()

    def is_healthy(self) -> bool:
        """Check if system is healthy"""
        return (self.acquisition_status != AcquisitionStatus.ERROR and
                all(health != HardwareHealth.ERROR for health in self.hardware_health.values()))


@dataclass
class StorageConfiguration:
    """Data storage and export configuration"""
    storage_path: str = "./data"
    file_format: str = "hdf5"                     # 'bin', 'mat', 'hdf5'
    naming_convention: str = "DAS_YYYYMMDD_HHMMSS"
    auto_export: bool = True
    compression_enabled: bool = True
    max_storage_size: float = 1000.0              # Maximum storage size in GB
    retention_days: int = 30                      # Data retention period in days

    def validate(self) -> bool:
        """Validate storage configuration"""
        return (self.file_format in ['bin', 'mat', 'hdf5'] and
                self.max_storage_size > 0 and
                self.retention_days >= 0)


# Factory functions for creating model instances

def create_signal_waveform(data_points: Union[np.ndarray, List[float]],
                          distance_range: Tuple[float, float] = (0.0, 50000.0),
                          sample_rate: float = 1000000.0,
                          session_id: Optional[str] = None) -> SignalWaveform:
    """Create a signal waveform with constitutional validation"""
    if isinstance(data_points, list):
        data_points = np.array(data_points, dtype=np.float32)

    return SignalWaveform(
        data_points=data_points,
        timestamp=time.time(),
        distance_range=distance_range,
        sample_rate=sample_rate,
        pulse_width=100e-9,
        fiber_length=distance_range[1],
        session_id=session_id
    )


def create_alert_event(location_meters: float,
                      severity: AlertSeverity,
                      message: str,
                      alert_type: str = "threshold",
                      data: Optional[Dict[str, Any]] = None) -> AlertEvent:
    """Create an alert event with ±2.5m accuracy requirement"""
    return AlertEvent(
        timestamp=time.time(),
        location_meters=location_meters,
        severity=severity,
        alert_type=alert_type,
        message=message,
        data=data or {}
    )


def create_acquisition_session(session_id: Optional[str] = None) -> AcquisitionData:
    """Create a new acquisition session"""
    return AcquisitionData(session_id=session_id or str(uuid.uuid4()))


def create_default_hardware_config() -> HardwareConfiguration:
    """Create default hardware configuration"""
    return HardwareConfiguration(
        laser_config=LaserConfiguration(),
        edfa_config=EDFAConfiguration(),
        fbg_config=FBGConfiguration(),
        fpga_config=FPGAConfiguration()
    )
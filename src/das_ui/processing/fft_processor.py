"""
FFT Processor for Real-Time Frequency Analysis
Constitutional compliance: Real-time FFT processing for FIFO3 frequency domain visualization
Supports 10-1000Hz frequency range with windowing functions and peak detection
"""

import logging
import time
import numpy as np
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass
from enum import Enum
from scipy import signal
from scipy.fft import fft, fftfreq, rfft, rfftfreq

logger = logging.getLogger(__name__)


class WindowFunction(Enum):
    """Supported window functions for FFT"""
    HANNING = "hanning"
    HAMMING = "hamming"
    BLACKMAN = "blackman"
    BARTLETT = "bartlett"
    KAISER = "kaiser"
    FLAT_TOP = "flat_top"
    NONE = "none"


@dataclass
class FFTConfig:
    """Configuration for FFT processing"""
    sample_rate: float = 2000.0  # Hz (typical DAS sample rate)
    window_function: WindowFunction = WindowFunction.HANNING
    window_size: int = 1024  # FFT size
    overlap: float = 0.5  # 50% overlap for better time resolution
    frequency_range: Tuple[float, float] = (10.0, 1000.0)  # 10-1000Hz
    use_dc_removal: bool = True
    apply_detrending: bool = True
    scaling: str = "density"  # 'density' or 'spectrum'

    # Performance settings
    use_fft_cache: bool = True
    max_processing_time_ms: float = 10.0  # Constitutional compliance

    # Advanced settings
    zero_padding: int = 0  # Additional zeros for frequency interpolation
    kaiser_beta: float = 6.0  # Kaiser window parameter


class FrequencyAnalysis:
    """Advanced frequency analysis tools"""

    @staticmethod
    def find_peak_frequencies(fft_magnitude: np.ndarray, frequencies: np.ndarray,
                              min_prominence: float = 0.1, min_height: float = 0.05) -> Tuple[np.ndarray, np.ndarray]:
        """Find peak frequencies in FFT spectrum"""
        # Use scipy's find_peaks for robust peak detection
        peaks, properties = signal.find_peaks(
            fft_magnitude,
            prominence=min_prominence,
            height=min_height,
            distance=5  # Minimum distance between peaks
        )

        peak_freqs = frequencies[peaks]
        peak_magnitudes = fft_magnitude[peaks]

        return peak_freqs, peak_magnitudes

    @staticmethod
    def compute_spectral_centroid(fft_magnitude: np.ndarray, frequencies: np.ndarray) -> float:
        """Compute spectral centroid (center of mass of spectrum)"""
        if np.sum(fft_magnitude) == 0:
            return 0.0

        return np.sum(frequencies * fft_magnitude) / np.sum(fft_magnitude)

    @staticmethod
    def compute_spectral_bandwidth(fft_magnitude: np.ndarray, frequencies: np.ndarray) -> float:
        """Compute spectral bandwidth"""
        centroid = FrequencyAnalysis.compute_spectral_centroid(fft_magnitude, frequencies)

        if np.sum(fft_magnitude) == 0:
            return 0.0

        variance = np.sum(((frequencies - centroid) ** 2) * fft_magnitude) / np.sum(fft_magnitude)
        return np.sqrt(variance)

    @staticmethod
    def compute_spectral_rolloff(fft_magnitude: np.ndarray, frequencies: np.ndarray,
                               rolloff_percent: float = 0.85) -> float:
        """Compute frequency below which rolloff_percent of spectral energy is contained"""
        total_energy = np.sum(fft_magnitude)
        if total_energy == 0:
            return 0.0

        cumulative_energy = np.cumsum(fft_magnitude)
        rolloff_threshold = rolloff_percent * total_energy

        # Find frequency where cumulative energy exceeds threshold
        rolloff_indices = np.where(cumulative_energy >= rolloff_threshold)[0]

        if len(rolloff_indices) > 0:
            return frequencies[rolloff_indices[0]]
        else:
            return frequencies[-1]

    @staticmethod
    def compute_spectral_flux(prev_fft: np.ndarray, curr_fft: np.ndarray) -> float:
        """Compute spectral flux (rate of change of spectrum)"""
        if len(prev_fft) != len(curr_fft):
            return 0.0

        # Positive differences only (to avoid negative flux)
        diff = np.maximum(0, curr_fft - prev_fft)
        return np.sum(diff)


class FFTProcessor:
    """Real-time FFT processor for DAS frequency analysis"""

    def __init__(self, config: Optional[FFTConfig] = None):
        self.config = config or FFTConfig()
        self.window_cache: Dict[str, np.ndarray] = {}

        # Pre-compute FFT frequencies
        self.fft_frequencies = None
        self._compute_fft_frequencies()

        # Window function
        self.window = self._create_window()

        # Performance tracking
        self.processing_times: List[float] = []
        self.max_samples = 100

        # Previous spectrum for spectral flux calculation
        self.previous_spectrum = None

        logger.info(f"FFT processor initialized: {self.config.window_size}-point FFT, "
                    f"range {self.config.frequency_range[0]}-{self.config.frequency_range[1]}Hz")

    def _compute_fft_frequencies(self):
        """Compute FFT frequency bins"""
        if self.config.zero_padding > 0:
            effective_size = self.config.window_size + self.config.zero_padding
        else:
            effective_size = self.config.window_size

        # Use rfftfreq for real FFT (more efficient)
        self.fft_frequencies = rfftfreq(effective_size, 1.0 / self.config.sample_rate)

    def _create_window(self) -> np.ndarray:
        """Create window function for FFT"""
        window_size = self.config.window_size
        window_type = self.config.window_function

        if window_type == WindowFunction.NONE:
            return np.ones(window_size)
        elif window_type == WindowFunction.HANNING:
            return np.hanning(window_size)
        elif window_type == WindowFunction.HAMMING:
            return np.hamming(window_size)
        elif window_type == WindowFunction.BLACKMAN:
            return np.blackman(window_size)
        elif window_type == WindowFunction.BARTLETT:
            return np.bartlett(window_size)
        elif window_type == WindowFunction.KAISER:
            return np.kaiser(window_size, self.config.kaiser_beta)
        elif window_type == WindowFunction.FLAT_TOP:
            return np.array([0.21557895, 0.41663158, 0.49736683, 0.49736683, 0.41663158, 0.21557895,
                             0.49736683, 1.0, 1.0, 0.49736683, 0.21557895, 0.41663158, 0.49736683,
                             0.49736683, 0.41663158, 0.21557895])[:window_size]  # Simplified flat top
        else:
            logger.warning(f"Unknown window type: {window_type}, using Hanning")
            return np.hanning(window_size)

    def process_signal(self, time_signal: np.ndarray) -> Dict[str, Any]:
        """Process time-domain signal to frequency domain"""
        start_time = time.time()

        try:
            # Validate input
            if len(time_signal) != self.config.window_size:
                if len(time_signal) < self.config.window_size:
                    # Pad signal to required length
                    time_signal = np.pad(time_signal, (0, self.config.window_size - len(time_signal)))
                else:
                    # Truncate signal to required length
                    time_signal = time_signal[:self.config.window_size]

            # Apply preprocessing
            processed_signal = self._preprocess_signal(time_signal)

            # Apply window function
            windowed_signal = processed_signal * self.window

            # Compute FFT
            if self.config.zero_padding > 0:
                # Pad with zeros for better frequency resolution
                padded_signal = np.pad(windowed_signal, (0, self.config.zero_padding))
                fft_result = rfft(padded_signal)
            else:
                fft_result = rfft(windowed_signal)

            # Compute magnitude spectrum
            fft_magnitude = np.abs(fft_result)

            # Apply scaling
            if self.config.scaling == "density":
                fft_magnitude = fft_magnitude / self.config.sample_rate
            elif self.config.scaling == "spectrum":
                fft_magnitude = fft_magnitude / len(fft_magnitude)

            # Filter to frequency range
            freq_mask = (self.fft_frequencies >= self.config.frequency_range[0]) & \
                       (self.fft_frequencies <= self.config.frequency_range[1])

            filtered_frequencies = self.fft_frequencies[freq_mask]
            filtered_magnitude = fft_magnitude[freq_mask]

            # Compute additional frequency domain features
            spectral_features = self._compute_spectral_features(filtered_magnitude, filtered_frequencies)

            # Store previous spectrum for spectral flux
            spectral_flux = 0.0
            if self.previous_spectrum is not None and len(self.previous_spectrum) == len(filtered_magnitude):
                spectral_flux = FrequencyAnalysis.compute_spectral_flux(self.previous_spectrum, filtered_magnitude)

            self.previous_spectrum = filtered_magnitude.copy()

            # Record performance
            processing_time = (time.time() - start_time) * 1000
            self._record_performance(processing_time)

            # Check constitutional compliance
            if processing_time > self.config.max_processing_time_ms:
                logger.warning(f"FFT processing time {processing_time:.2f}ms exceeds limit ({self.config.max_processing_time_ms}ms)")

            return {
                'frequencies': filtered_frequencies,
                'magnitude': filtered_magnitude,
                'phase': np.angle(fft_result[freq_mask]),
                'spectral_centroid': spectral_features['centroid'],
                'spectral_bandwidth': spectral_features['bandwidth'],
                'spectral_rolloff': spectral_features['rolloff'],
                'peak_frequencies': spectral_features['peak_frequencies'],
                'peak_magnitudes': spectral_features['peak_magnitudes'],
                'spectral_flux': spectral_flux,
                'processing_time_ms': processing_time,
                'fft_size': self.config.window_size + self.config.zero_padding
            }

        except Exception as e:
            logger.error(f"FFT processing failed: {e}")
            return {
                'frequencies': np.array([]),
                'magnitude': np.array([]),
                'phase': np.array([]),
                'spectral_centroid': 0.0,
                'spectral_bandwidth': 0.0,
                'spectral_rolloff': 0.0,
                'peak_frequencies': np.array([]),
                'peak_magnitudes': np.array([]),
                'spectral_flux': 0.0,
                'processing_time_ms': (time.time() - start_time) * 1000,
                'fft_size': self.config.window_size
            }

    def _preprocess_signal(self, signal: np.ndarray) -> np.ndarray:
        """Apply signal preprocessing"""
        processed = signal.astype(np.float64)

        # Remove DC offset if requested
        if self.config.use_dc_removal:
            processed = processed - np.mean(processed)

        # Apply detrending if requested
        if self.config.apply_detrending:
            processed = processed - np.linspace(processed[0], processed[-1], len(processed))

        return processed

    def _compute_spectral_features(self, magnitude: np.ndarray, frequencies: np.ndarray) -> Dict[str, Any]:
        """Compute spectral features"""
        try:
            # Find peaks
            peak_freqs, peak_mags = FrequencyAnalysis.find_peak_frequencies(magnitude, frequencies)

            # Compute spectral descriptors
            centroid = FrequencyAnalysis.compute_spectral_centroid(magnitude, frequencies)
            bandwidth = FrequencyAnalysis.compute_spectral_bandwidth(magnitude, frequencies)
            rolloff = FrequencyAnalysis.compute_spectral_rolloff(magnitude, frequencies)

            return {
                'centroid': float(centroid),
                'bandwidth': float(bandwidth),
                'rolloff': float(rolloff),
                'peak_frequencies': peak_freqs,
                'peak_magnitudes': peak_mags
            }
        except Exception as e:
            logger.error(f"Spectral feature computation failed: {e}")
            return {
                'centroid': 0.0,
                'bandwidth': 0.0,
                'rolloff': 0.0,
                'peak_frequencies': np.array([]),
                'peak_magnitudes': np.array([])
            }

    def process_waterfall_data(self, time_series_data: np.ndarray,
                              spatial_positions: Optional[np.ndarray] = None) -> np.ndarray:
        """Process multi-channel time series data for frequency waterfall"""
        start_time = time.time()

        try:
            # time_series_data shape: (time_samples, spatial_positions)
            n_time, n_spatial = time_series_data.shape

            # Initialize output array
            n_freq_bins = len(self.fft_frequencies)
            frequency_waterfall = np.zeros((n_spatial, n_freq_bins))

            # Process each spatial position
            for i in range(n_spatial):
                signal_slice = time_series_data[:, i]
                fft_result = self.process_signal(signal_slice)

                # Store magnitude spectrum
                if len(fft_result['magnitude']) == n_freq_bins:
                    frequency_waterfall[i, :] = fft_result['magnitude']
                else:
                    # Handle size mismatch (shouldn't happen with proper config)
                    min_size = min(len(fft_result['magnitude']), n_freq_bins)
                    frequency_waterfall[i, :min_size] = fft_result['magnitude'][:min_size]

            processing_time = (time.time() - start_time) * 1000
            logger.info(f"Processed waterfall data in {processing_time:.2f}ms: {n_time}x{n_spatial} -> {frequency_waterfall.shape}")

            return frequency_waterfall

        except Exception as e:
            logger.error(f"Waterfall FFT processing failed: {e}")
            return np.zeros((1, len(self.fft_frequencies)))

    def _record_performance(self, processing_time_ms: float):
        """Record performance metrics"""
        self.processing_times.append(processing_time_ms)
        if len(self.processing_times) > self.max_samples:
            self.processing_times.pop(0)

    def get_performance_metrics(self) -> Dict[str, float]:
        """Get FFT processing performance metrics"""
        if not self.processing_times:
            return {
                'avg_processing_time_ms': 0.0,
                'max_processing_time_ms': 0.0,
                'last_processing_time_ms': 0.0,
                'is_compliant': True
            }

        avg_time = sum(self.processing_times) / len(self.processing_times)
        max_time = max(self.processing_times)
        last_time = self.processing_times[-1]

        return {
            'avg_processing_time_ms': avg_time,
            'max_processing_time_ms': max_time,
            'last_processing_time_ms': last_time,
            'is_compliant': avg_time <= self.config.max_processing_time_ms
        }

    def update_config(self, new_config: FFTConfig):
        """Update FFT processor configuration"""
        self.config = new_config

        # Recompute dependent values
        self._compute_fft_frequencies()
        self.window = self._create_window()

        logger.info(f"FFT processor updated: {self.config.window_size}-point FFT, "
                    f"window: {self.config.window_function.value}")

    def set_frequency_range(self, min_freq: float, max_freq: float):
        """Set frequency analysis range"""
        self.config.frequency_range = (min_freq, max_freq)
        logger.info(f"Frequency range updated to {min_freq}-{max_freq} Hz")

    def set_window_function(self, window_type: WindowFunction):
        """Set window function"""
        self.config.window_function = window_type
        self.window = self._create_window()
        logger.info(f"Window function changed to {window_type.value}")

    def cleanup(self):
        """Clean up resources"""
        self.window_cache.clear()
        self.previous_spectrum = None
        logger.info("FFT processor cleaned up")


# Convenience functions for creating FFT processors
def create_fft_processor(sample_rate: float = 2000.0,
                       window_size: int = 1024,
                       frequency_range: Tuple[float, float] = (10.0, 1000.0),
                       window_function: WindowFunction = WindowFunction.HANNING) -> FFTProcessor:
    """Create FFT processor with common configuration"""
    config = FFTConfig(
        sample_rate=sample_rate,
        window_size=window_size,
        frequency_range=frequency_range,
        window_function=window_function
    )
    return FFTProcessor(config)
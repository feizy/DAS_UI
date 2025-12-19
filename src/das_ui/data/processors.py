"""
Signal Processing Algorithms for DAS System
High-performance processing for 10,000-point waveforms with <100ms latency
Constitution-compliant signal processing pipeline
"""

import numpy as np
import logging
from typing import Dict, Any, Optional, Tuple, List, Union
from scipy import signal as scipy_signal
from scipy.fft import fft, fftfreq
import time

logger = logging.getLogger(__name__)

try:
    from ..performance.c_extensions import get_performance_accelerator
    CPP_ACCELERATOR_AVAILABLE = True
except ImportError:
    logger.warning("C++ extensions not available - using Python fallbacks")
    CPP_ACCELERATOR_AVAILABLE = False


class SignalProcessor:
    """
    High-performance signal processor for DAS waveforms
    Constitutional requirement: <100ms processing for 10,000-point waveforms
    """

    def __init__(self):
        self.sample_rate = 1_000_000.0  # 1 MHz default sample rate
        self.performance_accelerator = None
        self.processing_stats = {
            'waveforms_processed': 0,
            'total_processing_time': 0.0,
            'max_processing_time': 0.0,
            'constitutional_violations': 0  # >100ms processing time
        }

        if CPP_ACCELERATOR_AVAILABLE:
            self.performance_accelerator = get_performance_accelerator()
            logger.info("C++ performance accelerator loaded for signal processing")
        else:
            logger.warning("Using Python-only signal processing - performance may not meet constitutional requirements")

    def process_waveform(self, data: np.ndarray, sample_rate: Optional[float] = None) -> np.ndarray:
        """
        Process raw signal waveform with constitutional compliance monitoring
        """
        start_time = time.time()

        if sample_rate:
            self.sample_rate = sample_rate

        try:
            # Use C++ accelerator if available
            if self.performance_accelerator:
                processed_data = self.performance_accelerator.process_signal(data, self.sample_rate)
            else:
                processed_data = self._process_waveform_fallback(data)

            # Update performance statistics
            processing_time = (time.time() - start_time) * 1000  # Convert to ms
            self.processing_stats['waveforms_processed'] += 1
            self.processing_stats['total_processing_time'] += processing_time
            self.processing_stats['max_processing_time'] = max(
                self.processing_stats['max_processing_time'], processing_time
            )

            # Check constitutional compliance (<100ms processing)
            if processing_time > 100:
                self.processing_stats['constitutional_violations'] += 1
                logger.error(f"Constitutional violation: Signal processing took {processing_time:.2f}ms > 100ms")

            return processed_data

        except Exception as e:
            logger.error(f"Signal processing failed: {e}")
            return data  # Return original data on error

    def _process_waveform_fallback(self, data: np.ndarray) -> np.ndarray:
        """
        Python fallback implementation with NumPy optimization
        """
        # Apply window function to reduce spectral leakage
        window = np.hanning(len(data))
        windowed_data = data * window

        # Apply high-pass filter to remove DC component
        if len(data) > 10:
            # Simple high-pass filter using subtraction of moving average
            kernel_size = min(101, len(data) // 10)
            kernel = np.ones(kernel_size) / kernel_size
            moving_avg = np.convolve(windowed_data, kernel, mode='same')
            filtered_data = windowed_data - moving_avg
        else:
            filtered_data = windowed_data

        # Apply gain normalization
        if len(filtered_data) > 0 and np.max(np.abs(filtered_data)) > 0:
            normalized_data = filtered_data / np.max(np.abs(filtered_data))
        else:
            normalized_data = filtered_data

        return normalized_data.astype(np.float32)

    def apply_filter(self, data: np.ndarray, filter_type: str, cutoff_freq: float = 1000.0,
                    order: int = 4) -> np.ndarray:
        """
        Apply digital filter to signal data
        """
        start_time = time.time()

        try:
            nyquist = self.sample_rate / 2.0
            normalized_cutoff = cutoff_freq / nyquist

            if filter_type == 'lowpass':
                b, a = scipy_signal.butter(order, normalized_cutoff, btype='low')
            elif filter_type == 'highpass':
                b, a = scipy_signal.butter(order, normalized_cutoff, btype='high')
            elif filter_type == 'bandpass':
                # Assume bandpass around cutoff_freq ± 100Hz
                low_freq = max(10, cutoff_freq - 100) / nyquist
                high_freq = min(0.9, cutoff_freq + 100) / nyquist
                b, a = scipy_signal.butter(order, [low_freq, high_freq], btype='band')
            elif filter_type == 'bandstop':
                # Assume bandstop around cutoff_freq ± 100Hz
                low_freq = max(10, cutoff_freq - 100) / nyquist
                high_freq = min(0.9, cutoff_freq + 100) / nyquist
                b, a = scipy_signal.butter(order, [low_freq, high_freq], btype='bandstop')
            else:
                raise ValueError(f"Unknown filter type: {filter_type}")

            # Apply filter with zero-phase filtering
            filtered_data = scipy_signal.filtfilt(b, a, data)

            # Check processing time
            processing_time = (time.time() - start_time) * 1000
            if processing_time > 100:
                logger.error(f"Constitutional violation: Filter application took {processing_time:.2f}ms > 100ms")

            return filtered_data.astype(np.float32)

        except Exception as e:
            logger.error(f"Filter application failed: {e}")
            return data.astype(np.float32)

    def compute_fft(self, data: np.ndarray, window_function: str = 'hanning') -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute FFT of signal data with frequency analysis
        Returns: (frequencies, magnitudes)
        """
        start_time = time.time()

        try:
            # Apply window function
            if window_function == 'hanning':
                window = np.hanning(len(data))
            elif window_function == 'hamming':
                window = np.hamming(len(data))
            elif window_function == 'blackman':
                window = np.blackman(len(data))
            elif window_function == 'rectangular':
                window = np.ones(len(data))
            else:
                window = np.hanning(len(data))

            windowed_data = data * window

            # Compute FFT
            fft_data = fft(windowed_data)
            frequencies = fftfreq(len(data), 1.0 / self.sample_rate)

            # Get positive frequencies only
            pos_freq_idx = frequencies >= 0
            frequencies = frequencies[pos_freq_idx]
            magnitudes = np.abs(fft_data[pos_freq_idx])

            # Check processing time
            processing_time = (time.time() - start_time) * 1000
            if processing_time > 100:
                logger.error(f"Constitutional violation: FFT computation took {processing_time:.2f}ms > 100ms")

            return frequencies.astype(np.float32), magnitudes.astype(np.float32)

        except Exception as e:
            logger.error(f"FFT computation failed: {e}")
            return np.array([]), np.array([])

    def find_peaks(self, data: np.ndarray, threshold: float = 0.5, min_distance: int = 100) -> List[Tuple[int, float]]:
        """
        Find peaks in signal data
        Returns: List of (index, amplitude) tuples
        """
        try:
            peaks, properties = scipy_signal.find_peaks(
                data,
                height=threshold,
                distance=min_distance
            )

            peak_data = [(int(peak), float(data[peak])) for peak in peaks]
            return peak_data

        except Exception as e:
            logger.error(f"Peak detection failed: {e}")
            return []

    def calculate_snr(self, signal_data: np.ndarray, noise_window: Tuple[int, int] = None) -> float:
        """
        Calculate signal-to-noise ratio
        """
        try:
            if noise_window is None:
                # Use first 10% of signal as noise reference
                noise_samples = int(len(signal_data) * 0.1)
                noise_data = signal_data[:noise_samples]
                signal_data_clean = signal_data[noise_samples:]
            else:
                noise_data = signal_data[noise_window[0]:noise_window[1]]
                signal_data_clean = signal_data

            if len(noise_data) == 0 or len(signal_data_clean) == 0:
                return 0.0

            # Calculate RMS values
            signal_rms = np.sqrt(np.mean(signal_data_clean**2))
            noise_rms = np.sqrt(np.mean(noise_data**2))

            if noise_rms == 0:
                return float('inf') if signal_rms > 0 else 0.0

            # SNR in dB
            snr_db = 20 * np.log10(signal_rms / noise_rms)
            return snr_db

        except Exception as e:
            logger.error(f"SNR calculation failed: {e}")
            return 0.0

    def get_statistics(self, data: np.ndarray) -> Dict[str, float]:
        """
        Calculate statistical measures for signal data
        """
        try:
            if len(data) == 0:
                return {}

            stats = {
                'mean': float(np.mean(data)),
                'std': float(np.std(data)),
                'min': float(np.min(data)),
                'max': float(np.max(data)),
                'peak_to_peak': float(np.max(data) - np.min(data)),
                'rms': float(np.sqrt(np.mean(data**2))),
                'skewness': float(scipy_signal.stats.skew(data)),
                'kurtosis': float(scipy_signal.stats.kurtosis(data))
            }

            return stats

        except Exception as e:
            logger.error(f"Statistics calculation failed: {e}")
            return {}

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get signal processing performance statistics"""
        stats = self.processing_stats.copy()

        if stats['waveforms_processed'] > 0:
            stats['avg_processing_time_ms'] = (
                stats['total_processing_time'] / stats['waveforms_processed']
            )
        else:
            stats['avg_processing_time_ms'] = 0.0

        return stats


# Global signal processor instance
_global_signal_processor: Optional[SignalProcessor] = None


def get_signal_processor() -> SignalProcessor:
    """Get the global signal processor instance"""
    global _global_signal_processor
    if _global_signal_processor is None:
        _global_signal_processor = SignalProcessor()
    return _global_signal_processor
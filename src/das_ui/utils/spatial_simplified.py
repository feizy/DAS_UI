"""
Simplified Spatial Mapping for DAS UI System
Distance-only accuracy requirements without complex coordinate transformations
Constitutional compliance: ±2.5m distance accuracy along fiber
"""

import logging
import time
import math
import numpy as np
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


@dataclass
class FiberPosition:
    """Simplified fiber position - distance only"""
    distance: float  # Distance along fiber in meters
    confidence: float = 1.0  # Position confidence (0.0-1.0)

    def __post_init__(self):
        """Validate fiber position"""
        if self.distance < 0:
            raise ValueError(f"Distance cannot be negative: {self.distance}")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"Confidence must be 0.0-1.0: {self.confidence}")


class FiberSegment:
    """Simplified fiber segment for distance-based mapping"""

    def __init__(self, start_distance: float, end_distance: float,
                 description: str = "", accuracy_m: float = 2.5):
        """
        Initialize fiber segment

        Args:
            start_distance: Start distance in meters
            end_distance: End distance in meters
            description: Segment description
            accuracy_m: Positional accuracy in meters
        """
        self.start_distance = start_distance
        self.end_distance = end_distance
        self.description = description
        self.accuracy_m = accuracy_m
        self.length = end_distance - start_distance

    def contains_distance(self, distance: float) -> bool:
        """Check if distance is within segment"""
        return self.start_distance <= distance <= self.end_distance

    def get_relative_position(self, distance: float) -> float:
        """
        Get relative position within segment (0.0 to 1.0)

        Args:
            distance: Distance along fiber

        Returns:
            Relative position (0.0 = start, 1.0 = end)
        """
        if not self.contains_distance(distance):
            raise ValueError(f"Distance {distance}m not in segment [{self.start_distance}, {self.end_distance}]")

        if self.length == 0:
            return 0.0

        return (distance - self.start_distance) / self.length


class SimplifiedSpatialMapper:
    """
    Simplified spatial mapper focusing on distance accuracy
    Constitutional requirement: ±2.5m distance accuracy
    """

    def __init__(self, fiber_length_m: float, accuracy_target_m: float = 2.5):
        """
        Initialize simplified spatial mapper

        Args:
            fiber_length_m: Total fiber length in meters
            accuracy_target_m: Target accuracy in meters (default 2.5m)
        """
        self.fiber_length_m = fiber_length_m
        self.accuracy_target_m = accuracy_target_m

        # Fiber segments for different zones
        self.segments: List[FiberSegment] = []

        # Performance metrics
        self.metrics = {
            'transformations': 0,
            'total_time_us': 0.0,
            'average_time_us': 0.0,
            'accuracy_violations': 0,
            'last_accuracy_check': None
        }

        # Initialize with single segment
        self.add_segment(0.0, fiber_length_m, "Main fiber", accuracy_target_m)

        logger.info(f"Simplified spatial mapper initialized: {fiber_length_m}m fiber, ±{accuracy_target_m}m accuracy")

    def add_segment(self, start_distance: float, end_distance: float,
                   description: str = "", accuracy_m: Optional[float] = None) -> None:
        """
        Add fiber segment with specific characteristics

        Args:
            start_distance: Start distance in meters
            end_distance: End distance in meters
            description: Segment description
            accuracy_m: Override default accuracy for this segment
        """
        if accuracy_m is None:
            accuracy_m = self.accuracy_target_m

        segment = FiberSegment(start_distance, end_distance, description, accuracy_m)

        # Remove only the exact overlap, not partial overlaps
        self.segments = [s for s in self.segments
                        if not (s.start_distance == start_distance and s.end_distance == end_distance)]

        self.segments.append(segment)

        # Sort segments by start distance
        self.segments.sort(key=lambda s: s.start_distance)

        logger.info(f"Added segment: {description} ({start_distance}-{end_distance}m, ±{accuracy_m}m)")

    def find_segment(self, distance: float) -> Optional[FiberSegment]:
        """
        Find segment containing specific distance

        Args:
            distance: Distance along fiber in meters

        Returns:
            Fiber segment or None if out of range
        """
        # Find all segments that contain the distance
        containing_segments = [s for s in self.segments if s.contains_distance(distance)]

        if not containing_segments:
            return None

        # Return the most specific segment (smallest length)
        return min(containing_segments, key=lambda s: s.length)

    def validate_distance_accuracy(self, distance: float, expected_distance: float) -> Dict[str, Any]:
        """
        Validate distance accuracy against constitutional requirements

        Args:
            distance: Measured distance
            expected_distance: Expected true distance

        Returns:
            Validation result with accuracy metrics
        """
        error = abs(distance - expected_distance)
        segment = self.find_segment(distance)

        # Use segment-specific accuracy or default
        accuracy_threshold = segment.accuracy_m if segment else self.accuracy_target_m

        is_compliant = error <= accuracy_threshold

        # Update metrics
        if not is_compliant:
            self.metrics['accuracy_violations'] += 1
            logger.warning(f"Distance accuracy violation: {error:.3f}m > {accuracy_threshold}m at {distance}m")

        self.metrics['last_accuracy_check'] = {
            'distance': distance,
            'expected_distance': expected_distance,
            'error_m': error,
            'threshold_m': accuracy_threshold,
            'compliant': is_compliant,
            'timestamp': time.time()
        }

        return {
            'error_m': error,
            'threshold_m': accuracy_threshold,
            'compliant': is_compliant,
            'segment': segment.description if segment else 'Unknown',
            'violation': not is_compliant
        }

    def get_position_info(self, distance: float) -> Dict[str, Any]:
        """
        Get comprehensive position information for distance

        Args:
            distance: Distance along fiber in meters

        Returns:
            Position information dictionary
        """
        start_time = time.time()

        try:
            # Validate distance range
            if distance < 0 or distance > self.fiber_length_m:
                return {
                    'distance': distance,
                    'valid': False,
                    'error': f'Distance {distance}m out of range [0, {self.fiber_length_m}m]'
                }

            # Find containing segment
            segment = self.find_segment(distance)

            position_info = {
                'distance': distance,
                'valid': True,
                'segment': segment.description if segment else 'Unknown',
                'segment_start': segment.start_distance if segment else None,
                'segment_end': segment.end_distance if segment else None,
                'relative_position': segment.get_relative_position(distance) if segment else None,
                'accuracy_m': segment.accuracy_m if segment else self.accuracy_target_m
            }

            # Update performance metrics
            transform_time = (time.time() - start_time) * 1000000  # microseconds
            self._update_metrics(transform_time)

            # Check constitutional compliance
            if transform_time > 50:  # 50 microseconds target for simple operations
                logger.warning(f"Position lookup {transform_time:.1f}μs exceeds 50μs target")

            return position_info

        except Exception as e:
            logger.error(f"Failed to get position info for {distance}m: {e}")
            return {
                'distance': distance,
                'valid': False,
                'error': str(e)
            }

    def get_fiber_overview(self) -> Dict[str, Any]:
        """
        Get overview of fiber configuration

        Returns:
            Fiber overview information
        """
        return {
            'total_length_m': self.fiber_length_m,
            'accuracy_target_m': self.accuracy_target_m,
            'segment_count': len(self.segments),
            'segments': [
                {
                    'description': seg.description,
                    'start_distance': seg.start_distance,
                    'end_distance': seg.end_distance,
                    'length_m': seg.length,
                    'accuracy_m': seg.accuracy_m
                }
                for seg in self.segments
            ],
            'metrics': self.metrics.copy()
        }

    def _update_metrics(self, processing_time_us: float) -> None:
        """Update performance metrics"""
        self.metrics['transformations'] += 1
        self.metrics['total_time_us'] += processing_time_us

        if self.metrics['transformations'] > 0:
            self.metrics['average_time_us'] = (
                self.metrics['total_time_us'] / self.metrics['transformations']
            )

    def get_performance_stats(self) -> Dict[str, Any]:
        """
        Get performance statistics for constitutional compliance monitoring

        Returns:
            Performance statistics dictionary
        """
        return {
            'transformations_performed': self.metrics['transformations'],
            'average_processing_time_us': self.metrics['average_time_us'],
            'total_processing_time_us': self.metrics['total_time_us'],
            'accuracy_violations': self.metrics['accuracy_violations'],
            'violation_rate': (
                self.metrics['accuracy_violations'] / max(self.metrics['transformations'], 1)
            ) * 100,
            'constitutional_compliance': {
                'target_accuracy_m': self.accuracy_target_m,
                'target_processing_time_us': 50,
                'accuracy_compliant': self.metrics['accuracy_violations'] == 0,
                'performance_compliant': self.metrics['average_time_us'] <= 50
            },
            'last_accuracy_check': self.metrics.get('last_accuracy_check')
        }


# Global simplified spatial mapper instance
_spatial_mapper = None


def get_simplified_spatial_mapper(fiber_length_m: float = 50000.0,
                                 accuracy_target_m: float = 2.5) -> SimplifiedSpatialMapper:
    """
    Get or create global simplified spatial mapper instance

    Args:
        fiber_length_m: Total fiber length in meters
        accuracy_target_m: Target accuracy in meters

    Returns:
        Simplified spatial mapper instance
    """
    global _spatial_mapper
    if _spatial_mapper is None:
        _spatial_mapper = SimplifiedSpatialMapper(fiber_length_m, accuracy_target_m)
    return _spatial_mapper


def shutdown_simplified_spatial_mapper():
    """Shutdown simplified spatial mapper and cleanup resources"""
    global _spatial_mapper
    if _spatial_mapper:
        logger.info("Simplified spatial mapper shutdown")
        _spatial_mapper = None


# Convenience functions for common operations
def validate_distance_position(distance: float, expected_distance: float) -> bool:
    """
    Validate distance position accuracy

    Args:
        distance: Measured distance
        expected_distance: Expected distance

    Returns:
        True if within accuracy requirements
    """
    mapper = get_simplified_spatial_mapper()
    result = mapper.validate_distance_accuracy(distance, expected_distance)
    return result['compliant']


def get_distance_position_info(distance: float) -> Dict[str, Any]:
    """
    Get position information for distance

    Args:
        distance: Distance along fiber in meters

    Returns:
        Position information dictionary
    """
    mapper = get_simplified_spatial_mapper()
    return mapper.get_position_info(distance)
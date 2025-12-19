"""
Spatial Mapping Foundation for DAS UI System
Constitutional compliance for ±2.5m accuracy requirement in fiber optic sensing
"""

import math
import time
import logging
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass
from enum import Enum
import numpy as np

logger = logging.getLogger(__name__)


class CoordinateSystem(Enum):
    """Supported coordinate systems for spatial mapping"""
    CARTESIAN = "cartesian"  # X, Y, Z coordinates
    GEOGRAPHIC = "geographic"  # Latitude, longitude, elevation
    FIBER_DISTANCE = "fiber_distance"  # Distance along fiber cable
    RELATIVE = "relative"  # Relative position from reference point


@dataclass
class Point3D:
    """3D point representation"""
    x: float
    y: float
    z: float

    def to_array(self) -> np.ndarray:
        """Convert to numpy array"""
        return np.array([self.x, self.y, self.z])

    @classmethod
    def from_array(cls, arr: np.ndarray) -> 'Point3D':
        """Create from numpy array"""
        return cls(x=arr[0], y=arr[1], z=arr[2])

    def distance_to(self, other: 'Point3D') -> float:
        """Calculate Euclidean distance to another point"""
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2 + (self.z - other.z)**2)


@dataclass
class GeoPoint:
    """Geographic point with latitude, longitude, and elevation"""
    latitude: float  # Degrees
    longitude: float  # Degrees
    elevation: float  # Meters above sea level

    def to_cartesian(self) -> Point3D:
        """Convert to Cartesian coordinates (approximation)"""
        # Simple projection (for higher accuracy, use proper geodetic libraries)
        R = 6371000  # Earth radius in meters

        lat_rad = math.radians(self.latitude)
        lon_rad = math.radians(self.longitude)

        x = R * math.cos(lat_rad) * math.cos(lon_rad)
        y = R * math.cos(lat_rad) * math.sin(lon_rad)
        z = R * math.sin(lat_rad) + self.elevation

        return Point3D(x=x, y=y, z=z)


@dataclass
class FiberSegment:
    """Fiber cable segment with spatial information"""
    start_distance: float  # Distance along fiber (meters)
    end_distance: float    # Distance along fiber (meters)
    start_point: Point3D   # 3D coordinates of start point
    end_point: Point3D     # 3D coordinates of end point
    accuracy_m: float = 2.5  # Accuracy in meters (constitutional requirement)
    calibration_factor: float = 1.0  # Distance calibration factor


@dataclass
class SpatialMapping:
    """Spatial mapping configuration and parameters"""
    reference_point: Point3D  # Origin reference point
    coordinate_system: CoordinateSystem
    fiber_length_m: float      # Total fiber length in meters
    accuracy_target_m: float = 2.5  # Constitutional accuracy requirement
    calibration_points: List[Tuple[float, Point3D]] = None  # Distance to coordinate mappings

    def __post_init__(self):
        if self.calibration_points is None:
            self.calibration_points = []


class SpatialMapper:
    """
    High-performance spatial mapping engine for DAS system
    Constitutional requirement: ±2.5m accuracy for spatial positioning
    """

    def __init__(self, mapping: SpatialMapping):
        """
        Initialize spatial mapper

        Args:
            mapping: Spatial mapping configuration
        """
        self.mapping = mapping
        self.fiber_segments: List[FiberSegment] = []
        self.calibration_matrix = np.eye(3)  # 3x3 transformation matrix
        self.calibration_offset = np.zeros(3)  # Translation vector

        # Performance metrics
        self.metrics = {
            'transformations_performed': 0,
            'average_transform_time_us': 0.0,
            'total_transform_time_us': 0.0,
            'accuracy_violations': 0,
            'last_accuracy_check': time.time()
        }

        # Pre-compute fiber segments for efficiency
        self._initialize_fiber_segments()
        self._compute_calibration_transform()

        logger.info(f"Spatial mapper initialized: {mapping.coordinate_system.value} "
                   f"with {len(self.fiber_segments)} segments")

    def _initialize_fiber_segments(self):
        """Initialize fiber segments based on mapping configuration"""
        if not self.mapping.calibration_points:
            # Create simple linear segments if no calibration points
            num_segments = max(1, int(self.mapping.fiber_length_m / 1000))  # 1km segments
            segment_length = self.mapping.fiber_length_m / num_segments

            for i in range(num_segments):
                start_dist = i * segment_length
                end_dist = (i + 1) * segment_length

                # Simple linear interpolation
                start_point = Point3D(x=start_dist, y=0, z=0)
                end_point = Point3D(x=end_dist, y=0, z=0)

                segment = FiberSegment(
                    start_distance=start_dist,
                    end_distance=end_dist,
                    start_point=start_point,
                    end_point=end_point,
                    accuracy_m=self.mapping.accuracy_target_m
                )
                self.fiber_segments.append(segment)
        else:
            # Create segments from calibration points
            sorted_points = sorted(self.mapping.calibration_points, key=lambda x: x[0])

            for i in range(len(sorted_points) - 1):
                start_dist, start_point = sorted_points[i]
                end_dist, end_point = sorted_points[i + 1]

                segment = FiberSegment(
                    start_distance=start_dist,
                    end_distance=end_dist,
                    start_point=start_point,
                    end_point=end_point,
                    accuracy_m=self.mapping.accuracy_target_m
                )
                self.fiber_segments.append(segment)

    def _compute_calibration_transform(self):
        """Compute calibration transformation matrix from calibration points"""
        if len(self.mapping.calibration_points) < 3:
            logger.warning("Insufficient calibration points for accurate transformation")
            return

        try:
            # Extract calibration points
            distances = np.array([p[0] for p in self.mapping.calibration_points])
            points = np.array([p[1].to_array() for p in self.mapping.calibration_points])

            # Compute least squares transformation
            # This is simplified - real implementation would use proper calibration algorithms
            A = np.column_stack([distances, np.ones_like(distances)])

            # For each dimension separately
            for dim in range(3):
                coeffs, _, _, _ = np.linalg.lstsq(A, points[:, dim], rcond=None)
                # Use linear coefficients for transformation
                self.calibration_matrix[dim, 0] = coeffs[0]  # Scale factor
                self.calibration_offset[dim] = coeffs[1]     # Offset

            logger.info("Calibration transformation computed successfully")

        except Exception as e:
            logger.error(f"Failed to compute calibration transform: {e}")

    def distance_to_coordinates(self, distance: float) -> Optional[Point3D]:
        """
        Convert distance along fiber to 3D coordinates
        Constitutional compliance: ±2.5m accuracy

        Args:
            distance: Distance along fiber in meters

        Returns:
            3D coordinates or None if distance out of range
        """
        start_time = time.time()

        try:
            # Find appropriate fiber segment
            segment = self._find_segment_for_distance(distance)
            if segment is None:
                logger.warning(f"Distance {distance}m is out of fiber range")
                return None

            # Interpolate position within segment
            t = (distance - segment.start_distance) / (segment.end_distance - segment.start_distance)
            t = max(0.0, min(1.0, t))  # Clamp to [0, 1]

            # Linear interpolation
            x = segment.start_point.x + t * (segment.end_point.x - segment.start_point.x)
            y = segment.start_point.y + t * (segment.end_point.y - segment.start_point.y)
            z = segment.start_point.z + t * (segment.end_point.z - segment.start_point.z)

            # Apply calibration transformation
            point = np.array([x, y, z])
            calibrated_point = self.calibration_matrix @ point + self.calibration_offset

            coordinates = Point3D(
                x=calibrated_point[0],
                y=calibrated_point[1],
                z=calibrated_point[2]
            )

            # Update performance metrics
            transform_time = (time.time() - start_time) * 1000000  # microseconds
            self._update_transform_metrics(transform_time)

            # Check constitutional compliance
            if transform_time > 100:  # 100 microseconds target
                logger.warning(f"Spatial transform {transform_time:.1f}μs exceeds 100μs target")

            return coordinates

        except Exception as e:
            logger.error(f"Failed to convert distance {distance} to coordinates: {e}")
            return None

    def coordinates_to_distance(self, point: Point3D) -> Optional[float]:
        """
        Convert 3D coordinates to distance along fiber
        Constitutional compliance: ±2.5m accuracy

        Args:
            point: 3D coordinates

        Returns:
            Distance along fiber in meters or None if point not on fiber
        """
        start_time = time.time()

        try:
            point_array = point.to_array()

            # Find closest segment
            closest_segment = None
            min_distance = float('inf')

            for segment in self.fiber_segments:
                # Calculate distance from point to line segment
                dist_to_segment = self._point_to_segment_distance(point_array, segment)
                if dist_to_segment < min_distance:
                    min_distance = dist_to_segment
                    closest_segment = segment

            if closest_segment is None:
                return None

            # Check constitutional accuracy requirement
            if min_distance > self.mapping.accuracy_target_m:
                self.metrics['accuracy_violations'] += 1
                logger.warning(f"Accuracy violation: {min_distance:.2f}m > {self.mapping.accuracy_target_m}m")

            # Project point onto closest segment
            distance_along_segment = self._project_point_to_segment(point_array, closest_segment)

            # Convert to total distance along fiber
            total_distance = closest_segment.start_distance + distance_along_segment

            # Update performance metrics
            transform_time = (time.time() - start_time) * 1000000  # microseconds
            self._update_transform_metrics(transform_time)

            return total_distance

        except Exception as e:
            logger.error(f"Failed to convert coordinates to distance: {e}")
            return None

    def _find_segment_for_distance(self, distance: float) -> Optional[FiberSegment]:
        """Find fiber segment that contains the given distance"""
        for segment in self.fiber_segments:
            if segment.start_distance <= distance <= segment.end_distance:
                return segment
        return None

    def _point_to_segment_distance(self, point: np.ndarray, segment: FiberSegment) -> float:
        """Calculate minimum distance from point to line segment"""
        start = segment.start_point.to_array()
        end = segment.end_point.to_array()

        # Vector from start to end
        segment_vec = end - start
        segment_length = np.linalg.norm(segment_vec)

        if segment_length == 0:
            return np.linalg.norm(point - start)

        # Vector from start to point
        point_vec = point - start

        # Project point onto line
        t = np.dot(point_vec, segment_vec) / (segment_length ** 2)
        t = max(0.0, min(1.0, t))  # Clamp to segment

        # Closest point on segment
        closest_point = start + t * segment_vec

        # Distance to closest point
        return np.linalg.norm(point - closest_point)

    def _project_point_to_segment(self, point: np.ndarray, segment: FiberSegment) -> float:
        """Project point onto fiber segment and return distance along segment"""
        start = segment.start_point.to_array()
        end = segment.end_point.to_array()

        segment_vec = end - start
        segment_length = np.linalg.norm(segment_vec)

        if segment_length == 0:
            return 0.0

        point_vec = point - start
        t = np.dot(point_vec, segment_vec) / (segment_length ** 2)

        return max(0.0, min(t, 1.0)) * segment_length

    def _update_transform_metrics(self, transform_time_us: float):
        """Update transformation performance metrics"""
        self.metrics['transformations_performed'] += 1
        self.metrics['total_transform_time_us'] += transform_time_us
        self.metrics['average_transform_time_us'] = (
            self.metrics['total_transform_time_us'] / self.metrics['transformations_performed']
        )

    def batch_distance_to_coordinates(self, distances: np.ndarray) -> List[Optional[Point3D]]:
        """
        Batch conversion of distances to coordinates for performance

        Args:
            distances: Array of distances along fiber

        Returns:
            List of 3D coordinates
        """
        start_time = time.time()

        try:
            results = []
            for distance in distances:
                point = self.distance_to_coordinates(float(distance))
                results.append(point)

            batch_time = (time.time() - start_time) * 1000
            avg_per_transform = batch_time / len(distances)

            logger.debug(f"Batch transform: {len(distances)} points in {batch_time:.2f}ms "
                        f"(avg: {avg_per_transform:.3f}ms per point)")

            return results

        except Exception as e:
            logger.error(f"Batch distance to coordinates failed: {e}")
            return [None] * len(distances)

    def get_spatial_stats(self) -> Dict[str, Any]:
        """
        Get spatial mapping statistics for constitutional compliance monitoring

        Returns:
            Dictionary with spatial statistics
        """
        return {
            'configuration': {
                'coordinate_system': self.mapping.coordinate_system.value,
                'fiber_length_m': self.mapping.fiber_length_m,
                'accuracy_target_m': self.mapping.accuracy_target_m,
                'num_segments': len(self.fiber_segments),
                'calibration_points': len(self.mapping.calibration_points)
            },
            'performance': {
                'transformations_performed': self.metrics['transformations_performed'],
                'average_transform_time_us': self.metrics['average_transform_time_us'],
                'accuracy_violations': self.metrics['accuracy_violations'],
                'accuracy_violation_rate': (
                    self.metrics['accuracy_violations'] / max(self.metrics['transformations_performed'], 1)
                ) * 100
            },
            'calibration': {
                'calibration_matrix': self.calibration_matrix.tolist(),
                'calibration_offset': self.calibration_offset.tolist()
            }
        }

    def validate_accuracy(self, test_points: List[Tuple[float, Point3D]]) -> Dict[str, float]:
        """
        Validate spatial mapping accuracy against test points
        Constitutional requirement: ±2.5m accuracy

        Args:
            test_points: List of (distance, expected_coordinates) test points

        Returns:
            Dictionary with accuracy statistics
        """
        errors = []

        for distance, expected_point in test_points:
            # Get mapped coordinates
            mapped_point = self.distance_to_coordinates(distance)

            if mapped_point is None:
                errors.append(float('inf'))
                continue

            # Calculate error distance
            error_distance = mapped_point.distance_to(expected_point)
            errors.append(error_distance)

            # Check constitutional compliance
            if error_distance > self.mapping.accuracy_target_m:
                logger.error(f"Accuracy violation at {distance}m: "
                           f"error {error_distance:.2f}m > {self.mapping.accuracy_target_m}m")

        # Calculate statistics
        valid_errors = [e for e in errors if e != float('inf')]

        if not valid_errors:
            return {
                'mean_error_m': float('inf'),
                'max_error_m': float('inf'),
                'std_error_m': 0.0,
                'compliance_rate': 0.0,
                'constitutional_violations': len(errors)
            }

        mean_error = np.mean(valid_errors)
        max_error = np.max(valid_errors)
        std_error = np.std(valid_errors)
        compliant_count = sum(1 for e in valid_errors if e <= self.mapping.accuracy_target_m)
        compliance_rate = (compliant_count / len(valid_errors)) * 100

        return {
            'mean_error_m': mean_error,
            'max_error_m': max_error,
            'std_error_m': std_error,
            'compliance_rate': compliance_rate,
            'constitutional_violations': len(errors) - compliant_count
        }

    def update_calibration(self, new_calibration_points: List[Tuple[float, Point3D]]):
        """
        Update calibration with new points

        Args:
            new_calibration_points: New calibration points (distance, coordinates)
        """
        self.mapping.calibration_points.extend(new_calibration_points)
        self._initialize_fiber_segments()
        self._compute_calibration_transform()

        logger.info(f"Updated calibration with {len(new_calibration_points)} new points")


class SpatialMappingFactory:
    """Factory for creating spatial mappings for different configurations"""

    @staticmethod
    def create_linear_mapping(fiber_length_m: float, accuracy_m: float = 2.5) -> SpatialMapper:
        """
        Create simple linear spatial mapping
        Constitutional compliance: ±2.5m accuracy

        Args:
            fiber_length_m: Total fiber length in meters
            accuracy_m: Target accuracy in meters

        Returns:
            Spatial mapper for linear configuration
        """
        mapping = SpatialMapping(
            reference_point=Point3D(x=0, y=0, z=0),
            coordinate_system=CoordinateSystem.FIBER_DISTANCE,
            fiber_length_m=fiber_length_m,
            accuracy_target_m=accuracy_m
        )

        return SpatialMapper(mapping)

    @staticmethod
    def create_geographic_mapping(
        fiber_length_m: float,
        start_coords: GeoPoint,
        end_coords: GeoPoint,
        accuracy_m: float = 2.5
    ) -> SpatialMapper:
        """
        Create geographic spatial mapping between two GPS points
        Constitutional compliance: ±2.5m accuracy

        Args:
            fiber_length_m: Total fiber length in meters
            start_coords: Starting GPS coordinates
            end_coords: Ending GPS coordinates
            accuracy_m: Target accuracy in meters

        Returns:
            Spatial mapper for geographic configuration
        """
        start_point = start_coords.to_cartesian()
        end_point = end_coords.to_cartesian()

        calibration_points = [
            (0.0, start_point),
            (fiber_length_m, end_point)
        ]

        mapping = SpatialMapping(
            reference_point=start_point,
            coordinate_system=CoordinateSystem.GEOGRAPHIC,
            fiber_length_m=fiber_length_m,
            accuracy_target_m=accuracy_m,
            calibration_points=calibration_points
        )

        return SpatialMapper(mapping)

    @staticmethod
    def create_circular_mapping(
        fiber_length_m: float,
        center: Point3D,
        radius_m: float,
        accuracy_m: float = 2.5
    ) -> SpatialMapper:
        """
        Create circular spatial mapping
        Constitutional compliance: ±2.5m accuracy

        Args:
            fiber_length_m: Total fiber length in meters
            center: Center point of circle
            radius_m: Radius of circular path in meters
            accuracy_m: Target accuracy in meters

        Returns:
            Spatial mapper for circular configuration
        """
        # Create calibration points around circle
        calibration_points = []
        num_points = 16  # Points around circle

        for i in range(num_points):
            distance = (i / (num_points - 1)) * fiber_length_m
            angle = (i / (num_points - 1)) * 2 * math.pi

            x = center.x + radius_m * math.cos(angle)
            y = center.y + radius_m * math.sin(angle)
            z = center.z

            point = Point3D(x=x, y=y, z=z)
            calibration_points.append((distance, point))

        mapping = SpatialMapping(
            reference_point=center,
            coordinate_system=CoordinateSystem.CARTESIAN,
            fiber_length_m=fiber_length_m,
            accuracy_target_m=accuracy_m,
            calibration_points=calibration_points
        )

        return SpatialMapper(mapping)


# Global spatial mapper instance
_spatial_mapper: Optional[SpatialMapper] = None


def get_spatial_mapper() -> Optional[SpatialMapper]:
    """Get global spatial mapper instance"""
    return _spatial_mapper


def set_spatial_mapper(mapper: SpatialMapper):
    """Set global spatial mapper instance"""
    global _spatial_mapper
    _spatial_mapper = mapper
    logger.info("Global spatial mapper updated")


def clear_spatial_mapper():
    """Clear global spatial mapper"""
    global _spatial_mapper
    _spatial_mapper = None
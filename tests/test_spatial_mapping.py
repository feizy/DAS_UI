"""
Test Spatial Mapping for DAS UI System
Constitutional compliance testing for ±2.5m accuracy requirement
"""

import sys
import time
from pathlib import Path

# Add src to Python path for direct test execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
import math
import numpy as np
from unittest.mock import Mock, patch

from das_ui.utils.spatial import (
    Point3D, GeoPoint, FiberSegment, SpatialMapping, CoordinateSystem,
    SpatialMapper, SpatialMappingFactory, get_spatial_mapper, set_spatial_mapper,
    clear_spatial_mapper
)


class TestPoint3D:
    """Test 3D point functionality"""

    def test_point3d_creation(self):
        """Test Point3D creation"""
        point = Point3D(x=1.0, y=2.0, z=3.0)

        assert point.x == 1.0
        assert point.y == 2.0
        assert point.z == 3.0

    def test_point3d_to_array(self):
        """Test Point3D to numpy array conversion"""
        point = Point3D(x=1.0, y=2.0, z=3.0)
        array = point.to_array()

        assert isinstance(array, np.ndarray)
        assert np.array_equal(array, np.array([1.0, 2.0, 3.0]))

    def test_point3d_from_array(self):
        """Test Point3D creation from numpy array"""
        array = np.array([1.0, 2.0, 3.0])
        point = Point3D.from_array(array)

        assert point.x == 1.0
        assert point.y == 2.0
        assert point.z == 3.0

    def test_point3d_distance_to(self):
        """Test distance calculation between points"""
        point1 = Point3D(x=0, y=0, z=0)
        point2 = Point3D(x=3, y=4, z=0)

        distance = point1.distance_to(point2)
        assert distance == 5.0  # 3-4-5 triangle

    def test_point3d_distance_3d(self):
        """Test 3D distance calculation"""
        point1 = Point3D(x=0, y=0, z=0)
        point2 = Point3D(x=1, y=1, z=1)

        distance = point1.distance_to(point2)
        expected = math.sqrt(3)  # sqrt(1^2 + 1^2 + 1^2)
        assert abs(distance - expected) < 1e-10


class TestGeoPoint:
    """Test geographic point functionality"""

    def test_geo_point_creation(self):
        """Test GeoPoint creation"""
        geo_point = GeoPoint(latitude=40.7128, longitude=-74.0060, elevation=10.0)

        assert geo_point.latitude == 40.7128
        assert geo_point.longitude == -74.0060
        assert geo_point.elevation == 10.0

    def test_geo_point_to_cartesian(self):
        """Test geographic to Cartesian conversion"""
        geo_point = GeoPoint(latitude=0, longitude=0, elevation=0)  # Equator, prime meridian
        cartesian = geo_point.to_cartesian()

        # Should be approximately at Earth radius
        expected_radius = 6371000  # Earth radius in meters
        assert abs(cartesian.x - expected_radius) < 1000  # Within 1km tolerance
        assert abs(cartesian.y) < 1000
        assert abs(cartesian.z) < 1000


class TestSpatialMapping:
    """Test spatial mapping configuration"""

    def test_spatial_mapping_creation(self):
        """Test spatial mapping creation"""
        reference = Point3D(x=0, y=0, z=0)
        mapping = SpatialMapping(
            reference_point=reference,
            coordinate_system=CoordinateSystem.CARTESIAN,
            fiber_length_m=10000,
            accuracy_target_m=2.5
        )

        assert mapping.reference_point == reference
        assert mapping.coordinate_system == CoordinateSystem.CARTESIAN
        assert mapping.fiber_length_m == 10000
        assert mapping.accuracy_target_m == 2.5
        assert mapping.calibration_points == []

    def test_spatial_mapping_with_calibration_points(self):
        """Test spatial mapping with calibration points"""
        reference = Point3D(x=0, y=0, z=0)
        calibration_points = [
            (0.0, Point3D(x=0, y=0, z=0)),
            (5000.0, Point3D(x=5000, y=0, z=0)),
            (10000.0, Point3D(x=10000, y=0, z=0))
        ]

        mapping = SpatialMapping(
            reference_point=reference,
            coordinate_system=CoordinateSystem.CARTESIAN,
            fiber_length_m=10000,
            calibration_points=calibration_points
        )

        assert len(mapping.calibration_points) == 3
        assert mapping.calibration_points[0][0] == 0.0
        assert mapping.calibration_points[2][0] == 10000.0


class TestSpatialMapper:
    """Test spatial mapper functionality"""

    @pytest.fixture
    def linear_mapper(self):
        """Create linear spatial mapper for testing"""
        mapping = SpatialMapping(
            reference_point=Point3D(x=0, y=0, z=0),
            coordinate_system=CoordinateSystem.FIBER_DISTANCE,
            fiber_length_m=1000,
            accuracy_target_m=2.5
        )
        return SpatialMapper(mapping)

    @pytest.fixture
    def calibrated_mapper(self):
        """Create calibrated spatial mapper for testing"""
        calibration_points = [
            (0.0, Point3D(x=0, y=0, z=0)),
            (500.0, Point3D(x=500, y=100, z=0)),
            (1000.0, Point3D(x=1000, y=200, z=50))
        ]

        mapping = SpatialMapping(
            reference_point=Point3D(x=0, y=0, z=0),
            coordinate_system=CoordinateSystem.CARTESIAN,
            fiber_length_m=1000,
            calibration_points=calibration_points
        )
        return SpatialMapper(mapping)

    def test_spatial_mapper_initialization(self, linear_mapper):
        """Test spatial mapper initialization"""
        assert linear_mapper.mapping.fiber_length_m == 1000
        assert linear_mapper.mapping.accuracy_target_m == 2.5
        assert len(linear_mapper.fiber_segments) > 0
        assert linear_mapper.metrics['transformations_performed'] == 0

    def test_distance_to_coordinates_linear(self, linear_mapper):
        """Test distance to coordinates conversion for linear mapping"""
        point = linear_mapper.distance_to_coordinates(250.0)

        assert point is not None
        assert point.x == 250.0  # Should be at x=250 for linear mapping
        assert point.y == 0.0
        assert point.z == 0.0

    def test_distance_to_coordinates_calibrated(self, calibrated_mapper):
        """Test distance to coordinates conversion for calibrated mapping"""
        point = calibrated_mapper.distance_to_coordinates(250.0)

        assert point is not None
        # Should be interpolated between (0,0,0) and (500,100,0)
        assert abs(point.x - 250) < 1e-6
        assert abs(point.y - 50) < 1e-6
        assert abs(point.z - 0) < 1e-6

    def test_distance_to_coordinates_out_of_range(self, linear_mapper):
        """Test distance conversion with out-of-range distance"""
        point = linear_mapper.distance_to_coordinates(2000.0)  # Beyond fiber length

        assert point is None

    def test_coordinates_to_distance_linear(self, linear_mapper):
        """Test coordinates to distance conversion for linear mapping"""
        point = Point3D(x=750.0, y=0.0, z=0.0)
        distance = linear_mapper.coordinates_to_distance(point)

        assert distance == 750.0

    def test_coordinates_to_distance_calibrated(self, calibrated_mapper):
        """Test coordinates to distance conversion for calibrated mapping"""
        # Point on the calibrated fiber path
        point = Point3D(x=750, y=150, z=25)
        distance = calibrated_mapper.coordinates_to_distance(point)

        assert distance is not None
        assert abs(distance - 750) < 5.0  # Within reasonable tolerance

    def test_coordinates_to_distance_off_fiber(self, linear_mapper):
        """Test coordinates conversion for point not on fiber"""
        point = Point3D(x=100, y=1000, z=0)  # Far from fiber
        distance = linear_mapper.coordinates_to_distance(point)

        # Should still return closest distance on fiber
        assert distance is not None

    def test_batch_distance_to_coordinates(self, linear_mapper):
        """Test batch conversion of distances to coordinates"""
        distances = np.array([0, 250, 500, 750, 1000])
        points = linear_mapper.batch_distance_to_coordinates(distances)

        assert len(points) == 5
        assert all(p is not None for p in points)

        # Check specific points
        assert points[0].x == 0.0
        assert points[2].x == 500.0
        assert points[4].x == 1000.0

    def test_constitutional_accuracy_compliance(self, linear_mapper):
        """Test constitutional accuracy compliance (±2.5m)"""
        # Test known calibration points
        test_points = [
            (0.0, Point3D(x=0, y=0, z=0)),
            (500.0, Point3D(x=500, y=0, z=0)),
            (1000.0, Point3D(x=1000, y=0, z=0))
        ]

        stats = linear_mapper.validate_accuracy(test_points)

        assert stats['mean_error_m'] <= linear_mapper.mapping.accuracy_target_m
        assert stats['max_error_m'] <= linear_mapper.mapping.accuracy_target_m
        assert stats['compliance_rate'] == 100.0
        assert stats['constitutional_violations'] == 0

    def test_accuracy_violation_detection(self, linear_mapper):
        """Test detection of accuracy violations"""
        # Create test points with intentional errors
        test_points = [
            (0.0, Point3D(x=0, y=0, z=0)),
            (500.0, Point3D(x=510, y=0, z=0)),  # 10m error
            (1000.0, Point3D(x=1000, y=0, z=0))
        ]

        stats = linear_mapper.validate_accuracy(test_points)

        assert stats['max_error_m'] > linear_mapper.mapping.accuracy_target_m
        assert stats['compliance_rate'] < 100.0
        assert stats['constitutional_violations'] > 0

    def test_performance_metrics(self, linear_mapper):
        """Test performance metrics tracking"""
        # Perform some transformations
        for i in range(10):
            linear_mapper.distance_to_coordinates(float(i * 100))

        stats = linear_mapper.get_spatial_stats()

        assert stats['performance']['transformations_performed'] == 10
        assert stats['performance']['average_transform_time_us'] > 0
        assert 'configuration' in stats
        assert 'calibration' in stats

    def test_update_calibration(self, linear_mapper):
        """Test updating calibration with new points"""
        initial_segments = len(linear_mapper.fiber_segments)

        # Add new calibration points
        new_points = [
            (250.0, Point3D(x=250, y=50, z=0)),
            (750.0, Point3D(x=750, y=150, z=0))
        ]

        linear_mapper.update_calibration(new_points)

        # Should have more segments now
        assert len(linear_mapper.fiber_segments) > initial_segments
        assert len(linear_mapper.mapping.calibration_points) == 2

    def test_transformation_performance_compliance(self, linear_mapper):
        """Test transformation performance constitutional compliance"""
        # Multiple transformations to check performance
        start_time = time.time()

        for i in range(100):
            point = linear_mapper.distance_to_coordinates(float(i * 10))
            assert point is not None

        total_time = (time.time() - start_time) * 1000  # milliseconds
        avg_time = total_time / 100

        # Constitutional compliance: should be under 100ms total, averaging under 1ms each
        assert total_time < 100
        assert avg_time < 1.0


class TestSpatialMappingFactory:
    """Test spatial mapping factory"""

    def test_create_linear_mapping(self):
        """Test creating linear spatial mapping"""
        mapper = SpatialMappingFactory.create_linear_mapping(fiber_length_m=5000)

        assert mapper.mapping.fiber_length_m == 5000
        assert mapper.mapping.coordinate_system == CoordinateSystem.FIBER_DISTANCE
        assert len(mapper.fiber_segments) > 0

        # Test mapping
        point = mapper.distance_to_coordinates(2500)
        assert point is not None
        assert point.x == 2500

    def test_create_geographic_mapping(self):
        """Test creating geographic spatial mapping"""
        start_coords = GeoPoint(latitude=40.7128, longitude=-74.0060, elevation=0)
        end_coords = GeoPoint(latitude=40.7580, longitude=-73.9855, elevation=0)

        mapper = SpatialMappingFactory.create_geographic_mapping(
            fiber_length_m=1000,
            start_coords=start_coords,
            end_coords=end_coords
        )

        assert mapper.mapping.fiber_length_m == 1000
        assert mapper.mapping.coordinate_system == CoordinateSystem.GEOGRAPHIC
        assert len(mapper.mapping.calibration_points) == 2

    def test_create_circular_mapping(self):
        """Test creating circular spatial mapping"""
        center = Point3D(x=0, y=0, z=0)
        radius = 1000

        mapper = SpatialMappingFactory.create_circular_mapping(
            fiber_length_m=6283,  # 2π * 1000
            center=center,
            radius_m=radius
        )

        assert mapper.mapping.fiber_length_m == 6283
        assert len(mapper.mapping.calibration_points) == 16

        # Test that points are approximately on circle
        quarter_point = mapper.distance_to_coordinates(1570.75)  # 1/4 of circle
        assert quarter_point is not None
        assert abs(quarter_point.x - 1000) < 10  # Within tolerance
        assert abs(quarter_point.y) < 10

    def test_custom_accuracy_target(self):
        """Test creating mapping with custom accuracy target"""
        mapper = SpatialMappingFactory.create_linear_mapping(
            fiber_length_m=1000,
            accuracy_m=1.0
        )

        assert mapper.mapping.accuracy_target_m == 1.0


class TestGlobalSpatialMapper:
    """Test global spatial mapper management"""

    def test_set_and_get_spatial_mapper(self):
        """Test setting and getting global spatial mapper"""
        clear_spatial_mapper()

        mapping = SpatialMapping(
            reference_point=Point3D(x=0, y=0, z=0),
            coordinate_system=CoordinateSystem.CARTESIAN,
            fiber_length_m=1000
        )
        mapper = SpatialMapper(mapping)

        set_spatial_mapper(mapper)
        retrieved_mapper = get_spatial_mapper()

        assert retrieved_mapper is mapper

    def test_clear_spatial_mapper(self):
        """Test clearing global spatial mapper"""
        mapping = SpatialMapping(
            reference_point=Point3D(x=0, y=0, z=0),
            coordinate_system=CoordinateSystem.CARTESIAN,
            fiber_length_m=1000
        )
        mapper = SpatialMapper(mapping)

        set_spatial_mapper(mapper)
        assert get_spatial_mapper() is mapper

        clear_spatial_mapper()
        assert get_spatial_mapper() is None


class TestIntegration:
    """Integration tests for spatial mapping"""

    def test_end_to_end_spatial_workflow(self):
        """Test complete spatial mapping workflow"""
        # Create realistic fiber deployment scenario
        start_coords = GeoPoint(latitude=40.7128, longitude=-74.0060, elevation=10)
        end_coords = GeoPoint(latitude=40.7580, longitude=-73.9855, elevation=15)

        mapper = SpatialMappingFactory.create_geographic_mapping(
            fiber_length_m=10000,  # 10km fiber
            start_coords=start_coords,
            end_coords=end_coords,
            accuracy_m=2.5
        )

        # Test various points along fiber
        test_distances = [0, 2500, 5000, 7500, 10000]
        points = []

        for distance in test_distances:
            point = mapper.distance_to_coordinates(distance)
            assert point is not None
            points.append(point)

        # Verify points are reasonable
        assert len(points) == 5
        assert points[0].distance_to(points[1]) > 0  # Points should be different

        # Test reverse mapping
        for i, distance in enumerate(test_distances):
            computed_distance = mapper.coordinates_to_distance(points[i])
            assert computed_distance is not None
            assert abs(computed_distance - distance) < 5.0  # Within tolerance

        # Validate constitutional compliance
        test_points = list(zip(test_distances, points))
        stats = mapper.validate_accuracy(test_points)

        assert stats['compliance_rate'] >= 95.0  # At least 95% compliant
        assert stats['mean_error_m'] <= 2.5  # Within constitutional requirement

    def test_high_performance_batch_operations(self):
        """Test high-performance batch operations"""
        mapper = SpatialMappingFactory.create_linear_mapping(fiber_length_m=50000)

        # Large batch operation
        distances = np.random.uniform(0, 50000, 1000)

        start_time = time.time()
        points = mapper.batch_distance_to_coordinates(distances)
        batch_time = (time.time() - start_time) * 1000

        assert len(points) == 1000
        assert batch_time < 1000  # Should complete within 1 second
        assert all(p is not None for p in points)

        # Check performance metrics
        stats = mapper.get_spatial_stats()
        assert stats['performance']['transformations_performed'] >= 1000
        assert stats['performance']['average_transform_time_us'] < 100  # < 100μs average

    def test_accuracy_validation_with_calibrated_mapping(self):
        """Test accuracy validation with complex calibrated mapping"""
        # Create a more complex fiber path
        calibration_points = [
            (0, Point3D(x=0, y=0, z=0)),
            (1000, Point3D(x=1000, y=100, z=10)),
            (2000, Point3D(x=2000, y=200, z=20)),
            (3000, Point3D(x=3000, y=100, z=30)),
            (4000, Point3D(x=4000, y=0, z=40)),
            (5000, Point3D(x=5000, y=-100, z=50))
        ]

        mapping = SpatialMapping(
            reference_point=Point3D(x=0, y=0, z=0),
            coordinate_system=CoordinateSystem.CARTESIAN,
            fiber_length_m=5000,
            calibration_points=calibration_points
        )
        mapper = SpatialMapper(mapping)

        # Validate against known points
        stats = mapper.validate_accuracy(calibration_points)

        assert stats['mean_error_m'] < 1.0  # Should be very accurate for calibration points
        assert stats['compliance_rate'] == 100.0
        assert stats['constitutional_violations'] == 0

        # Test intermediate points
        intermediate_points = [
            (500, mapper.distance_to_coordinates(500)),
            (1500, mapper.distance_to_coordinates(1500)),
            (2500, mapper.distance_to_coordinates(2500)),
            (3500, mapper.distance_to_coordinates(3500)),
            (4500, mapper.distance_to_coordinates(4500))
        ]

        # Remove None values for validation
        valid_points = [(dist, point) for dist, point in intermediate_points if point is not None]

        if valid_points:
            intermediate_stats = mapper.validate_accuracy(valid_points)
            # Should still maintain constitutional compliance
            assert intermediate_stats['mean_error_m'] <= 2.5


if __name__ == "__main__":
    pytest.main([__file__])
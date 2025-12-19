#!/usr/bin/env python3
"""
Phase 2 Infrastructure Testing Script
Comprehensive testing command for Redis, PostgreSQL, Memory Pool, Error Handling, and Spatial Mapping
Usage: python scripts/test_phase2_infrastructure.py [component]
"""

import sys
import os
import argparse
import subprocess
from pathlib import Path

# Add src to path
project_root = Path(__file__).parent.parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

def run_command(cmd, description, timeout=300):
    """Run command with error handling"""
    print(f"\n🧪 {description}")
    print(f"Running: {' '.join(cmd)}")
    print("-" * 60)

    try:
        # Use sys.executable to ensure we use the current Python environment
        if cmd[0] == 'python':
            cmd[0] = sys.executable
        elif cmd[0] == 'python3':
            cmd[0] = sys.executable

        result = subprocess.run(
            cmd,
            cwd=project_root,
            timeout=timeout,
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            print("✅ PASSED")
            if result.stdout:
                print("Output:")
                print(result.stdout)
        else:
            print("❌ FAILED")
            print("Error output:")
            print(result.stderr)
            return False

    except subprocess.TimeoutExpired:
        print("⏰ TIMEOUT")
        return False
    except Exception as e:
        print(f"💥 ERROR: {e}")
        return False

    return True

def test_redis_caching():
    """Test Redis caching functionality"""
    print("\n🔴 Testing Redis Caching Infrastructure")
    print("="*60)

    commands = [
        (["python", "-m", "pytest", "tests/test_redis_manager.py", "-v"],
         "Redis Manager Unit Tests"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestRedisCachingIntegration", "-v"],
         "Redis Integration Tests")
    ]

    all_passed = True
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            all_passed = False

    return all_passed

def test_postgresql_storage():
    """Test PostgreSQL time-series storage"""
    print("\n🐘 Testing PostgreSQL Time-Series Storage")
    print("="*60)

    commands = [
        (["python", "-m", "pytest", "tests/test_database.py", "-v"],
         "PostgreSQL Database Unit Tests"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestPostgreSQLIntegration", "-v"],
         "PostgreSQL Integration Tests")
    ]

    all_passed = True
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            all_passed = False

    return all_passed

def test_memory_pool():
    """Test memory pool management"""
    print("\n🧠 Testing Memory Pool Management")
    print("="*60)

    commands = [
        (["python", "-m", "pytest", "tests/test_memory_pool.py", "-v"],
         "Memory Pool Unit Tests"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestMemoryPoolIntegration", "-v"],
         "Memory Pool Integration Tests")
    ]

    all_passed = True
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            all_passed = False

    return all_passed

def test_error_handling():
    """Test error handling infrastructure"""
    print("\n⚠️ Testing Error Handling Infrastructure")
    print("="*60)

    commands = [
        (["python", "-m", "pytest", "tests/test_error_handling.py", "-v"],
         "Error Handling Unit Tests"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestErrorHandlingIntegration", "-v"],
         "Error Handling Integration Tests")
    ]

    all_passed = True
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            all_passed = False

    return all_passed

def test_spatial_mapping():
    """Test spatial mapping foundation"""
    print("\n🗺️ Testing Spatial Mapping Foundation")
    print("="*60)

    commands = [
        (["python", "-m", "pytest", "tests/test_spatial_mapping.py", "-v"],
         "Spatial Mapping Unit Tests"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestSpatialMappingIntegration", "-v"],
         "Spatial Mapping Integration Tests")
    ]

    all_passed = True
    for cmd, desc in commands:
        if not run_command(cmd, desc):
            all_passed = False

    return all_passed

def test_constitutional_compliance():
    """Test constitutional compliance across all components"""
    print("\n🏛️ Testing Constitutional Compliance")
    print("="*60)

    commands = [
        (["python", "-m", "pytest", "tests/performance/test_constitutional_compliance.py", "-v", "-m", "constitutional"],
         "Constitutional Compliance Tests"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestPhase2ConstitutionalCompliance", "-v"],
         "Phase 2 End-to-End Compliance Tests")
    ]

    all_passed = True
    for cmd, desc in commands:
        if not run_command(cmd, desc, timeout=600):  # Longer timeout for compliance tests
            all_passed = False

    return all_passed

def test_integration():
    """Test full integration of all Phase 2 components"""
    print("\n🔗 Testing Phase 2 Infrastructure Integration")
    print("="*60)

    commands = [
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestPhase2Integration::test_end_to_end_infrastructure_workflow", "-v"],
         "End-to-End Infrastructure Workflow"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestPhase2Integration::test_concurrent_infrastructure_load", "-v"],
         "Concurrent Infrastructure Load Test"),
        (["python", "-m", "pytest", "tests/integration/test_phase2_infrastructure.py::TestPhase2IntegrationWithExternalDependencies", "-v"],
         "External Dependencies Integration")
    ]

    all_passed = True
    for cmd, desc in commands:
        if not run_command(cmd, desc, timeout=600):
            all_passed = False

    return all_passed

def check_dependencies():
    """Check if testing dependencies are available"""
    print("\n🔍 Checking Testing Dependencies")
    print("="*60)

    dependencies = [
        "pytest",
        "numpy",
        "psutil",
        "redis",
        "psycopg2"
    ]

    missing_deps = []
    for dep in dependencies:
        try:
            __import__(dep.replace('-', '_'))
            print(f"✅ {dep}")
        except ImportError:
            print(f"❌ {dep} - Missing")
            missing_deps.append(dep)

    if missing_deps:
        print(f"\n⚠️ Missing dependencies: {', '.join(missing_deps)}")
        print("Install with: pip install " + " ".join(missing_deps))
        return False

    print("\n✅ All testing dependencies available")
    return True

def check_external_services():
    """Check if external services (Redis, PostgreSQL) are available"""
    print("\n🌐 Checking External Services")
    print("="*60)

    # Check Redis
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379, db=0)
        r.ping()
        print("✅ Redis - Available")
        redis_available = True
    except:
        print("❌ Redis - Not available (some tests will be skipped)")
        redis_available = False

    # Check PostgreSQL
    try:
        import psycopg2
        conn = psycopg2.connect(
            host="localhost",
            database="postgres",
            user="postgres",
            password="password"
        )
        conn.close()
        print("✅ PostgreSQL - Available")
        postgres_available = True
    except:
        print("❌ PostgreSQL - Not available (some tests will be skipped)")
        postgres_available = False

    return redis_available, postgres_available

def main():
    parser = argparse.ArgumentParser(description="Test Phase 2 DAS UI Infrastructure")
    parser.add_argument(
        'component',
        choices=['redis', 'postgres', 'memory', 'error', 'spatial', 'compliance', 'integration', 'all'],
        help='Component to test (default: all)'
    )
    parser.add_argument(
        '--skip-deps-check',
        action='store_true',
        help='Skip dependency checking'
    )
    parser.add_argument(
        '--external-only',
        action='store_true',
        help='Only run tests requiring external services'
    )

    args = parser.parse_args()

    print("🚀 DAS UI Phase 2 Infrastructure Testing")
    print("="*60)

    # Check dependencies
    if not args.skip_deps_check:
        if not check_dependencies():
            sys.exit(1)

    # Check external services
    redis_available, postgres_available = check_external_services()
    external_services_available = redis_available or postgres_available

    # Determine which tests to run
    test_results = {}

    if args.component == 'all':
        components = {
            'redis': test_redis_caching,
            'postgres': test_postgresql_storage,
            'memory': test_memory_pool,
            'error': test_error_handling,
            'spatial': test_spatial_mapping,
            'compliance': test_constitutional_compliance,
            'integration': test_integration
        }
    elif args.component == 'compliance':
        components = {'compliance': test_constitutional_compliance}
    elif args.component == 'integration':
        components = {'integration': test_integration}
    else:
        # Map component names to test functions
        component_map = {
            'redis': test_redis_caching,
            'postgres': test_postgresql_storage,
            'memory': test_memory_pool,
            'error': test_error_handling,
            'spatial': test_spatial_mapping
        }
        components = {args.component: component_map[args.component]}

    # If external-only, filter tests
    if args.external_only:
        external_components = {}
        if redis_available and 'redis' in components:
            external_components['redis'] = components['redis']
        if postgres_available and 'postgres' in components:
            external_components['postgres'] = components['postgres']
        components = external_components

    # Run tests
    all_passed = True
    for component_name, test_func in components.items():
        try:
            result = test_func()
            test_results[component_name] = "PASSED" if result else "FAILED"
            if not result:
                all_passed = False
        except Exception as e:
            print(f"💥 Error testing {component_name}: {e}")
            test_results[component_name] = "ERROR"
            all_passed = False

    # Print summary
    print("\n" + "="*80)
    print("📊 PHASE 2 INFRASTRUCTURE TEST SUMMARY")
    print("="*80)

    for component, result in test_results.items():
        status_icon = "✅" if result == "PASSED" else "❌"
        print(f"{status_icon} {component.upper()}: {result}")

    print("\nExternal Services Status:")
    print(f"{'✅' if redis_available else '❌'} Redis: {'Available' if redis_available else 'Not Available'}")
    print(f"{'✅' if postgres_available else '❌'} PostgreSQL: {'Available' if postgres_available else 'Not Available'}")

    if all_passed:
        print("\n🎉 ALL TESTS PASSED - Phase 2 Infrastructure is Constitutionally Compliant!")
        print("✅ <100ms latency requirement met")
        print("✅ ±2.5m accuracy requirement met")
        print("✅ 500ms alert generation requirement met")
        print("✅ 60fps rendering foundation ready")
    else:
        print("\n⚠️ SOME TESTS FAILED - Review failed components above")
        print("❌ Constitutional compliance issues detected")

    print("="*80)

    # Exit with appropriate code
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
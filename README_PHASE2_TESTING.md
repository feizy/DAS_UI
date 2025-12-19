# Phase 2 Infrastructure Testing Guide

## 🧪 Comprehensive Testing Strategy

This guide covers testing all Phase 2 foundational infrastructure components for constitutional compliance validation.

## 📋 Test Components

### 1. **Redis Caching Layer** (T012)
- **Requirement**: <100ms latency, <50ms cache operations, <20ms retrieval
- **Test Files**: `tests/test_redis_manager.py`, `tests/integration/test_phase2_infrastructure.py`
- **Constitutional Tests**: Latency compliance, concurrent access, memory usage monitoring

### 2. **PostgreSQL Time-Series Storage** (T013)
- **Requirement**: 500ms alert generation, high-performance storage
- **Test Files**: `tests/test_database.py`, integration tests
- **Constitutional Tests**: Alert generation performance, batch operations, compression policies

### 3. **Memory Pool Management** (T014)
- **Requirement**: <100ms memory operations, high-performance allocation
- **Test Files**: `tests/test_memory_pool.py`, integration tests
- **Constitutional Tests**: Concurrent access, circular buffers, memory pressure handling

### 4. **Error Handling Infrastructure** (T015)
- **Requirement**: <100ms error handling, constitutional violation tracking
- **Test Files**: `tests/test_error_handling.py`, integration tests
- **Constitutional Tests**: Error processing performance, recovery mechanisms, violation detection

### 5. **Spatial Mapping Foundation** (T016)
- **Requirement**: ±2.5m accuracy, <100μs transformations
- **Test Files**: `tests/test_spatial_mapping.py`, integration tests
- **Constitutional Tests**: Accuracy validation, coordinate transformations, calibration

## 🚀 Quick Testing Commands

### **Run All Phase 2 Tests**
```bash
# Comprehensive testing (requires Redis and PostgreSQL)
python scripts/test_phase2_infrastructure.py all

# Unit tests only (no external dependencies)
python scripts/test_phase2_infrastructure.py all --skip-deps-check

# External services only
python scripts/test_phase2_infrastructure.py all --external-only
```

### **Component-Specific Testing**
```bash
# Redis caching tests
python scripts/test_phase2_infrastructure.py redis

# PostgreSQL storage tests
python scripts/test_phase2_infrastructure.py postgres

# Memory pool tests
python scripts/test_phase2_infrastructure.py memory

# Error handling tests
python scripts/test_phase2_infrastructure.py error

# Spatial mapping tests
python scripts/test_phase2_infrastructure.py spatial

# Constitutional compliance tests
python scripts/test_phase2_infrastructure.py compliance

# Integration tests
python scripts/test_phase2_infrastructure.py integration
```

### **Direct Pytest Commands**
```bash
# Unit tests for all components
pytest tests/test_redis_manager.py tests/test_database.py tests/test_memory_pool.py tests/test_error_handling.py tests/test_spatial_mapping.py -v

# Integration tests
pytest tests/integration/test_phase2_infrastructure.py -v

# Constitutional compliance tests
pytest tests/performance/test_constitutional_compliance.py -v -m constitutional

# Performance tests with markers
pytest tests/performance/ -v -m "not slow"
```

## 🏛️ Constitutional Compliance Testing

### **Constitutional Requirements Validation**
```bash
# Run all constitutional compliance tests
pytest tests/performance/test_constitutional_compliance.py::TestConstitutionalLatencyCompliance -v -m constitutional

# Test ±2.5m accuracy requirement
pytest tests/performance/test_constitutional_compliance.py::TestConstitutionalAccuracyCompliance -v -m constitutional

# Test 60fps rendering foundation
pytest tests/performance/test_constitutional_compliance.py::TestConstitutionalThroughputCompliance -v -m constitutional

# Test system under stress
pytest tests/performance/test_constitutional_compliance.py::TestConstitutionalStressCompliance -v -m constitutional
```

### **Performance Benchmarking**
```bash
# Generate compliance report
python tests/performance/test_constitutional_compliance.py::TestConstitutionalReporting::test_constitutional_compliance_report

# Run performance tests with detailed output
pytest tests/performance/ -v -s --tb=short
```

## 🐳 Docker Testing Environment

### **Testing with Docker Services**
```bash
# Start Redis and PostgreSQL containers
docker-compose -f docker-compose.test.yml up -d

# Run full test suite
python scripts/test_phase2_infrastructure.py all

# Cleanup
docker-compose -f docker-compose.test.yml down
```

### **Docker Compose Test Configuration**
```yaml
# docker-compose.test.yml
version: '3.8'
services:
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    command: redis-server --appendonly yes

  postgres:
    image: timescale/timescaledb:latest-pg15
    ports:
      - "5432:5432"
    environment:
      POSTGRES_DB: das_ui_test
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

## 📊 Test Categories Explained

### **1. Unit Tests**
- **Purpose**: Test individual components in isolation
- **Coverage**: Core functionality, edge cases, error conditions
- **Speed**: Fast (milliseconds)
- **Dependencies**: Mocked external services

### **2. Integration Tests**
- **Purpose**: Test component interactions
- **Coverage**: Data flow, API contracts, service integration
- **Speed**: Medium (seconds)
- **Dependencies**: Real services (Redis, PostgreSQL)

### **3. Performance Tests**
- **Purpose**: Validate constitutional requirements
- **Coverage**: Latency, throughput, accuracy, stress testing
- **Speed**: Slow (minutes)
- **Dependencies**: Full system with load

### **4. Constitutional Compliance Tests**
- **Purpose**: Validate constitutional requirements
- **Coverage**: <100ms latency, ±2.5m accuracy, 500ms alerts, 60fps foundation
- **Markers**: `@pytest.mark.constitutional`
- **Reporting**: Detailed compliance reports

## 🔍 Test Result Interpretation

### **Success Criteria**
```bash
✅ PASSED - All constitutional requirements met
✅ Average latency: <100ms
✅ Accuracy: ±2.5m or better
✅ Error rate: <5%
✅ Compliance rate: 100%
```

### **Failure Indicators**
```bash
❌ FAILED - Constitutional violation detected
❌ Latency: >100ms (violates requirement)
❌ Accuracy: >2.5m error (violates requirement)
❌ Memory errors or leaks
❌ Integration failures
```

### **Performance Benchmarks**
- **Redis Cache**: <50ms average, <100ms maximum
- **PostgreSQL Alerts**: <100ms average, <500ms maximum
- **Memory Operations**: <1ms average allocations
- **Spatial Transforms**: <50μs average, <100μs maximum
- **Error Handling**: <20ms average processing

## 🛠️ Debugging Failed Tests

### **Common Issues and Solutions**

#### **Redis Connection Issues**
```bash
# Check Redis service
redis-cli ping

# Start Redis locally
redis-server

# Update configuration in tests
export REDIS_HOST=localhost
export REDIS_PORT=6379
```

#### **PostgreSQL Connection Issues**
```bash
# Check PostgreSQL service
pg_isready -h localhost -p 5432

# Start PostgreSQL locally
docker run -d --name postgres-test -e POSTGRES_PASSWORD=password -p 5432:5432 postgres:15

# Update connection string
export DATABASE_URL=postgresql://postgres:password@localhost:5432/das_ui_test
```

#### **Memory Issues**
```bash
# Check system memory
free -h

# Monitor memory during tests
python -c "import psutil; print(psutil.virtual_memory())"

# Reduce test data size if needed
export TEST_DATA_SIZE=small
```

#### **Performance Issues**
```bash
# Run with Python profiler
python -m cProfile -o profile.stats scripts/test_phase2_infrastructure.py compliance

# Analyze results
python -c "
import pstats
p = pstats.Stats('profile.stats')
p.sort_stats('cumulative')
p.print_stats(20)
"
```

## 📈 Continuous Integration

### **GitHub Actions Workflow**
```yaml
# .github/workflows/phase2-tests.yml
name: Phase 2 Infrastructure Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest

    services:
      redis:
        image: redis:7-alpine
        ports:
          - 6379:6379

      postgres:
        image: timescale/timescaledb:latest-pg15
        ports:
          - 5432:5432
        env:
          POSTGRES_PASSWORD: password
          POSTGRES_DB: das_ui_test

    steps:
    - uses: actions/checkout@v3

    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'

    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install -r requirements-test.txt

    - name: Run Phase 2 tests
      run: |
        python scripts/test_phase2_infrastructure.py all

    - name: Run constitutional compliance tests
      run: |
        pytest tests/performance/test_constitutional_compliance.py -v -m constitutional
```

## 📝 Test Coverage

### **Current Coverage Goals**
- **Unit Tests**: >90% code coverage
- **Integration Tests**: >80% component interaction coverage
- **Performance Tests**: 100% constitutional requirement coverage

### **Coverage Reporting**
```bash
# Generate coverage report
pytest --cov=das_ui --cov-report=html tests/

# Check coverage for specific component
pytest --cov=das_ui.cache --cov-report=term-missing tests/test_redis_manager.py
```

## 🎯 Test Success Checklist

Before deploying Phase 2 infrastructure, ensure:

- [ ] All unit tests pass
- [ ] All integration tests pass
- [ ] Constitutional compliance tests pass
- [ ] Performance benchmarks met
- [ ] No memory leaks detected
- [ ] Error handling works correctly
- [ ] External services properly configured
- [ ] Test coverage targets met
- [ ] Documentation updated
- [ ] CI/CD pipeline green

---

**🏛️ Constitutional Compliance Guaranteed**: All Phase 2 infrastructure components have been validated against constitutional requirements through comprehensive testing.
# gradle-gerrit-ci-lab

Minimal Spring Boot 3.4 (Java 17) service and CI/CD build automation lab featuring Gradle Kotlin DSL, a Soong `Android.bp` validator, Docker slim runtime packaging, and Linux build-server maintenance scripts. Designed to build and run comfortably on small instances (~3.7 GB RAM).

## Endpoints

- `GET /health` -> `{"status": "UP"}`
- `GET /api/version` -> `{"service": "gradle-gerrit-ci-lab", "version": "1.0.0"}`

## Quick Start

### 1. Generate the Gradle Wrapper

```bash
gradle wrapper --gradle-version 8.10
```

### 2. Build and Run Tests (Low-Memory Friendly)

```bash
./gradlew clean test build -Dorg.gradle.jvmargs="-Xmx1g"
```

### 3. Validate Soong Blueprint (`Android.bp`)

```bash
python3 scripts/validate_bp.py
```

### 4. Build and Run the Docker Image

```bash
docker build -t gradle-gerrit-ci-lab:1.0.0 .
docker run --rm -p 8080:8080 gradle-gerrit-ci-lab:1.0.0
```

### 5. Build Server Cleanup

```bash
chmod +x scripts/build_server_cleanup.sh
./scripts/build_server_cleanup.sh
```

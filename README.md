# DockerKubernetes

DockerKubernetes is a backend authentication project built with **Python, FastAPI, Redis, and MongoDB**, designed to explore modern containerization and orchestration practices.

The application implements an OTP-based authentication workflow, using Redis for temporary OTP storage and expiration management, while MongoDB handles persistent user data. JWT is used for secure authentication after successful OTP verification.

The project uses Docker and Docker Compose to containerize the application and its supporting services, providing a consistent development and deployment environment.

The next phase focuses on introducing **Kubernetes** to manage application deployments, service discovery, configuration, scaling, and container orchestration.

## Tech Stack

- **Python** – Backend programming language
- **FastAPI** – REST API framework
- **Redis** – Temporary OTP storage and expiration
- **MongoDB** – Persistent user data storage
- **JWT** – Token-based authentication
- **Docker** – Application containerization
- **Docker Compose** – Multi-container management
- **Kubernetes** – Planned container orchestration

## Project Goals

- Implement secure OTP-based authentication.
- Understand Redis in real-world authentication workflows.
- Containerize backend applications and supporting services.
- Learn multi-container communication using Docker Compose.
- Explore Kubernetes deployments, services, secrets, and scaling.

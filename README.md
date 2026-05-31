# Axon — AI Operations Gateway

Axon is the intelligent operations layer between your application and AI providers.
It guarantees output quality, eliminates budget waste, enforces compliance,
and pays for itself within the first week.

## Table of Contents
- [Overview](#overview)
- [Architecture](#architecture)
- [Getting Started](#getting-started)
- [Components](#components)
- [Development](#development)
- [License](#license)

## Overview

Axon sits between your application and any AI provider (OpenAI, Anthropic, Google Gemini, Mistral, etc.)
and processes every call through a pipeline of optimizations:
1. PII Sentinel — detect and anonymize sensitive data
2. Prompt DNA Cache — semantic similarity check against cache
3. Quality Router — select optimal model for this query
4. Provider Call — execute with retry + fallback logic
5. Quality Scorer — evaluate output against quality baseline
6. PII Re-injection — restore anonymized values in response
7. Cost Logger — tag by feature, team, project

## Architecture

### Technology Stack
- **API Gateway**: Node.js + Fastify (Highest throughput, lowest latency)
- **ML Router**: Python + FastAPI (ML ecosystem, model inference)
- **Semantic Cache**: Redis + pgvector (Fast lookup, vector similarity)
- **Primary Database**: PostgreSQL (Supabase) (Usage logs, billing, config)
- **Queue / Workers**: BullMQ (Background scoring, optimization jobs)
- **Dashboard Frontend**: Next.js 14 + Tailwind (Fast, SEO-friendly, modern DX)
- **Auth**: Clerk (Team management, SSO support)
- **Billing**: Stripe (Metered usage billing)
- **Deployment - Gateway**: Fly.io (global edge) (Low-latency worldwide)
- **Deployment - Dashboard**: Vercel (Fast frontend delivery)
- **Observability**: OpenTelemetry + Grafana (Internal monitoring)
- **CI/CD**: GitHub Actions (Automated testing + deploy)

## Getting Started

### Prerequisites
- Node.js (v18+)
- Python (v3.10+)
- Docker and Docker Compose
- Redis (for caching)
- PostgreSQL (for storage)

### Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd axon
   ```

2. Install Node.js dependencies for the gateway:
   ```bash
   cd gateway
   npm install
   ```

3. Install Python dependencies for the router:
   ```bash
   cd ../router
   pip install -r requirements.txt
   ```

4. Set up environment variables:
   Copy `.env.example` to `.env` and fill in the required values.

5. Start the services:
   ```bash
   docker-compose up -d
   ```

## Components

### Gateway (`/gateway`)
The OpenAI-compatible API gateway built with Node.js and Fastify.

### Router (`/router`)
The Python service responsible for model selection, quality scoring, and fallback logic.

### Cache (`/cache`)
Redis instance with pgvector for semantic caching.

### Dashboard (`/dashboard`)
Next.js application for monitoring, configuration, and analytics.

### Config (`/config`)
Centralized configuration management.

## Development

### Running Tests
- Gateway tests: `npm test` (in `/gateway`)
- Router tests: `pytest` (in `/router`)

### Linting
- Gateway: `npm run lint`
- Router: `flake8`

### Docker Compose
The `docker-compose.yml` file sets up:
- Redis (for caching)
- PostgreSQL (primary database)
- Optional: Local AI providers for testing

## License

This project is licensed under the MIT License.
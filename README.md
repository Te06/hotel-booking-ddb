
# Distributed Database Query Engine Service for Hotel Booking

## Project Overview

A peer-to-peer distributed database query engine for hotel booking data,
implemented using Python and Oracle Database.

The system supports distributed query decomposition, localization,
optimization, fragmentation reduction, and query execution across
three physical database sites.

## Technology Stack

- Python 3.11.9
- Oracle Database 21c
- python-oracledb
- SQLGlot
- Rich
- Pytest
- TCP/IP peer-to-peer communication
- Git and GitHub

## Team Responsibilities

| Member | Site | Responsibility |
|---|---|---|
| Thach | Site 1 | Query Engine and Query Optimization |
| Quan | Site 2 | Oracle Database and Data Fragmentation |
| Nguyen | Site 3 | Networking, Distributed Execution, and CLI |

## Project Structure

    hotel-booking-ddb/
    ├── src/
    │   ├── query_engine/
    │   ├── network/
    │   ├── execution/
    │   ├── db_connector/
    │   └── cli/
    ├── database/
    ├── config/
    ├── tests/
    ├── docs/
    ├── requirements.txt
    └── README.md

## Development Setup

Create a virtual environment:

    py -3.11 -m venv .venv

Activate the virtual environment:

    .\.venv\Scripts\Activate.ps1

Install dependencies:

    python -m pip install -r requirements.txt

Run unit tests:

    python -m pytest tests/ -q

## Technical Contracts

- docs/query_tree_contract.md
- docs/execution_plan_contract.md

## Development Rules

- Do not commit database passwords or credentials.
- Do not commit virtual environments.
- Do not modify another member's module without coordination.
- Keep shared technical contracts consistent.
- Use separate development branches.
- Merge changes only after successful testing and review.

## Project Status

Under active development.

The initial query engine metadata, query tree structures,
and execution plan structures have been implemented.

Distributed execution and Oracle integration are pending.

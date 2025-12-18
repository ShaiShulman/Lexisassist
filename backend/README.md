# LexisAssist2 Backend

FastAPI backend for litigation document processing with AI-powered Q&A, summaries, and citation tracking.

## Prerequisites

- Python 3.11+
- PostgreSQL 14+ with pgvector extension
- OpenAI API key

## Setup

### 1. Install PostgreSQL and pgvector

#### Windows (using PostgreSQL installer):
1. Download and install PostgreSQL from https://www.postgresql.org/download/windows/
2. Install pgvector:
   ```bash
   # Using pgAdmin or psql
   CREATE EXTENSION vector;
   ```

#### macOS (using Homebrew):
```bash
brew install postgresql@14
brew services start postgresql@14
```

Then install pgvector:
```bash
cd /tmp
git clone https://github.com/pgvector/pgvector.git
cd pgvector
make
make install
```

### 2. Create Database

```bash
# Connect to PostgreSQL
psql -U postgres

# Create database
CREATE DATABASE lexisassist2;

# Connect to the database
\c lexisassist2

# Enable pgvector extension
CREATE EXTENSION vector;

# Exit psql
\q
```

### 3. Set up Python Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Configure Environment Variables

```bash
# Copy .env.example to .env
cp .env.example .env

# Edit .env and set your values:
# - DATABASE_URL: Your PostgreSQL connection string
# - OPENAI_API_KEY: Your OpenAI API key
```

### 5. Run Database Migrations

```bash
# Create initial migration (only needed once, already done)
# alembic revision --autogenerate -m "Initial schema"

# Run migrations
alembic upgrade head
```

### 6. Start the Server

```bash
uvicorn app.main:app --reload --port 8000
```

The API will be available at http://localhost:8000

API documentation (Swagger UI) will be at http://localhost:8000/docs

## Project Structure

```
backend/
├── app/
│   ├── main.py              # FastAPI app factory
│   ├── config.py            # Settings configuration
│   ├── db/
│   │   ├── base.py          # SQLAlchemy base class
│   │   ├── models.py        # Database models
│   │   └── session.py       # Database session
│   ├── schemas/             # Pydantic schemas
│   ├── routers/             # API endpoints
│   ├── services/            # Business logic
│   └── utils/               # Utility functions
├── alembic/
│   ├── versions/            # Migration files
│   └── env.py               # Alembic config
├── requirements.txt
├── alembic.ini
└── .env                     # Environment variables (not in git)
```

## Development

### Creating a New Migration

```bash
alembic revision --autogenerate -m "Description of changes"
alembic upgrade head
```

### Running Tests

```bash
pytest
```

## API Endpoints

### Cases
- `GET /cases` - List all cases
- `POST /cases` - Create a new case
- `GET /cases/{case_id}` - Get case details
- `PUT /cases/{case_id}` - Update case
- `DELETE /cases/{case_id}` - Delete case

### Documents
- `POST /cases/{case_id}/documents/upload` - Upload document
- `GET /cases/{case_id}/documents` - List case documents
- `GET /documents/{document_id}` - Get document details

### Q&A
- `POST /cases/{case_id}/qa` - Ask a question
- `GET /cases/{case_id}/qa/history` - Get Q&A history

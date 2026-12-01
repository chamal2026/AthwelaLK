"""Start the AthwelaLK API with uvicorn.

    python run.py

On startup the API connects to PostgreSQL (settings from .env) and creates every
missing table defined in app/models/pg_models.py.
Stop the server with Ctrl+C.
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)

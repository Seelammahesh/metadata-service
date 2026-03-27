"""
Main FastAPI application.
Configures API routes, CORS, and global exception handling.
"""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.api import datasets
from app.core.config import settings

# Create FastAPI application
app = FastAPI(
    title="Metadata Service API",
    description="Metadata service for data governance - manages datasets and lineage",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


# Global exception handler for validation errors
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors"""
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation Error",
            "message": str(exc)   
        }
    )


# Global exception handler for database errors
@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """Handle SQLAlchemy database errors"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Database error occurred"},
    )


# Health check endpoint
@app.get("/health", tags=["health"])
def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "metadata-service"}


# Include API routers
app.include_router(datasets.router)


# Root endpoint
@app.get("/", tags=["root"])
def root():
    """Root endpoint with API information"""
    return {
        "service": "Metadata Service API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }

"""SQL RAG over allowlisted analytics queries."""

from app.services.sql_rag.service import try_sql_rag_query

__all__ = ["try_sql_rag_query"]
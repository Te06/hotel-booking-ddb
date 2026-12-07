"""Distributed query engine public interface."""

from .engine import plan_query

__all__ = ["plan_query"]
"""Paging for list endpoints: ?limit=20&offset=40"""
from fastapi import Query


class PageParams:
    def __init__(
        self,
        limit: int = Query(50, ge=1, le=100, description="How many items to return (1-100)"),
        offset: int = Query(0, ge=0, description="How many items to skip"),
    ):
        self.limit = limit
        self.offset = offset

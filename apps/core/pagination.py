"""
Custom pagination that wraps results in the standard response format.

Response:
{
    "success": true,
    "message": null,
    "data": {
        "count": 100,
        "next": "http://...",
        "previous": null,
        "results": [...]
    }
}
"""

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    """Wraps paginated responses in the standard format."""

    page_size = 20
    page_size_query_param = "limit"
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response(
            {
                "success": True,
                "message": None,
                "data": {
                    "count": self.page.paginator.count,
                    "next": self.get_next_link(),
                    "previous": self.get_previous_link(),
                    "results": data,
                },
            }
        )

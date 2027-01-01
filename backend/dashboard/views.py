from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from core.api_response import APIResponse
from .services import DashboardService


class DashboardAPIView(APIView):

    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):

        data = DashboardService.get_dashboard_data(request.user)

        return APIResponse.success(
            data=data,
            message="Dashboard data retrieved successfully.",
        )
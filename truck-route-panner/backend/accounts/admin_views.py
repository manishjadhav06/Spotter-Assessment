from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated

from accounts.models import DriverProfile, User
from accounts.permissions import IsAdminRole
from accounts.serializers import DriverProfileSerializer, UserSerializer


class AdminUserListView(ListAPIView):
    permission_classes = (IsAuthenticated, IsAdminRole)
    serializer_class = UserSerializer

    def get_queryset(self):
        return User.objects.filter(pk=self.request.user.pk)


class AdminDriverListView(ListAPIView):
    permission_classes = (IsAuthenticated, IsAdminRole)
    serializer_class = DriverProfileSerializer

    def get_queryset(self):
        return DriverProfile.objects.select_related("user").filter(
            user=self.request.user
        )

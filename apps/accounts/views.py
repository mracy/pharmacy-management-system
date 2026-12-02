from django.contrib.auth import get_user_model
from rest_framework import viewsets
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.exceptions import PermissionDenied

from apps.accounts.serializers import LoginSerializer, UserSerializer
from apps.common.permissions import IsBranchManagerOrSuperAdmin, accessible_branch_ids
from apps.common.responses import success

User = get_user_model()


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return success(serializer.validated_data, "Login successful.")


class LogoutView(APIView):
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            raise ValidationError({"refresh": "A refresh token is required."})
        try:
            RefreshToken(refresh_token).blacklist()
        except TokenError as exc:
            raise ValidationError({"refresh": "The refresh token is invalid or expired."}) from exc
        return success(None, "Logout successful.")


class CurrentUserView(APIView):
    def get(self, request):
        return success(
            {
                "id": request.user.pk,
                "email": request.user.email,
                "first_name": request.user.first_name,
                "last_name": request.user.last_name,
                "role": request.user.role,
                "branches": list(request.user.branches.values("id", "name", "code")),
            }
        )


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.role == "SUPER_ADMIN":
            return User.objects.all().prefetch_related("branches")
        if user.role != "BRANCH_ADMIN":
            return User.objects.none()
        branch_ids = accessible_branch_ids(user)
        return (
            User.objects.filter(branches__in=branch_ids, role="STAFF")
            .distinct()
            .prefetch_related("branches")
        )

    def get_permissions(self):
        return [IsBranchManagerOrSuperAdmin()]

    def perform_create(self, serializer):
        if self.request.user.role == "BRANCH_ADMIN":
            if serializer.validated_data.get("role") != "STAFF":
                raise PermissionDenied("Branch Admins can only create Staff users.")
            requested = {branch.pk for branch in serializer.validated_data.get("branches", [])}
            allowed = set(self.request.user.branches.values_list("id", flat=True))
            if not requested or not requested.issubset(allowed):
                raise PermissionDenied("Users can only be assigned to your branches.")
        serializer.save()

    def perform_update(self, serializer):
        if self.request.user.role == "BRANCH_ADMIN":
            if serializer.validated_data.get("role", serializer.instance.role) != "STAFF":
                raise PermissionDenied("Branch Admins can only manage Staff users.")
            requested = serializer.validated_data.get("branches", serializer.instance.branches.all())
            allowed = set(self.request.user.branches.values_list("id", flat=True))
            if not {branch.pk for branch in requested}.issubset(allowed):
                raise PermissionDenied("Users can only be assigned to your branches.")
        serializer.save()

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])

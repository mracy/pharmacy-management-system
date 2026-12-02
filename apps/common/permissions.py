from rest_framework.permissions import BasePermission, SAFE_METHODS


class RolePermission(BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        roles = getattr(view, "allowed_roles", self.allowed_roles)
        return not roles or user.role in roles or user.is_superuser


class IsSuperAdmin(RolePermission):
    allowed_roles = ("SUPER_ADMIN",)


class IsBranchManagerOrSuperAdmin(RolePermission):
    allowed_roles = ("SUPER_ADMIN", "BRANCH_ADMIN")


def accessible_branch_ids(user):
    if user.is_superuser or user.role == "SUPER_ADMIN":
        return None
    return user.branches.values_list("id", flat=True)


def branch_is_accessible(user, branch_id):
    branch_ids = accessible_branch_ids(user)
    return branch_ids is None or user.branches.filter(pk=branch_id, is_active=True).exists()


class BranchScopedObjectPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser or request.user.role == "SUPER_ADMIN":
            return True
        branch = getattr(obj, "branch", None)
        if branch is None:
            return request.method in SAFE_METHODS
        return request.user.branches.filter(pk=branch.pk, is_active=True).exists()

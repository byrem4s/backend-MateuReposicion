from enum import StrEnum


class UserRole(StrEnum):
    SYSTEM_OWNER = "SYSTEM_OWNER"
    COMPANY_ADMIN = "COMPANY_ADMIN"
    BRANCH_MANAGER = "BRANCH_MANAGER"
    WAREHOUSE = "WAREHOUSE"


class Permission(StrEnum):
    MANAGE_ADMINS = "MANAGE_ADMINS"
    MANAGE_OPERATIONAL_USERS = "MANAGE_OPERATIONAL_USERS"
    MANAGE_RULES = "MANAGE_RULES"
    RUN_ANALYSIS = "RUN_ANALYSIS"
    APPROVE_TRANSFER = "APPROVE_TRANSFER"
    MODIFY_TRANSFER_QUANTITY = "MODIFY_TRANSFER_QUANTITY"
    DISPATCH_TRANSFER = "DISPATCH_TRANSFER"
    RECEIVE_TRANSFER = "RECEIVE_TRANSFER"
    REJECT_TRANSFER = "REJECT_TRANSFER"
    VIEW_GLOBAL_DATA = "VIEW_GLOBAL_DATA"
    VIEW_OWN_BRANCH = "VIEW_OWN_BRANCH"


ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.SYSTEM_OWNER: frozenset(Permission),
    UserRole.COMPANY_ADMIN: frozenset(
        {
            Permission.MANAGE_OPERATIONAL_USERS,
            Permission.MANAGE_RULES,
            Permission.RUN_ANALYSIS,
            Permission.APPROVE_TRANSFER,
            Permission.MODIFY_TRANSFER_QUANTITY,
            Permission.DISPATCH_TRANSFER,
            Permission.RECEIVE_TRANSFER,
            Permission.REJECT_TRANSFER,
            Permission.VIEW_GLOBAL_DATA,
        }
    ),
    UserRole.BRANCH_MANAGER: frozenset(
        {
            Permission.RECEIVE_TRANSFER,
            Permission.REJECT_TRANSFER,
            Permission.VIEW_OWN_BRANCH,
        }
    ),
    UserRole.WAREHOUSE: frozenset(
        {
            Permission.RUN_ANALYSIS,
            Permission.APPROVE_TRANSFER,
            Permission.MODIFY_TRANSFER_QUANTITY,
            Permission.DISPATCH_TRANSFER,
            Permission.RECEIVE_TRANSFER,
            Permission.REJECT_TRANSFER,
            Permission.VIEW_GLOBAL_DATA,
        }
    ),
}


def has_permission(role: str, permission: Permission) -> bool:
    try:
        parsed_role = UserRole(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS[parsed_role]

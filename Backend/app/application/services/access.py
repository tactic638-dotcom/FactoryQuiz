from app.domain.entities import Role


def has_admin_role(roles: list[Role]) -> bool:
    return any(role.name == "admin" for role in roles)

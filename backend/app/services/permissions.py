"""Règles communes aux projets et aux ressources qui en dépendent."""


def can_manage(user, resource):
    if not user or not resource:
        return False
    return user.role == "admin" or (user.role == "porteur" and resource.owner_id == user.id)


from sqlalchemy.orm import Session

from app.models import Role


class RoleService:
    """
    Handles application role initialization and retrieval.
    """

    DEFAULT_ROLES = {
        "Employee": "Creates and submits expense claims.",
        "Reviewer": "Reviews submitted expense claims.",
        "Approver": "Approves or rejects expenses according to policy.",
        "Administrator": "Manages application users, roles and policies.",
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def seed_default_roles(self) -> list[Role]:
        """
        Create missing default roles without duplicating existing roles.
        """

        try:
            existing_roles = {
                role.name: role
                for role in self.db.query(Role).all()
            }

            for role_name, description in self.DEFAULT_ROLES.items():
                if role_name not in existing_roles:
                    self.db.add(
                        Role(
                            name=role_name,
                            description=description,
                        )
                    )

            self.db.flush()

            roles = (
                self.db.query(Role)
                .order_by(Role.name)
                .all()
            )

            self.db.commit()

            return roles

        except Exception:
            self.db.rollback()
            raise

    def get_all_roles(self) -> list[Role]:
        """Retrieve all application roles."""

        return (
            self.db.query(Role)
            .order_by(Role.name)
            .all()
        )

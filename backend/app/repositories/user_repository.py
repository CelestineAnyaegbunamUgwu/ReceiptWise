
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Role, User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """
    Repository providing database operations specific to users.
    """

    def __init__(self, db: Session):
        super().__init__(db, User)

    def get_by_email(self, email: str) -> User | None:
        """
        Retrieve a user using their email address.
        """

        statement = select(User).where(User.email == email)

        return self.db.scalars(statement).first()

    def get_role_by_name(self, role_name: str) -> Role | None:
        """
        Retrieve a role using its exact name.
        """

        statement = select(Role).where(Role.name == role_name)

        return self.db.scalars(statement).first()

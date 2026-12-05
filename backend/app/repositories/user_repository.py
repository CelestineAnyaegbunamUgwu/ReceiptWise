from sqlalchemy import select

from app.models import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """
    Repository providing database operations specific to users.
    """

    def __init__(self, db):
        super().__init__(db, User)

    def get_by_email(self, email: str) -> User | None:
        """
        Retrieve a user using their email address.
        """

        statement = select(User).where(User.email == email)

        return self.db.scalars(statement).first()
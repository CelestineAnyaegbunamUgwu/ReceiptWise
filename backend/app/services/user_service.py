from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User, UserRole
from app.repositories import UserRepository
from app.security import hash_password, verify_password


class UserService:
    """
    Handles user registration and authentication business logic.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.user_repository = UserRepository(db)

    def register_user(
        self,
        email: str,
        full_name: str,
        password: str
    ) -> User:
        """
        Register a new user and assign the default Employee role.
        """

        email = email.strip().lower()
        full_name = full_name.strip()

        if not email:
            raise ValueError("Email address is required.")

        if not full_name:
            raise ValueError("Full name is required.")

        if len(password) < 12:
            raise ValueError(
                "Password must contain at least 12 characters."
            )

        if self.user_repository.get_by_email(email):
            raise ValueError("A user with this email already exists.")

        employee_role = self.user_repository.get_role_by_name("Employee")

        if employee_role is None:
            raise RuntimeError(
                "Default Employee role is missing. "
                "Seed application roles before registering users."
            )

        hashed_password = hash_password(password)

        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hashed_password
        )

        user.user_roles.append(
            UserRole(role=employee_role)
        )

        try:
            self.user_repository.create(user)
            self.db.commit()
            self.db.refresh(user)
            return user

        except IntegrityError:
            self.db.rollback()
            raise ValueError(
                "A user with this email already exists."
            )

        except Exception:
            self.db.rollback()
            raise

    def authenticate_user(
        self,
        email: str,
        password: str
    ) -> User | None:
        """
        Authenticate a user using their email and password.

        Returns None when credentials are invalid or the account
        is inactive.
        """

        email = email.strip().lower()

        user = self.user_repository.get_by_email(email)

        if user is None:
            return None

        if not user.is_active:
            return None

        if not verify_password(password, user.hashed_password):
            return None

        return user
from pydantic import BaseModel, ConfigDict


class BaseSchema(BaseModel):
    """
    Shared configuration for ReceiptWise API schemas.

    Enables serialization from SQLAlchemy model attributes.
    """

    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
        extra="forbid",
    )
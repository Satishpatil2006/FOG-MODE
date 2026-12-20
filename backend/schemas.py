from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict, field_validator


class JourneyCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    first_train_number: str = Field(min_length=1, max_length=20)
    first_train_name: str = Field(min_length=1, max_length=100)

    origin_station: str = Field(min_length=1, max_length=100)
    interchange_station: str = Field(min_length=1, max_length=100)
    destination_station: str = Field(min_length=1, max_length=100)

    scheduled_arrival_at: datetime

    connecting_train_number: str = Field(min_length=1, max_length=20)
    connecting_train_name: str = Field(min_length=1, max_length=100)

    connecting_departure_at: datetime

    transfer_time_minutes: int = Field(ge=0, le=1440)

    @field_validator("scheduled_arrival_at", "connecting_departure_at")
    @classmethod
    def validate_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Datetime must include a timezone offset.")
        return value


class JourneyUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    first_train_number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    first_train_name: Optional[str] = Field(default=None, min_length=1, max_length=100)

    origin_station: Optional[str] = Field(default=None, min_length=1, max_length=100)
    interchange_station: Optional[str] = Field(default=None, min_length=1, max_length=100)
    destination_station: Optional[str] = Field(default=None, min_length=1, max_length=100)

    scheduled_arrival_at: Optional[datetime] = None

    connecting_train_number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    connecting_train_name: Optional[str] = Field(default=None, min_length=1, max_length=100)

    connecting_departure_at: Optional[datetime] = None

    transfer_time_minutes: Optional[int] = Field(default=None, ge=0, le=1440)

    @field_validator("*", mode="before")
    @classmethod
    def reject_null_values(cls, value):
        if value is None:
            raise ValueError("Field cannot be null.")
        return value

    @field_validator("scheduled_arrival_at", "connecting_departure_at")
    @classmethod
    def validate_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Datetime must include a timezone offset.")
        return value
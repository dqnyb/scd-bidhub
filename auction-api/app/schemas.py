from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None
    role: str
    is_suspended: bool
    created_at: datetime


class LotIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    category: str = Field(min_length=2, max_length=50)
    start_price: int = Field(gt=0)
    min_increment: int = Field(gt=0)
    closes_at: AwareDatetime
    allow_offers: bool = False
    min_offer: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def check_offers(self):
        if self.allow_offers and self.min_offer is None:
            raise ValueError("min_offer este obligatoriu cand allow_offers este true")
        return self


class LotPatch(BaseModel):
    status: Literal["OPEN", "CANCELLED"] | None = None
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    category: str | None = Field(default=None, min_length=2, max_length=50)
    closes_at: AwareDatetime | None = None


class LotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seller_id: int
    title: str
    description: str
    category: str
    start_price: int
    min_increment: int
    current_price: int
    leader_id: int | None
    status: str
    opens_at: datetime | None
    closes_at: datetime
    allow_offers: bool
    min_offer: int | None
    created_at: datetime


class LotPage(BaseModel):
    items: list[LotOut]
    page: int
    size: int
    total: int


class BidIn(BaseModel):
    amount: int = Field(gt=0)


class BidOut(BaseModel):
    id: int
    lot_id: int
    bidder_id: int
    bidder: str
    amount: int
    created_at: datetime


class BidPage(BaseModel):
    items: list[BidOut]
    page: int
    size: int
    total: int


class AdminLotPatch(BaseModel):
    status: Literal["CANCELLED"]


class AdminUserPatch(BaseModel):
    is_suspended: bool

"""Strict shape of one parsed disclosure. Both parsers must produce this."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TransactionType = Literal["Purchase", "Sale", "Sale Partial", "Exchange"]
Owner = Literal["Self", "Spouse", "Joint", "Dependent"]


class ParsedTransaction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner: Owner
    asset_name: str = Field(min_length=1)
    ticker: str | None
    asset_type: str | None = Field(description="Two-letter House asset code, e.g. ST, OP, GS")
    transaction_type: TransactionType
    transaction_date: date
    amount_range_min: int = Field(ge=0)
    amount_range_max: int | None = Field(description="None when the form says 'Over $50,000,000'")
    account: str | None
    description: str | None
    filing_status: str | None

    @model_validator(mode="after")
    def _range_is_ordered(self):
        if self.amount_range_max is not None and self.amount_range_max < self.amount_range_min:
            raise ValueError("amount_range_max is below amount_range_min")
        return self


class ParsedFiling(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str | None
    filer_name: str | None
    state_district: str | None
    signed_date: date | None
    transactions: list[ParsedTransaction]
    unread_rows: int = Field(description="Rows that look like transactions but could not be read")

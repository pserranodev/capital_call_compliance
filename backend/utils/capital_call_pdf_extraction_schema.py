# backend/extraction_schemas.py
from pydantic import BaseModel, Field, field_validator
from decimal import Decimal
from typing import Optional

class CapitalCallExtraction(BaseModel):
    """
    Pydantic schema for LlamaParse extraction.
    Used only for PDF data extraction, NOT domain logic.
    """
    fund_name: str = Field(description="Name of the fund making the capital call")
    quantity: Decimal = Field(description="Amount requested in capital call")
    currency: str = Field(description="Currency code (USD, EUR, etc)")
    execution_date: str = Field(description="Due date for execution of the capital call in YYYY-MM-DD format")
    iban: str = Field(description="IBAN bank account number")
    swift: Optional[str] = Field(description="SWIFT/BIC code")
    beneficiary_bank: str = Field(description="Name of the beneficiary bank")
    
    @field_validator('quantity', mode='before')
    @classmethod
    def clean_quantity(cls, v):
        """Remove commas from quantity string before Decimal conversion."""
        if isinstance(v, str):
            # Remove commas and any whitespace
            v = v.replace(',', '').strip()
        return v
"""
Pure Python domain models for Project Sentinel.
These classes are independent of any database implementation.
"""
from decimal import Decimal
from datetime import datetime as Date
from typing import Optional


class Investor:
    """
    Represents an investor entity.
    Investors can have multiple funds.
    """
    def __init__(self, id: int, name: str):
        self.id = id
        self.name = name
    
    def __repr__(self):
        return f"<Investor(id={self.id}, name='{self.name}')>"


class Fund:
    """
    Represents a private equity fund.
    Contains commitment details and wire instructions.
    """
    def __init__(
        self,
        id: int,
        name: str,
        investor: Investor,
        iban: str,
        swift: str,
        beneficiary_bank: str,
        currency: str,
        commitment: Decimal,
        funded: Decimal
    ):
        self.id = id
        self.name = name
        self.investor = investor
        self.iban = iban
        self.swift = swift
        self.beneficiary_bank = beneficiary_bank
        self.currency = currency
        self.commitment = commitment
        self.funded = funded
    
    @property
    def remaining_commitment(self) -> Decimal:
        """Calculate remaining commitment available for capital calls."""
        return self.commitment - self.funded
    
    def increase_funded_field(self, quantity: Decimal):
        """Increase the funded field by the given quantity."""
        self.funded += quantity
    
    def __repr__(self):
        return f"<Fund name='{self.name}', commitment={self.commitment}, funded={self.funded}>"


class CapitalCall:
    """
    Represents a capital call notice.
    Links to a fund and tracks execution status.
    """

    status_list = ['pending', 'executed']

    def __init__(
        self,
        id: int,
        fund: Fund,
        status: str,
        creation_date: Date,
        quantity: Decimal,
        execution_date: Date
    ):
        self.id = id
        self.fund = fund
        self.creation_date = creation_date
        self.execution_date = execution_date
        self.quantity = quantity

        assert status in self.status_list, f"Invalid status: {status}. Must be 'pending' or 'executed'"
        self.status = status 
        

    def __repr__(self):
        return f"<CapitalCall(id={self.id}, fund_id={self.fund.id}, quantity={self.quantity})>"

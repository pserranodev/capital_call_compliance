# backend/persistance/port.py
from abc import ABC, abstractmethod

class DatabasePort(ABC):

    @abstractmethod
    def __init__(self):
        pass
    
    # Investor operations
    @abstractmethod
    def get_investor_by_name(self, investor_name: str) -> int:
        pass
    
    @abstractmethod
    def create_investor_by_name(self, investor_name: str) -> int:
        pass
    
    # Fund operations
    @abstractmethod
    def get_all_funds(self) -> dict:
        pass
    
    @abstractmethod
    def get_fund_by_iban(self, iban: str):
        pass
    
    @abstractmethod
    def get_fund_by_name(self, fund_name: str):
        pass
    
    @abstractmethod
    def create_fund(self, fund):
        pass
    
    @abstractmethod
    def update_funded_amount_by_id(self, fund):
        pass
    
    @abstractmethod
    def delete_fund_by_id(self, fund):
        pass
    
    # Capital Call operations
    @abstractmethod
    def get_all_capital_calls(self) -> list:
        pass
    
    @abstractmethod
    def capital_call_exists(self, fund_id: int, execution_date: str) -> bool:
        """Check if a capital call already exists for given fund and execution date."""
        pass
    
    @abstractmethod
    def create_capital_call(self, capital_call):
        pass
    
    @abstractmethod
    def update_status_capital_call_by_id(self, capital_call):
        pass
    
    @abstractmethod
    def delete_capital_call_by_id(self, capital_call):
        pass
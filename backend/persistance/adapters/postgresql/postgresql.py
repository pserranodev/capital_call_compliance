from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from decimal import Decimal
from datetime import datetime
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from persistance.port import DatabasePort
from models import Investor, Fund, CapitalCall

load_dotenv()

DATABASE_URL = os.getenv("POSTGRESQL_DATABASE_URL")


class PostgresAdapter(DatabasePort):
    """
    PostgreSQL adapter using SQLAlchemy Core for connection management
    and raw SQL queries for data operations.
    Implements manual mapping between database rows and domain objects.
    """

    def __init__(self):
        """Initialize SQLAlchemy engine with connection pooling."""
        self.engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    
    # ========================================================================
    # INVESTOR OPERATIONS
    # ========================================================================
    
    def get_all_investors(self) -> dict[str, int]:
        """
        Retrieve all investors.
        Returns dict keyed by investor name for O(1) lookup.
        """
        query = """
            SELECT id, name
            FROM investors
            ORDER BY name
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query))
            return {row.name: row.id for row in result}


    def get_investor_by_name(self, investor_name: str) -> int:
        """
        Internal method to get investor ID or create if doesn't exist.
        Returns investor_id.
        """
        with self.engine.connect() as conn:
            # Try to get existing investor
            result = conn.execute(
                text("SELECT id FROM investors WHERE name = :name"),
                {"name": investor_name}
            )

            row = result.fetchone()
            if row:
                return row.id
            
    def create_investor_by_name(self, investor_name: str) -> int:
        with self.engine.connect() as conn:
            # Create new investor
            result = conn.execute(
                text("INSERT INTO investors (name) VALUES (:name) RETURNING id"),
                {"name": investor_name}
            )

            conn.commit()

            row = result.fetchone()
            return row.id
    
    # ========================================================================
    # FUND OPERATIONS
    # ========================================================================
    
    def get_all_funds(self) -> dict[str, Fund]:
        """
        Retrieve all funds with their investors.
        Returns dict keyed by fund name for O(1) lookup.
        """
        query = """
            SELECT 
                f.id, f.name, f.iban, f.swift, f.beneficiary_bank,
                f.currency, f.commitment, f.funded,
                i.id as investor_id, i.name as investor_name
            FROM funds f
            JOIN investors i ON f.investor_id = i.id
            ORDER BY f.name
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query))
            
            funds = {}
            for row in result:
                # Create Investor object
                investor = Investor(
                    id=row.investor_id,
                    name=row.investor_name
                )
                
                # Create Fund object
                fund = Fund(
                    id=row.id,
                    name=row.name,
                    investor=investor,
                    iban=row.iban,
                    swift=row.swift,
                    beneficiary_bank=row.beneficiary_bank,
                    currency=row.currency,
                    commitment=Decimal(str(row.commitment)),
                    funded=Decimal(str(row.funded))
                )
                
                funds[row.name] = fund
            
            return funds

    def get_fund_by_iban(self, iban: str) -> Fund | None:
        """
        Retrieve a specific fund by IBAN.
        Returns Fund object or None if not found.
        Normalizes IBAN by removing spaces and converting to uppercase.
        """
        # Normalize IBAN: remove spaces and convert to uppercase
        iban = iban.replace(" ", "").strip().upper()
        
        query = """
            SELECT 
                f.id, f.name, f.iban, f.swift, f.beneficiary_bank,
                f.currency, f.commitment, f.funded,
                i.id as investor_id, i.name as investor_name
            FROM funds f
            JOIN investors i ON f.investor_id = i.id
            WHERE REPLACE(UPPER(f.iban), ' ', '') = :iban
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query), {"iban": iban})
            row = result.fetchone()
            
            if not row:
                return None
                
            investor = Investor(
                id=row.investor_id,
                name=row.investor_name
            )
            
            return Fund(
                id=row.id,
                name=row.name,
                investor=investor,
                iban=row.iban,
                swift=row.swift,
                beneficiary_bank=row.beneficiary_bank,
                currency=row.currency,
                commitment=Decimal(str(row.commitment)),
                funded=Decimal(str(row.funded))
            )
    
    def get_fund_by_name(self, fund_name: str) -> Fund | None:
        """
        Retrieve a specific fund by name.
        Returns Fund object or None if not found.
        """
        query = """
            SELECT 
                f.id, f.name, f.iban, f.swift, f.beneficiary_bank,
                f.currency, f.commitment, f.funded,
                i.id as investor_id, i.name as investor_name
            FROM funds f
            JOIN investors i ON f.investor_id = i.id
            WHERE f.name = :fund_name
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query), {"fund_name": fund_name})
            row = result.fetchone()
            
            if not row:
                return None
            
            investor = Investor(
                id=row.investor_id,
                name=row.investor_name
            )
            
            fund = Fund(
                id=row.id,
                name=row.name,
                investor=investor,
                iban=row.iban,
                swift=row.swift,
                beneficiary_bank=row.beneficiary_bank,
                currency=row.currency,
                commitment=Decimal(str(row.commitment)),
                funded=Decimal(str(row.funded))
            )
            
            return fund
    
    def create_fund(self, fund: Fund) -> int:
        """
        Create a new fund in the database.
        Returns the new fund ID.
        """
        # Ensure investor exists
        investor_id = self.get_investor_by_name(fund.investor.name)
        
        query = """
            INSERT INTO funds (
                name, investor_id, iban, swift, beneficiary_bank,
                currency, commitment, funded
            )
            VALUES (
                :name, :investor_id, :iban, :swift, :beneficiary_bank,
                :currency, :commitment, :funded
            )
            RETURNING id
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query), {
                "name": fund.name,
                "investor_id": investor_id,
                "iban": fund.iban,
                "swift": fund.swift,
                "beneficiary_bank": fund.beneficiary_bank,
                "currency": fund.currency,
                "commitment": float(fund.commitment),
                "funded": float(fund.funded)
            })
            
            new_id = result.fetchone().id
            conn.commit()
            
            # Update fund object with new ID
            fund.id = new_id
            return new_id
    
    def update_funded_amount_by_id(self, fund: Fund) -> None:
        """
        Update an existing fund (typically to update funded amount).
        """
        query = """
            UPDATE funds
            SET funded = :funded
            WHERE id = :fund_id
        """
        
        with self.engine.connect() as conn:
            conn.execute(text(query), {
                "funded": float(fund.funded),
                "fund_id": fund.id
            })
            conn.commit()
    
    def delete_fund_by_id(self, fund: Fund) -> None:
        """
        Delete a fund by ID.
        Cascades to capital_calls due to ON DELETE CASCADE.
        """
        query = "DELETE FROM funds WHERE id = :fund_id"
        
        with self.engine.connect() as conn:
            conn.execute(text(query), {"fund_id": fund.id})
            conn.commit()
    
    # ========================================================================
    # CAPITAL CALL OPERATIONS
    # ========================================================================
    
    def get_all_capital_calls(self) -> list[CapitalCall]:
        """
        Retrieve all capital calls with their associated funds.
        Returns list of CapitalCall objects.
        """
        query = """
            SELECT 
                cc.id, cc.quantity, cc.status, cc.creation_date, cc.execution_date,
                f.id as fund_id, f.name as fund_name, f.iban, f.swift,
                f.beneficiary_bank, f.currency, f.commitment, f.funded,
                i.id as investor_id, i.name as investor_name
            FROM capital_calls cc
            JOIN funds f ON cc.fund_id = f.id
            JOIN investors i ON f.investor_id = i.id
            ORDER BY cc.creation_date DESC
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query))
            
            capital_calls = []
            for row in result:
                # Create Investor object
                investor = Investor(
                    id=row.investor_id,
                    name=row.investor_name
                )
                
                # Create Fund object
                fund = Fund(
                    id=row.fund_id,
                    name=row.fund_name,
                    investor=investor,
                    iban=row.iban,
                    swift=row.swift,
                    beneficiary_bank=row.beneficiary_bank,
                    currency=row.currency,
                    commitment=Decimal(str(row.commitment)),
                    funded=Decimal(str(row.funded))
                )
                
                # Create CapitalCall object
                capital_call = CapitalCall(
                    id=row.id,
                    fund=fund,
                    quantity=Decimal(str(row.quantity)),
                    creation_date=row.creation_date,
                    status=row.status,
                    execution_date=row.execution_date
                )
                
                capital_calls.append(capital_call)
            
            return capital_calls
    
    def capital_call_exists(self, fund_id: int, execution_date: str) -> bool:
        """
        Check if a capital call already exists for given fund and execution date.
        Uses efficient SQL query with WHERE clause instead of loading all records.
        
        Args:
            fund_id: The fund ID to check
            execution_date: The execution date to check (format: 'YYYY-MM-DD')
        
        Returns:
            bool: True if capital call exists, False otherwise
        """
        query = """
            SELECT COUNT(*) as count
            FROM capital_calls
            WHERE fund_id = :fund_id 
            AND execution_date = :execution_date
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query), {
                "fund_id": fund_id,
                "execution_date": execution_date
            })
            row = result.fetchone()
            # COUNT(*) always returns a row, check the count value
            return row.count > 0 if row else False
    
    def create_capital_call(self, capital_call: CapitalCall) -> int:
        """
        Create a new capital call.
        Returns the new capital call ID.
        """
        query = """
            INSERT INTO capital_calls (
                fund_id, quantity, status, creation_date, execution_date
            )
            VALUES (
                :fund_id, :quantity, :status, :creation_date, :execution_date
            )
            RETURNING id
        """
        
        with self.engine.connect() as conn:
            result = conn.execute(text(query), {
                "fund_id": capital_call.fund.id,
                "quantity": float(capital_call.quantity),
                "status": capital_call.status,
                "creation_date": capital_call.creation_date,
                "execution_date": capital_call.execution_date
            })
            
            new_id = result.fetchone().id
            conn.commit()
            
            # Update capital_call object with new ID
            capital_call.id = new_id
            return new_id
    
    def update_status_capital_call_by_id(self, capital_call: CapitalCall) -> None:
        """
        Update the status of a capital call.
        """
        query = """
            UPDATE capital_calls
            SET status = :status
            WHERE id = :capital_call_id
        """
        
        with self.engine.connect() as conn:
            conn.execute(text(query), {
                "status": capital_call.status,
                "capital_call_id": capital_call.id
            })
            conn.commit()
    
    def delete_capital_call_by_id(self, capital_call: CapitalCall) -> None:
        """
        Delete a capital call by ID.
        """
        query = "DELETE FROM capital_calls WHERE id = :capital_call_id"
        
        with self.engine.connect() as conn:
            conn.execute(text(query), {"capital_call_id": capital_call.id})
            conn.commit()
"""Finance data models for the personal finance agent."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any
from decimal import Decimal


@dataclass
class Transaction:
    """Represents a financial transaction."""
    date: datetime
    description: str
    amount: Decimal
    category: Optional[str] = None
    account: Optional[str] = None
    tags: Optional[List[str]] = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []


@dataclass
class Account:
    """Represents a financial account."""
    name: str
    account_type: str  # 'checking', 'savings', 'credit', 'investment'
    balance: Decimal
    currency: str = "USD"
    institution: Optional[str] = None


@dataclass
class Budget:
    """Represents a budget category."""
    category: str
    amount: Decimal
    spent: Decimal = Decimal('0')
    period: str = "monthly"  # 'weekly', 'monthly', 'yearly'
    
    @property
    def remaining(self) -> Decimal:
        return self.amount - self.spent
    
    @property
    def percentage_used(self) -> float:
        if self.amount == 0:
            return 0.0
        return float((self.spent / self.amount) * 100)


@dataclass
class FinancialGoal:
    """Represents a financial goal."""
    name: str
    target_amount: Decimal
    current_amount: Decimal = Decimal('0')
    target_date: Optional[datetime] = None
    goal_type: str = "savings"  # 'savings', 'debt_payoff', 'investment'
    
    @property
    def progress(self) -> float:
        if self.target_amount == 0:
            return 0.0
        return float((self.current_amount / self.target_amount) * 100)
    
    @property
    def remaining(self) -> Decimal:
        return self.target_amount - self.current_amount


@dataclass
class Investment:
    """Represents an investment."""
    symbol: str
    name: str
    shares: Decimal
    average_price: Decimal
    current_price: Optional[Decimal] = None
    account: Optional[str] = None
    
    @property
    def total_value(self) -> Decimal:
        if self.current_price is None:
            return self.shares * self.average_price
        return self.shares * self.current_price
    
    @property
    def gain_loss(self) -> Decimal:
        if self.current_price is None:
            return Decimal('0')
        return (self.current_price - self.average_price) * self.shares


@dataclass
class ExpenseCategory:
    """Represents an expense category with statistics."""
    name: str
    total_spent: Decimal = Decimal('0')
    transaction_count: int = 0
    average_amount: Decimal = Decimal('0')
    
    def add_transaction(self, amount: Decimal):
        """Add a transaction to this category."""
        self.total_spent += abs(amount)
        self.transaction_count += 1
        self.average_amount = self.total_spent / self.transaction_count 
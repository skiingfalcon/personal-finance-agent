"""CSV Parser for different financial data formats."""

import pandas as pd
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class ParsedData:
    """Container for parsed CSV data."""
    data: pd.DataFrame
    file_type: str
    total_amount: float
    category_breakdown: Dict[str, float]
    date_range: tuple
    row_count: int
    metadata: Dict[str, Any]


class BaseCSVParser(ABC):
    """Abstract base class for CSV parsers."""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.data = None
        
    @abstractmethod
    def parse(self) -> ParsedData:
        """Parse the CSV file and return structured data."""
        pass
    
    @abstractmethod
    def validate_columns(self) -> bool:
        """Validate that required columns are present."""
        pass
    
    @abstractmethod
    def get_file_type(self) -> str:
        """Return the type of financial data this file contains."""
        pass
    
    def load_csv(self) -> pd.DataFrame:
        """Load CSV file with error handling."""
        try:
            # Try different encodings
            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    df = pd.read_csv(self.file_path, encoding=encoding)
                    logger.info(f"Successfully loaded {self.file_path} with {encoding} encoding")
                    return df
                except UnicodeDecodeError:
                    continue
            
            raise ValueError(f"Could not read {self.file_path} with any supported encoding")
        except Exception as e:
            logger.error(f"Error loading CSV file {self.file_path}: {str(e)}")
            raise
    
    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and standardize the dataframe."""
        # Remove empty rows
        df = df.dropna(how='all')
        
        # Strip whitespace from string columns
        for col in df.select_dtypes(include=['object']).columns:
            df[col] = df[col].astype(str).str.strip()
        
        return df
    
    def parse_dates(self, df: pd.DataFrame, date_column: str) -> pd.DataFrame:
        """Parse date column with multiple format support."""
        try:
            # Try different date formats
            date_formats = ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d']
            
            for fmt in date_formats:
                try:
                    df[date_column] = pd.to_datetime(df[date_column], format=fmt)
                    logger.info(f"Successfully parsed dates with format: {fmt}")
                    return df
                except ValueError:
                    continue
            
            # If specific formats fail, try pandas automatic parsing
            df[date_column] = pd.to_datetime(df[date_column], errors='coerce')
            
        except Exception as e:
            logger.warning(f"Could not parse dates in column {date_column}: {str(e)}")
        
        return df


class ExpenseParser(BaseCSVParser):
    """Parser for expense/transaction CSV files."""
    
    def __init__(self, file_path: str):
        super().__init__(file_path)
        self.required_columns = ['Date', 'Description', 'Amount']
        self.optional_columns = ['Category', 'Account', 'Tags']
    
    def get_file_type(self) -> str:
        return "expense"
    
    def validate_columns(self) -> bool:
        """Validate that required columns are present."""
        df = self.load_csv()
        missing_columns = [col for col in self.required_columns if col not in df.columns]
        
        if missing_columns:
            logger.error(f"Missing required columns: {missing_columns}")
            return False
        
        return True
    
    def parse(self) -> ParsedData:
        """Parse expense CSV file."""
        if not self.validate_columns():
            raise ValueError("Invalid expense CSV format")
        
        df = self.load_csv()
        df = self.clean_data(df)
        
        # Parse dates
        df = self.parse_dates(df, 'Date')
        
        # Ensure Amount is numeric
        df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
        
        # Filter out invalid amounts
        df = df.dropna(subset=['Amount'])
        
        # Calculate totals
        total_amount = df['Amount'].sum()
        
        # Category breakdown
        category_breakdown = {}
        if 'Category' in df.columns:
            category_breakdown = df.groupby('Category')['Amount'].sum().to_dict()
        
        # Date range
        date_range = (df['Date'].min(), df['Date'].max())
        
        return ParsedData(
            data=df,
            file_type="expense",
            total_amount=total_amount,
            category_breakdown=category_breakdown,
            date_range=date_range,
            row_count=len(df),
            metadata={
                'accounts': df.get('Account', pd.Series()).unique().tolist(),
                'categories': df.get('Category', pd.Series()).unique().tolist()
            }
        )


class IncomeParser(BaseCSVParser):
    """Parser for income CSV files."""
    
    def __init__(self, file_path: str):
        super().__init__(file_path)
        self.required_columns = ['Date', 'Description', 'Amount']
        self.optional_columns = ['Source', 'Account', 'Type']
    
    def get_file_type(self) -> str:
        return "income"
    
    def validate_columns(self) -> bool:
        """Validate that required columns are present."""
        df = self.load_csv()
        missing_columns = [col for col in self.required_columns if col not in df.columns]
        
        if missing_columns:
            logger.error(f"Missing required columns: {missing_columns}")
            return False
        
        return True
    
    def parse(self) -> ParsedData:
        """Parse income CSV file."""
        if not self.validate_columns():
            raise ValueError("Invalid income CSV format")
        
        df = self.load_csv()
        df = self.clean_data(df)
        
        # Parse dates
        df = self.parse_dates(df, 'Date')
        
        # Ensure Amount is numeric
        df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
        
        # Filter out invalid amounts
        df = df.dropna(subset=['Amount'])
        
        # Calculate totals
        total_amount = df['Amount'].sum()
        
        # Source breakdown
        source_breakdown = {}
        if 'Source' in df.columns:
            source_breakdown = df.groupby('Source')['Amount'].sum().to_dict()
        
        # Date range
        date_range = (df['Date'].min(), df['Date'].max())
        
        return ParsedData(
            data=df,
            file_type="income",
            total_amount=total_amount,
            category_breakdown=source_breakdown,
            date_range=date_range,
            row_count=len(df),
            metadata={
                'accounts': df.get('Account', pd.Series()).unique().tolist(),
                'sources': df.get('Source', pd.Series()).unique().tolist()
            }
        )


class BankStatementParser(BaseCSVParser):
    """Parser for bank statement CSV files."""
    
    def __init__(self, file_path: str):
        super().__init__(file_path)
        self.required_columns = ['Date', 'Description', 'Amount']
        self.optional_columns = ['Balance', 'Type', 'Category']
    
    def get_file_type(self) -> str:
        return "bank_statement"
    
    def validate_columns(self) -> bool:
        """Validate that required columns are present."""
        df = self.load_csv()
        missing_columns = [col for col in self.required_columns if col not in df.columns]
        
        if missing_columns:
            logger.error(f"Missing required columns: {missing_columns}")
            return False
        
        return True
    
    def parse(self) -> ParsedData:
        """Parse bank statement CSV file."""
        if not self.validate_columns():
            raise ValueError("Invalid bank statement CSV format")
        
        df = self.load_csv()
        df = self.clean_data(df)
        
        # Parse dates
        df = self.parse_dates(df, 'Date')
        
        # Ensure Amount is numeric
        df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
        
        # Filter out invalid amounts
        df = df.dropna(subset=['Amount'])
        
        # Separate income and expenses
        income_df = df[df['Amount'] > 0].copy()
        expense_df = df[df['Amount'] < 0].copy()
        
        # Calculate totals
        total_income = income_df['Amount'].sum()
        total_expenses = abs(expense_df['Amount'].sum())
        
        # Category breakdown for expenses
        expense_category_breakdown = {}
        if 'Category' in expense_df.columns:
            expense_category_breakdown = expense_df.groupby('Category')['Amount'].sum().abs().to_dict()
        
        # Source breakdown for income
        income_source_breakdown = {}
        if 'Type' in income_df.columns:
            income_source_breakdown = income_df.groupby('Type')['Amount'].sum().to_dict()
        
        # Date range
        date_range = (df['Date'].min(), df['Date'].max())
        
        return ParsedData(
            data=df,
            file_type="bank_statement",
            total_amount=total_income - total_expenses,  # Net amount
            category_breakdown={
                'income': income_source_breakdown,
                'expenses': expense_category_breakdown
            },
            date_range=date_range,
            row_count=len(df),
            metadata={
                'total_income': total_income,
                'total_expenses': total_expenses,
                'income_count': len(income_df),
                'expense_count': len(expense_df)
            }
        )


class CSVParserFactory:
    """Factory for creating appropriate CSV parsers."""
    
    @staticmethod
    def create_parser(file_path: str, file_type: Optional[str] = None) -> BaseCSVParser:
        """Create the appropriate parser based on file type or auto-detect."""
        
        if file_type:
            if file_type == "expense":
                return ExpenseParser(file_path)
            elif file_type == "income":
                return IncomeParser(file_path)
            elif file_type == "bank_statement":
                return BankStatementParser(file_path)
            else:
                raise ValueError(f"Unknown file type: {file_type}")
        
        # Auto-detect file type based on column names
        try:
            df = pd.read_csv(file_path, nrows=1)  # Read just header
            columns = df.columns.tolist()
            
            # Check for bank statement indicators
            if 'Balance' in columns or 'Type' in columns:
                return BankStatementParser(file_path)
            
            # Check for income indicators
            if 'Source' in columns:
                return IncomeParser(file_path)
            
            # Default to expense parser
            return ExpenseParser(file_path)
            
        except Exception as e:
            logger.warning(f"Could not auto-detect file type for {file_path}: {str(e)}")
            return ExpenseParser(file_path)  # Default fallback


def parse_csv_files(file_paths: Dict[str, str]) -> Dict[str, ParsedData]:
    """Parse multiple CSV files and return structured data."""
    results = {}
    
    for file_name, file_path in file_paths.items():
        try:
            parser = CSVParserFactory.create_parser(file_path)
            parsed_data = parser.parse()
            results[file_name] = parsed_data
            logger.info(f"Successfully parsed {file_name}: {parsed_data.file_type}")
        except Exception as e:
            logger.error(f"Error parsing {file_name}: {str(e)}")
            raise
    
    return results 
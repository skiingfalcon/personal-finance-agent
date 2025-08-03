"""Finance Analyzer Agent for analyzing parsed CSV data."""

import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from .base_agent import BaseFinanceAgent
from ..models.csv_parser import ParsedData
import logging

logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    """Container for analysis results."""
    summary: str
    insights: List[str]
    recommendations: List[str]
    statistics: Dict[str, Any]
    charts_data: Dict[str, Any]


class FinanceAnalyzerAgent(BaseFinanceAgent):
    """Agent for analyzing financial data and providing insights."""
    
    def __init__(self, aws_region: str = "us-west-2"):
        system_prompt = """You are a financial analysis expert that provides insights on personal finance data.

Your task is to:
1. Analyze financial data from CSV files
2. Provide clear insights about spending patterns
3. Identify trends and anomalies
4. Give actionable recommendations
5. Generate comprehensive summaries

Available data types:
- Expense data: transactions with categories
- Income data: earnings from various sources
- Bank statements: combined income/expense data

Always provide:
- Clear, actionable insights
- Specific recommendations
- Data-driven conclusions
- Professional financial advice tone"""
        
        super().__init__(system_prompt=system_prompt, aws_region=aws_region)

    def analyze_data(self, parsed_data: Dict[str, ParsedData]) -> AnalysisResult:
        """Analyze parsed CSV data and return insights."""
        
        # Prepare data for analysis
        analysis_data = self._prepare_analysis_data(parsed_data)
        
        # Generate analysis query
        query = self._generate_analysis_query(analysis_data)
        
        # Execute analysis
        response = self._execute_analysis(query)
        
        # Parse and structure results
        return self._parse_analysis_response(response, analysis_data)
    
    def _prepare_analysis_data(self, parsed_data: Dict[str, ParsedData]) -> Dict[str, Any]:
        """Prepare data for analysis."""
        
        analysis_data = {
            'files': {},
            'summary': {
                'total_files': len(parsed_data),
                'file_types': {},
                'total_income': 0,
                'total_expenses': 0,
                'net_amount': 0
            }
        }
        
        for file_name, data in parsed_data.items():
            file_info = {
                'type': data.file_type,
                'total_amount': data.total_amount,
                'row_count': data.row_count,
                'date_range': data.date_range,
                'category_breakdown': data.category_breakdown,
                'metadata': data.metadata
            }
            
            analysis_data['files'][file_name] = file_info
            
            # Update summary
            if data.file_type == 'income':
                analysis_data['summary']['total_income'] += data.total_amount
            elif data.file_type == 'expense':
                analysis_data['summary']['total_expenses'] += abs(data.total_amount)
            elif data.file_type == 'bank_statement':
                if data.total_amount > 0:
                    analysis_data['summary']['total_income'] += data.total_amount
                else:
                    analysis_data['summary']['total_expenses'] += abs(data.total_amount)
            
            # Track file types
            if data.file_type not in analysis_data['summary']['file_types']:
                analysis_data['summary']['file_types'][data.file_type] = 0
            analysis_data['summary']['file_types'][data.file_type] += 1
        
        analysis_data['summary']['net_amount'] = (
            analysis_data['summary']['total_income'] - 
            analysis_data['summary']['total_expenses']
        )
        
        return analysis_data
    
    def _generate_analysis_query(self, analysis_data: Dict[str, Any]) -> str:
        """Generate analysis query based on data."""
        
        query = f"""Please analyze the following financial data and provide comprehensive insights:

## Data Summary:
- Total files: {analysis_data['summary']['total_files']}
- File types: {analysis_data['summary']['file_types']}
- Total income: ${analysis_data['summary']['total_income']:,.2f}
- Total expenses: ${analysis_data['summary']['total_expenses']:,.2f}
- Net amount: ${analysis_data['summary']['net_amount']:,.2f}

## File Details:
"""
        
        for file_name, file_info in analysis_data['files'].items():
            query += f"""
### {file_name} ({file_info['type']})
- Amount: ${file_info['total_amount']:,.2f}
- Transactions: {file_info['row_count']}
- Date range: {file_info['date_range'][0]} to {file_info['date_range'][1]}
- Categories: {list(file_info['category_breakdown'].keys())}
"""
        
        query += """
Please provide:
1. **Summary**: Overall financial picture
2. **Insights**: Key observations about spending/income patterns
3. **Recommendations**: Actionable advice for financial improvement
4. **Statistics**: Important numbers and percentages
5. **Trends**: Any patterns or anomalies you notice

Use the execute_python tool to perform calculations and create visualizations if needed.
"""
        
        return query
    
    def _execute_analysis(self, query: str) -> str:
        """Execute the analysis using the agent."""
        
        try:
            response_text = ""
            
            # Stream the response
            for event in self.agent.stream_async(query):
                if "data" in event:
                    chunk = event["data"]
                    response_text += chunk
            
            return response_text
            
        except Exception as e:
            logger.error(f"Error executing analysis: {str(e)}")
            return f"Error during analysis: {str(e)}"
    
    def _parse_analysis_response(self, response: str, analysis_data: Dict[str, Any]) -> AnalysisResult:
        """Parse the analysis response into structured format."""
        
        # Extract insights and recommendations
        insights = self._extract_insights(response)
        recommendations = self._extract_recommendations(response)
        
        # Generate statistics
        statistics = self._generate_statistics(analysis_data)
        
        # Prepare chart data
        charts_data = self._prepare_charts_data(analysis_data)
        
        return AnalysisResult(
            summary=response,
            insights=insights,
            recommendations=recommendations,
            statistics=statistics,
            charts_data=charts_data
        )
    
    def _extract_insights(self, response: str) -> List[str]:
        """Extract insights from the response."""
        insights = []
        
        # Simple extraction - in a real implementation, you might use NLP
        lines = response.split('\n')
        for line in lines:
            if any(keyword in line.lower() for keyword in ['insight', 'observation', 'notice', 'pattern']):
                insights.append(line.strip())
        
        return insights[:5]  # Limit to top 5 insights
    
    def _extract_recommendations(self, response: str) -> List[str]:
        """Extract recommendations from the response."""
        recommendations = []
        
        # Simple extraction
        lines = response.split('\n')
        for line in lines:
            if any(keyword in line.lower() for keyword in ['recommend', 'suggest', 'advise', 'should']):
                recommendations.append(line.strip())
        
        return recommendations[:5]  # Limit to top 5 recommendations
    
    def _generate_statistics(self, analysis_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate key statistics."""
        
        summary = analysis_data['summary']
        
        # Calculate percentages
        if summary['total_income'] > 0:
            savings_rate = (summary['net_amount'] / summary['total_income']) * 100
        else:
            savings_rate = 0
        
        return {
            'total_income': summary['total_income'],
            'total_expenses': summary['total_expenses'],
            'net_amount': summary['net_amount'],
            'savings_rate': savings_rate,
            'file_count': summary['total_files'],
            'file_types': summary['file_types']
        }
    
    def _prepare_charts_data(self, analysis_data: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare data for charts."""
        
        charts_data = {
            'category_breakdown': {},
            'income_sources': {},
            'expense_categories': {},
            'monthly_trends': {}
        }
        
        # Aggregate category data
        for file_info in analysis_data['files'].values():
            if file_info['type'] == 'expense':
                for category, amount in file_info['category_breakdown'].items():
                    if category not in charts_data['expense_categories']:
                        charts_data['expense_categories'][category] = 0
                    charts_data['expense_categories'][category] += abs(amount)
            
            elif file_info['type'] == 'income':
                for source, amount in file_info['category_breakdown'].items():
                    if source not in charts_data['income_sources']:
                        charts_data['income_sources'][source] = 0
                    charts_data['income_sources'][source] += amount
        
        return charts_data 
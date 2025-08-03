"""Modular Streamlit interface for the Personal Finance Agent."""

import streamlit as st
import tempfile
import os
import uuid
from typing import Dict, List, Any, Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ..models.csv_parser import parse_csv_files, ParsedData
from ..agents.finance_analyzer import FinanceAnalyzerAgent, AnalysisResult
from ..config.aws_config import setup_aws_credentials, check_bedrock_permissions
import logging

logger = logging.getLogger(__name__)


class StreamlitInterface:
    """Modular Streamlit interface for the Personal Finance Agent."""
    
    def __init__(self):
        """Initialize the Streamlit interface."""
        self.setup_page_config()
        self.analyzer_agent = None
        self.session_id = str(uuid.uuid4())
    
    def setup_page_config(self):
        """Configure the Streamlit page."""
        st.set_page_config(
            page_title="Personal Finance Agent",
            page_icon="💰",
            layout="wide",
            initial_sidebar_state="expanded"
        )
    
    def render_header(self):
        """Render the main header."""
        st.title("💰 Personal Finance Agent")
        st.markdown("Upload your CSV files and let AI analyze your spending patterns!")
    
    def render_sidebar(self) -> tuple[bool, List[Any]]:
        """Render the sidebar and return AWS status and uploaded files."""
        
        with st.sidebar:
            st.header("🔐 AWS Configuration")
            
            # Setup AWS credentials
            aws_configured = setup_aws_credentials()
            
            # Show required permissions
            check_bedrock_permissions()
            
            st.header("📁 Upload Files")
            st.markdown("Upload your expense and income CSV files:")
            
            uploaded_files = st.file_uploader(
                "Choose CSV files",
                type=['csv'],
                accept_multiple_files=True,
                help="Upload CSV files containing your financial data",
                key=f"csv_file_uploader_{self.session_id}"
            )
            
            if uploaded_files:
                st.success(f"Uploaded {len(uploaded_files)} file(s)")
                
                # Show file details
                for file in uploaded_files:
                    st.write(f"📄 {file.name} ({file.size} bytes)")
        
        return aws_configured, uploaded_files
    
    def save_uploaded_files(self, uploaded_files: List[Any]) -> Dict[str, str]:
        """Save uploaded files to temporary directory."""
        file_paths = {}
        
        for uploaded_file in uploaded_files:
            if uploaded_file is not None:
                # Create a temporary file
                with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as tmp_file:
                    tmp_file.write(uploaded_file.getvalue())
                    file_paths[uploaded_file.name] = tmp_file.name
        
        return file_paths
    
    def cleanup_temp_files(self, file_paths: Dict[str, str]):
        """Clean up temporary files."""
        for file_path in file_paths.values():
            try:
                os.unlink(file_path)
            except OSError:
                pass
    
    def parse_files(self, file_paths: Dict[str, str]) -> Dict[str, ParsedData]:
        """Parse uploaded CSV files."""
        try:
            return parse_csv_files(file_paths)
        except Exception as e:
            st.error(f"Error parsing files: {str(e)}")
            raise
    
    def analyze_data(self, parsed_data: Dict[str, ParsedData]) -> AnalysisResult:
        """Analyze parsed data using the agent."""
        
        if not self.analyzer_agent:
            # Get AWS region from environment or use default
            aws_region = os.getenv("AWS_REGION", "us-west-2")
            self.analyzer_agent = FinanceAnalyzerAgent(aws_region=aws_region)
        
        return self.analyzer_agent.analyze_data(parsed_data)
    
    def render_analysis_results(self, result: AnalysisResult):
        """Render the analysis results in a structured way."""
        
        st.success("✅ Analysis Complete!")
        
        # Create tabs for different sections
        tab1, tab2, tab3, tab4 = st.tabs(["📊 Summary", "💡 Insights", "📈 Charts", "📋 Statistics"])
        
        with tab1:
            self._render_summary(result)
        
        with tab2:
            self._render_insights(result)
        
        with tab3:
            self._render_charts(result)
        
        with tab4:
            self._render_statistics(result)
    
    def _render_summary(self, result: AnalysisResult):
        """Render the analysis summary."""
        st.markdown("## 📊 Financial Analysis Summary")
        st.markdown(result.summary)
    
    def _render_insights(self, result: AnalysisResult):
        """Render insights and recommendations."""
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### 💡 Key Insights")
            if result.insights:
                for i, insight in enumerate(result.insights, 1):
                    st.markdown(f"{i}. {insight}")
            else:
                st.info("No specific insights extracted.")
        
        with col2:
            st.markdown("### 🎯 Recommendations")
            if result.recommendations:
                for i, rec in enumerate(result.recommendations, 1):
                    st.markdown(f"{i}. {rec}")
            else:
                st.info("No specific recommendations extracted.")
    
    def _render_charts(self, result: AnalysisResult):
        """Render interactive charts."""
        
        charts_data = result.charts_data
        
        # Expense categories chart
        if charts_data.get('expense_categories'):
            st.markdown("### 💸 Expense Categories")
            fig = px.pie(
                values=list(charts_data['expense_categories'].values()),
                names=list(charts_data['expense_categories'].keys()),
                title="Expense Breakdown by Category"
            )
            st.plotly_chart(fig, use_container_width=True)
        
        # Income sources chart
        if charts_data.get('income_sources'):
            st.markdown("### 💰 Income Sources")
            fig = px.pie(
                values=list(charts_data['income_sources'].values()),
                names=list(charts_data['income_sources'].keys()),
                title="Income Breakdown by Source"
            )
            st.plotly_chart(fig, use_container_width=True)
        
        # Summary bar chart
        if result.statistics:
            st.markdown("### 📊 Financial Summary")
            fig = go.Figure(data=[
                go.Bar(
                    x=['Income', 'Expenses', 'Net'],
                    y=[
                        result.statistics['total_income'],
                        result.statistics['total_expenses'],
                        result.statistics['net_amount']
                    ],
                    marker_color=['green', 'red', 'blue']
                )
            ])
            fig.update_layout(title="Income vs Expenses")
            st.plotly_chart(fig, use_container_width=True)
    
    def _render_statistics(self, result: AnalysisResult):
        """Render key statistics."""
        
        stats = result.statistics
        
        st.markdown("### 📈 Key Statistics")
        
        # Create metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="Total Income",
                value=f"${stats['total_income']:,.2f}",
                delta=None
            )
        
        with col2:
            st.metric(
                label="Total Expenses",
                value=f"${stats['total_expenses']:,.2f}",
                delta=None
            )
        
        with col3:
            st.metric(
                label="Net Amount",
                value=f"${stats['net_amount']:,.2f}",
                delta=f"{stats['net_amount']:+.2f}"
            )
        
        with col4:
            st.metric(
                label="Savings Rate",
                value=f"{stats['savings_rate']:.1f}%",
                delta=None
            )
        
        # File information
        st.markdown("### 📁 File Information")
        st.write(f"**Total Files:** {stats['file_count']}")
        st.write(f"**File Types:** {stats['file_types']}")
    
    def render_instructions(self):
        """Render instructions when no files are uploaded."""
        
        st.markdown("""
        ## 🚀 How to use this app:
        
        1. **Configure AWS credentials** in the sidebar
        2. **Upload your CSV files** using the file uploader in the sidebar
        3. **Wait for analysis** - the AI agent will process your data
        4. **Review results** - get insights about your spending patterns
        
        ## 📋 Supported CSV formats:
        
        **Expense files** should contain columns like:
        - Date, Description, Amount, Category
        
        **Income files** should contain columns like:
        - Date, Description, Amount, Source
        
        **Bank statements** should contain columns like:
        - Date, Description, Amount, Balance, Type
        
        ## 🔧 Setup Requirements:
        
        Make sure you have:
        - AWS credentials configured
        - Access to Amazon Bedrock AgentCore
        - Proper IAM permissions for code interpreter
        
        The app will automatically analyze your data and provide insights!
        """)
        
        # Add a sample data section
        with st.expander("📝 Sample CSV Format"):
            st.markdown("""
            **Expense CSV Example:**
            ```csv
            Date,Description,Amount,Category
            2024-01-15,Grocery Store,-50.00,Food
            2024-01-16,Gas Station,-30.00,Transportation
            2024-01-17,Restaurant,-25.00,Food
            ```
            
            **Income CSV Example:**
            ```csv
            Date,Description,Amount,Source
            2024-01-01,Salary,3000.00,Employer
            2024-01-15,Freelance Work,500.00,Client
            ```
            
            **Bank Statement CSV Example:**
            ```csv
            Date,Description,Amount,Balance,Type
            2024-01-01,Salary,3000.00,5000.00,Credit
            2024-01-02,Grocery Store,-50.00,4950.00,Debit
            ```
            """)
    
    def run(self):
        """Main application loop."""
        
        # Render header
        self.render_header()
        
        # Render sidebar and get inputs
        aws_configured, uploaded_files = self.render_sidebar()
        
        # Main content area
        if uploaded_files and aws_configured:
            # Save uploaded files to temporary directory
            file_paths = self.save_uploaded_files(uploaded_files)
            
            try:
                # Parse files
                with st.spinner("📊 Parsing CSV files..."):
                    parsed_data = self.parse_files(file_paths)
                
                # Analyze data
                with st.spinner("🤖 AI Agent is analyzing your financial data..."):
                    result = self.analyze_data(parsed_data)
                
                # Render results
                self.render_analysis_results(result)
                
            except Exception as e:
                st.error(f"Error during analysis: {str(e)}")
                st.info("Make sure you have proper AWS credentials configured.")
            
            finally:
                # Clean up temporary files
                self.cleanup_temp_files(file_paths)
        
        elif uploaded_files and not aws_configured:
            st.warning("⚠️ Please configure AWS credentials in the sidebar to analyze your files.")
        
        else:
            # Show instructions when no files are uploaded
            self.render_instructions() 
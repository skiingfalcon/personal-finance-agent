# 💰 Personal Finance Agent

A Streamlit application that uses Amazon Bedrock AgentCore Code Interpreter to analyze personal finance data from CSV files. Upload your expense and income CSV files, and let AI analyze your spending patterns, calculate totals, and provide insights.

## 🚀 Features

- **CSV File Upload**: Upload multiple CSV files containing expense and income data
- **AI-Powered Analysis**: Uses Amazon Bedrock AgentCore Code Interpreter for intelligent data analysis
- **Real-time Processing**: Streams analysis results as they're generated
- **Comprehensive Insights**: Provides spending patterns, category breakdowns, and financial summaries
- **Secure**: Runs code in isolated sandbox environments
- **User-friendly Interface**: Clean Streamlit UI with intuitive file upload and results display

## 📋 Prerequisites

### AWS Setup

1. **AWS Account**: You need an AWS account with access to Amazon Bedrock
2. **IAM Permissions**: Your IAM role/user needs the following permissions:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "bedrock-agentcore:CreateCodeInterpreter",
                "bedrock-agentcore:StartCodeInterpreterSession",
                "bedrock-agentcore:InvokeCodeInterpreter",
                "bedrock-agentcore:StopCodeInterpreterSession",
                "bedrock-agentcore:DeleteCodeInterpreter",
                "bedrock-agentcore:ListCodeInterpreters",
                "bedrock-agentcore:GetCodeInterpreter"
            ],
            "Resource": "*"
        },
        {
            "Effect": "Allow",
            "Action": [
                "logs:CreateLogGroup",
                "logs:CreateLogStream",
                "logs:PutLogEvents"
            ],
            "Resource": "arn:aws:logs:*:*:log-group:/aws/bedrock-agentcore/code-interpreter*"
        }
    ]
}
```

3. **AWS Credentials**: Configure your AWS credentials using one of these methods:
   - Environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`)
   - AWS CLI configuration (`aws configure`)
   - IAM roles (if running on EC2)
   - Enter credentials in the app's sidebar

### Python Requirements

- Python 3.11 or higher
- uv package manager (install with: `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Required packages (see `pyproject.toml`)

## 🛠️ Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd personal_finance_agent
   ```

2. **Install dependencies**:
   ```bash
   uv sync
   ```

3. **Configure AWS credentials** (if not already configured):
   ```bash
   aws configure
   ```

## 🚀 Running the Application

### Option 1: Using the launcher script
```bash
uv run python run_app.py
```

### Option 2: Direct Streamlit command
```bash
uv run streamlit run src/personal_finance_agent/app.py
```

The application will be available at `http://localhost:8501`

## 📊 CSV File Format

### Expense Files
Your expense CSV files should contain columns like:
```csv
Date,Description,Amount,Category
2024-01-01,Grocery Store,-120.50,Food
2024-01-02,Gas Station,-45.00,Transportation
2024-01-03,Restaurant,-35.75,Food
```

### Income Files
Your income CSV files should contain columns like:
```csv
Date,Description,Amount,Source
2024-01-01,Salary,3000.00,Employer
2024-01-15,Freelance Work,500.00,Client A
```

**Note**: 
- Use negative amounts for expenses
- Use positive amounts for income
- Include a header row with column names
- Date format: YYYY-MM-DD

## 🎯 How to Use

1. **Configure AWS Credentials**: 
   - If not already configured, enter your AWS credentials in the sidebar
   - Test the connection to ensure everything is working

2. **Upload Files**:
   - Use the file uploader in the sidebar to upload your CSV files
   - You can upload multiple files at once
   - Supported format: CSV files

3. **Analyze Data**:
   - The AI agent will automatically process your files
   - Watch the real-time analysis as it streams
   - Review the comprehensive financial summary

4. **Review Results**:
   - Total expenses and income
   - Category breakdowns
   - Spending patterns and insights
   - Monthly summaries

## 🔧 Configuration

### Environment Variables
You can set these environment variables for configuration:

- `AWS_REGION`: AWS region (default: us-west-2)
- `AWS_ACCESS_KEY_ID`: Your AWS access key
- `AWS_SECRET_ACCESS_KEY`: Your AWS secret key

### Streamlit Secrets
For production deployment, you can use Streamlit secrets:

```toml
# .streamlit/secrets.toml
aws_access_key_id = "your-access-key"
aws_secret_access_key = "your-secret-key"
aws_region = "us-west-2"
```

## 📁 Project Structure

```
personal_finance_agent/
├── src/
│   └── personal_finance_agent/
│       ├── app.py                 # Main Streamlit application
│       ├── config/
│       │   ├── __init__.py
│       │   ├── settings.py        # General settings
│       │   └── aws_config.py      # AWS configuration
│       ├── models/                # Data models
│       ├── agents/                # Agent implementations
│       ├── tools/                 # Custom tools
│       └── utils/                 # Utility functions
├── sample_data/                   # Sample CSV files for testing
├── tests/                         # Test files
├── docs/                          # Documentation
├── scripts/                       # Utility scripts
├── pyproject.toml                 # Project configuration
├── run_app.py                     # Application launcher
└── README.md                      # This file
```

## 🧪 Testing

Sample data files are included in the `sample_data/` directory:
- `expenses.csv`: Sample expense data
- `income.csv`: Sample income data

You can use these files to test the application functionality.

## 🔒 Security

- All code execution happens in isolated sandbox environments
- No sensitive data is stored permanently
- Temporary files are automatically cleaned up
- AWS credentials are handled securely

## 🐛 Troubleshooting

### Common Issues

1. **AWS Credentials Error**:
   - Ensure your AWS credentials are properly configured
   - Check that your IAM role has the required permissions
   - Verify you're in the correct AWS region

2. **Code Interpreter Access Error**:
   - Make sure you have access to Amazon Bedrock AgentCore
   - Verify your IAM permissions include code interpreter actions

3. **Import Errors**:
   - Ensure all dependencies are installed: `uv sync`
   - Check Python version (3.11+ required)

4. **Streamlit Issues**:
   - Clear browser cache
   - Restart the Streamlit server
   - Check for port conflicts

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Amazon Bedrock for providing the AgentCore Code Interpreter
- Streamlit for the web application framework
- Strands SDK for agent orchestration

## 📞 Support

For issues and questions:
1. Check the troubleshooting section
2. Review AWS Bedrock documentation
3. Open an issue on GitHub

---

**Note**: This application requires AWS Bedrock AgentCore access. Make sure you have the necessary permissions and access before running the application.

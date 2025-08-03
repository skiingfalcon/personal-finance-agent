"""AWS Configuration for Personal Finance Agent."""

import os
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from typing import Optional
import streamlit as st


class AWSConfig:
    """AWS configuration and credential management."""
    
    def __init__(self):
        self.region = os.getenv("AWS_REGION", "us-west-2")
        self.session = None
        self.bedrock_client = None
        
    def setup_credentials(self) -> bool:
        """Setup AWS credentials from environment or Streamlit secrets."""
        
        # Check if credentials are already configured
        try:
            # Try to get credentials from environment
            session = boto3.Session()
            session.get_credentials()
            self.session = session
            return True
        except NoCredentialsError:
            pass
        
        # Try to get credentials from Streamlit secrets
        try:
            if hasattr(st, 'secrets') and st.secrets:
                aws_access_key = st.secrets.get("aws_access_key_id")
                aws_secret_key = st.secrets.get("aws_secret_access_key")
                aws_region = st.secrets.get("aws_region", self.region)
                
                if aws_access_key and aws_secret_key:
                    self.session = boto3.Session(
                        aws_access_key_id=aws_access_key,
                        aws_secret_access_key=aws_secret_key,
                        region_name=aws_region
                    )
                    self.region = aws_region
                    return True
        except Exception:
            pass
        
        return False
    
    def get_bedrock_client(self):
        """Get Bedrock client."""
        if not self.session:
            if not self.setup_credentials():
                raise Exception("AWS credentials not configured")
        
        if not self.bedrock_client:
            self.bedrock_client = self.session.client('bedrock-runtime', region_name=self.region)
        
        return self.bedrock_client
    
    def test_connection(self) -> bool:
        """Test AWS connection and permissions."""
        try:
            client = self.get_bedrock_client()
            # Try to list foundation models to test connection
            bedrock_client = self.session.client('bedrock', region_name=self.region)
            response = bedrock_client.list_foundation_models()
            return True
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'AccessDeniedException':
                st.error("Access denied. Please check your IAM permissions.")
            elif error_code == 'UnauthorizedOperation':
                st.error("Unauthorized operation. Please check your credentials.")
            else:
                st.error(f"AWS Error: {str(e)}")
            return False
        except Exception as e:
            st.error(f"Connection error: {str(e)}")
            return False


def setup_aws_credentials():
    """Setup AWS credentials with user input."""
    
    st.sidebar.header("🔐 AWS Configuration")
    
    # Check if credentials are already configured
    config = AWSConfig()
    if config.setup_credentials():
        st.sidebar.success("✅ AWS credentials found")
        if config.test_connection():
            st.sidebar.success("✅ AWS connection successful")
            return True
        else:
            st.sidebar.error("❌ AWS connection failed")
    
    # Manual credential input
    with st.sidebar.expander("🔧 Manual AWS Setup", expanded=True):
        st.markdown("Enter your AWS credentials:")
        
        aws_access_key = st.text_input(
            "AWS Access Key ID",
            type="password",
            help="Your AWS access key ID"
        )
        
        aws_secret_key = st.text_input(
            "AWS Secret Access Key", 
            type="password",
            help="Your AWS secret access key"
        )
        
        aws_region = st.selectbox(
            "AWS Region",
            ["us-west-2", "us-east-1", "eu-west-1"],
            help="Select the AWS region where Bedrock is available"
        )
        
        if st.button("🔗 Test Connection"):
            if aws_access_key and aws_secret_key:
                # Set environment variables
                os.environ["AWS_ACCESS_KEY_ID"] = aws_access_key
                os.environ["AWS_SECRET_ACCESS_KEY"] = aws_secret_key
                os.environ["AWS_REGION"] = aws_region
                
                # Test connection
                config = AWSConfig()
                if config.test_connection():
                    st.success("✅ Connection successful!")
                    return True
                else:
                    st.error("❌ Connection failed. Please check your credentials.")
            else:
                st.error("Please enter both access key and secret key.")
    
    return False


def check_bedrock_permissions():
    """Check if user has required Bedrock permissions."""
    
    required_permissions = [
        "bedrock-agentcore:CreateCodeInterpreter",
        "bedrock-agentcore:StartCodeInterpreterSession", 
        "bedrock-agentcore:InvokeCodeInterpreter",
        "bedrock-agentcore:StopCodeInterpreterSession",
        "bedrock-agentcore:DeleteCodeInterpreter",
        "bedrock-agentcore:ListCodeInterpreters",
        "bedrock-agentcore:GetCodeInterpreter"
    ]
    
    st.sidebar.markdown("### 📋 Required Permissions")
    st.sidebar.markdown("Make sure your IAM role has these permissions:")
    
    for permission in required_permissions:
        st.sidebar.code(permission, language="json")
    
    st.sidebar.markdown("""
    **Also required:**
    ```json
    "logs:CreateLogGroup",
    "logs:CreateLogStream", 
    "logs:PutLogEvents"
    ```
    """) 
"""Base agent class for finance analysis."""

import json
import logging
import os
from typing import Dict, Any, Optional
from strands import Agent, tool
from bedrock_agentcore.tools.code_interpreter_client import code_session

logger = logging.getLogger(__name__)


class BaseFinanceAgent:
    """Base class for finance analysis agents."""
    
    def __init__(self, system_prompt: Optional[str] = None, aws_region: str = "us-west-2"):
        """Initialize the agent with optional custom system prompt."""
        
        self.aws_region = aws_region
        self.system_prompt = system_prompt or self._get_default_system_prompt()
        self.agent = self._create_agent()
    
    def _get_default_system_prompt(self) -> str:
        """Get the default system prompt."""
        return """You are a helpful AI assistant that analyzes financial data.

Your task is to:
1. Read and understand CSV files containing financial data
2. Calculate totals and perform financial analysis
3. Provide insights about spending patterns
4. Generate summaries of financial data

TOOL AVAILABLE:
- execute_python: Run Python code to analyze data and perform calculations

Always provide clear, actionable insights about the financial data."""

    def _create_agent(self) -> Agent:
        """Create and configure the agent with the code execution tool."""
        return Agent(
            tools=[self._execute_python],
            system_prompt=self.system_prompt,
        )
    
    @tool
    def execute_python(self, code: str, description: str = "", files: list = None) -> str:
        """Execute Python code using AgentCore CodeInterpreter - reliable execution with proper output capture and file support"""
        
        if description:
            code = f"# {description}\n{code}"
        
        print(f"\n🔧 Code length: {len(code)}")
        print(f"🔧 Files provided: {len(files) if files else 0}")
        print(f"🔧 Code preview: {code[:200]}...")
        
        try:
            with code_session(self.aws_region) as code_client:
                # Upload files to sandbox if provided
                if files:
                    print(f"📁 Uploading {len(files)} files to sandbox...")
                    files_data = []
                    for file_info in files:
                        files_data.append({
                            "path": file_info.get('filename', 'uploaded_file.csv'),
                            "text": file_info.get('content', '')
                        })
                    
                    # Upload files using writeFiles tool
                    upload_response = code_client.invoke("writeFiles", {"content": files_data})
                    for event in upload_response["stream"]:
                        result = event.get("result", {})
                        if result.get("isError", False):
                            error_content = result.get("content", [{}])
                            error_text = error_content[0].get("text", "Unknown error") if error_content else "Unknown error"
                            print(f"❌ File upload error: {error_text}")
                            return f"File upload failed: {error_text}"
                        else:
                            content = result.get("content", [])
                            for item in content:
                                if item.get("type") == "text":
                                    print(f"✅ File upload: {item.get('text', '')}")
                
                # Execute the code
                response = code_client.invoke("executeCode", {
                    "code": code,
                    "language": "python",
                    "clearContext": False
                })
            
            # Process the response stream to capture all output
            output_parts = []
            
            for event in response["stream"]:
                result = event.get("result", {})
                
                if result.get("isError", False):
                    error_content = result.get("content", [{}])
                    error_text = error_content[0].get("text", "Unknown error") if error_content else "Unknown error"
                    print(f"❌ AgentCore execution error: {error_text}")
                    return f"Error: {error_text}"
                
                # Extract structured content (stdout, stderr)
                structured_content = result.get("structuredContent", {})
                stdout = structured_content.get("stdout", "")
                stderr = structured_content.get("stderr", "")
                
                if stdout:
                    output_parts.append(stdout)
                    print(f"📤 Stdout captured: {len(stdout)} characters")
                if stderr:
                    output_parts.append(f"Errors: {stderr}")
                    print(f"⚠️  Stderr captured: {len(stderr)} characters")
            
            # Combine all output
            final_output = "\n".join(output_parts) if output_parts else "Code executed successfully (no output)"
            
            print(f"✅ AgentCore execution completed - Output length: {len(final_output)}")
            return final_output
                    
        except Exception as e:
            print(f"❌ AgentCore execution error: {str(e)}")
            import traceback
            print(f"📋 Full traceback: {traceback.format_exc()}")
            return f"Execution failed: {str(e)}"
    
    def analyze(self, data: Dict[str, Any]) -> str:
        """Analyze data and return results."""
        raise NotImplementedError("Subclasses must implement analyze method")
    
    def stream_analyze(self, data: Dict[str, Any]):
        """Stream analysis results."""
        raise NotImplementedError("Subclasses must implement stream_analyze method") 
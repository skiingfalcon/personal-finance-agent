"""Personal Finance Agent - Streamlit Application

This application allows users to upload CSV files containing expense and income data,
then uses Amazon Bedrock AgentCore Code Interpreter to analyze and summarize the data.
"""

from personal_finance_agent.ui.streamlit_interface import StreamlitInterface


def main():
    """Main Streamlit application."""
    interface = StreamlitInterface()
    interface.run()


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main() 
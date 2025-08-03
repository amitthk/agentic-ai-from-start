#!/bin/bash

# Quick setup script for Cedarix Agentic AI Course
# This script creates a complete development environment for all sessions

echo "Setting up Cedarix Agentic AI Course Environment..."

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install base dependencies
pip install --upgrade pip

# Session 1: Python Fundamentals
echo "Setting up Session 1..."
cd sessions/session-01-python-fundamentals
pip install -r requirements.txt
cd ../..

# Session 2: LLM APIs
echo "Setting up Session 2..."
cd sessions/session-02-llm-apis
pip install -r requirements.txt
# Create .env file from template
cp .env.example .env
echo "Don't forget to add your OpenAI API key to sessions/session-02-llm-apis/.env"
cd ../..

# Session 3: Agent Architecture
echo "Setting up Session 3..."
cd sessions/session-03-agent-architecture
pip install -r requirements.txt
cd ../..

# Create global requirements.txt for the entire project
echo "Creating global requirements file..."
cat > requirements.txt << EOF
# Core dependencies for Cedarix Agentic AI Course
openai>=1.3.0
langchain>=0.1.0
langchain-community>=0.0.10
langchain-openai>=0.0.5
requests>=2.31.0
aiohttp>=3.9.0
python-dotenv>=1.0.0
fastapi>=0.104.0
uvicorn>=0.24.0
streamlit>=1.28.0
gradio>=4.0.0
chromadb>=0.4.0
pinecone-client>=2.2.0
redis>=5.0.0
prometheus-client>=0.19.0
tenacity>=8.2.0
pytest>=7.4.0
black>=23.0.0
flake8>=6.0.0
typing-extensions>=4.8.0
numpy>=1.24.0
pandas>=2.0.0
scikit-learn>=1.3.0
docker>=6.1.0
kubernetes>=28.1.0
EOF

# Install all dependencies
pip install -r requirements.txt

echo ""
echo "✅ Environment setup complete!"
echo ""
echo "Next steps:"
echo "1. Activate the virtual environment: source venv/bin/activate"
echo "2. Add your OpenAI API key to sessions/session-02-llm-apis/.env"
echo "3. Start with Session 1: cd sessions/session-01-python-fundamentals"
echo "4. Run the examples: python python_essentials.py"
echo ""
echo "Course structure created by Cedarix Pte. Ltd."
echo "Happy learning! 🚀"

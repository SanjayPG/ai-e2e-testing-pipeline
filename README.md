# 🎭 E2E Testing Pipeline Application

A comprehensive, AI-powered end-to-end testing pipeline that automates the entire process from requirements analysis to test execution with Playwright.

![Pipeline Status](https://img.shields.io/badge/Pipeline-Operational-green)
![Tests](https://img.shields.io/badge/Tests-Passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-blue)

## ✨ Features

- 🤖 **AI-Powered Test Generation**: Intelligent test case creation from natural language requirements
- 📝 **BDD Integration**: Automatic Gherkin feature file generation
- 🎯 **Playwright Automation**: Robust browser test execution with screenshots and videos
- 📊 **Real-time Monitoring**: Live WebSocket updates during pipeline execution
- 📁 **Comprehensive Reporting**: Professional HTML reports with embedded media
- 🔄 **Full Pipeline Automation**: End-to-end workflow from requirements to results
- 💾 **Download Center**: Easy access to all generated artifacts and reports

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend      │    │   Backend API   │    │   AI Agents     │
│   (React)       │◄──►│   (FastAPI)     │◄──►│   (Specialized) │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐
                       │   Playwright    │
                       │   Test Engine   │
                       └─────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Node.js 16+
- Git

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/SanjayPG/ai-e2e-testing-pipeline.git
   cd ai-e2e-testing-pipeline
   ```

2. **Backend Setup**
   ```bash
   # Create virtual environment
   python -m venv .venv
   
   # Activate virtual environment
   # Windows:
   .venv\Scripts\activate
   # Linux/Mac:
   source .venv/bin/activate
   
   # Install dependencies
   pip install -r requirements.txt
   ```

3. **Frontend Setup**
   ```bash
   cd frontend
   npm install
   cd ..
   ```

4. **Environment Configuration**
   ```bash
   # Copy example environment file
   cp .env.example .env
   
   # Edit .env with your configuration
   # Add your OpenAI API key and other settings
   ```

5. **Start the Application**
   ```bash
   # Windows
   start-app.bat
   
   # Linux/Mac (create start-app.sh)
   chmod +x start-app.sh && ./start-app.sh
   ```

6. **Access the Application**
   - 🌐 **Frontend**: http://localhost:3000
   - 🔧 **Backend API**: http://localhost:8000
   - 📚 **API Docs**: http://localhost:8000/docs

## 🔄 Pipeline Stages

| Stage | Description | Output |
|-------|-------------|---------|
| 1️⃣ **Requirements Analysis** | AI analyzes user requirements | Structured requirements document |
| 2️⃣ **Test Case Generation** | Creates comprehensive test scenarios | Detailed test cases with steps |
| 3️⃣ **Gherkin Generation** | Converts test cases to BDD format | `.feature` files |
| 4️⃣ **JavaScript Generation** | Creates Playwright test scripts | `.spec.js` files |
| 5️⃣ **Test Execution** | Runs tests with full reporting | HTML reports, screenshots, videos |

## 📡 API Reference

### Core Endpoints
```http
POST   /api/v1/pipeline/execute          # Execute full pipeline
GET    /api/v1/pipeline/status/{id}      # Get execution status
GET    /api/v1/downloads/stage/{id}/{stage}  # Download results
WebSocket /ws/pipeline/{id}              # Real-time updates
```

### Download Endpoints
```http
GET /api/v1/downloads/test_cases/{id}/test-cases.txt
GET /api/v1/downloads/gherkin/{id}/features.feature
GET /api/v1/downloads/results/{id}/test-results.zip
```

## 🛠️ Development

### Backend Development
```bash
# Install development dependencies
pip install -r requirements.txt

# Run with hot reload
uvicorn src.main:app --reload --port 8000

# Run tests
pytest tests/ -v

# Check code coverage
pytest --cov=src tests/
```

### Frontend Development
```bash
cd frontend

# Start development server
npm start

# Run tests
npm test

# Build for production
npm run build
```

### Code Quality
```bash
# Format code
black src/
prettier --write frontend/src/

# Lint code
flake8 src/
npm run lint
```

## 🧪 Testing

### Running Tests
```bash
# Backend tests
pytest tests/ -v --cov=src

# Frontend tests
cd frontend && npm test

# E2E tests
npm run test:e2e
```

### Test Structure
```
tests/
├── unit/           # Unit tests
├── integration/    # Integration tests
├── e2e/           # End-to-end tests
└── fixtures/      # Test data
```

## 📊 Monitoring & Logging

- **Real-time Updates**: WebSocket connections for live progress
- **Comprehensive Logging**: Structured logging with operation tracking
- **Error Handling**: Graceful error recovery and reporting
- **Performance Metrics**: Execution time and resource usage tracking

## 🔧 Configuration

### Environment Variables
```bash
# Database
DATABASE_URL=sqlite:///./test.db

# Security
SECRET_KEY=your-secret-key-here

# AI Integration
OPENAI_API_KEY=your-openai-api-key

# Application
DEBUG=false
LOG_LEVEL=INFO
```

### Advanced Configuration
- **Agent Settings**: Customize AI agent behavior
- **Test Execution**: Configure Playwright settings
- **Download Options**: Set retention policies
- **WebSocket**: Configure connection limits

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/amazing-feature`)
3. **Commit** your changes (`git commit -m 'Add amazing feature'`)
4. **Push** to the branch (`git push origin feature/amazing-feature`)
5. **Open** a Pull Request

### Development Guidelines
- Follow PEP 8 for Python code
- Use ESLint/Prettier for JavaScript
- Write tests for new features
- Update documentation

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Playwright Team** - For the excellent testing framework
- **FastAPI** - For the high-performance web framework
- **React Community** - For the frontend framework
- **OpenAI** - For AI capabilities

## 📞 Support

- 🐛 **Issues**: [GitHub Issues](https://github.com/SanjayPG/ai-e2e-testing-pipeline/issues)
- 📖 **Documentation**: Check the `/docs` folder for detailed guides
- 💬 **Discussions**: Use GitHub Discussions for questions

---

<div align="center">
  <strong>Built with ❤️ for the testing community</strong>
</div>
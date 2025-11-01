# Complete Setup Guide

This guide provides detailed, step-by-step instructions for setting up the LinkedIn Hook Analysis Pipeline from scratch.

## 📋 Prerequisites

### System Requirements
- **Python**: Version 3.8 or higher
- **RAM**: Minimum 4GB (8GB+ recommended for large datasets)
- **Storage**: At least 2GB free space
- **Internet**: Stable connection for API access
- **Operating System**: Windows 10+, macOS 10.14+, or Linux Ubuntu 18.04+

### Required Accounts
1. **Google Cloud Platform** (for Google Sheets API)
2. **Pinecone** (for vector database)
3. **HuggingFace** (optional, for private models)

## 🔧 Step 1: Python Environment Setup

### 1.1 Install Python
**Windows:**
1. Download Python from [python.org](https://www.python.org/downloads/)
2. Run installer and check \"Add Python to PATH\"
3. Verify: `python --version`

**macOS:**
```bash
# Using Homebrew (recommended)
brew install python

# Or download from python.org
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv
```

### 1.2 Create Project Directory
```bash
mkdir linkedin-hook-analyzer
cd linkedin-hook-analyzer
```

### 1.3 Create Virtual Environment
```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\\Scripts\\activate
# macOS/Linux:
source venv/bin/activate

# Verify activation (should show (venv) in prompt)
which python
```

### 1.4 Install Dependencies
```bash
# Download the project files first, then:
pip install --upgrade pip
pip install -r requirements.txt
```

## 🌐 Step 2: Google Cloud Platform Setup

### 2.1 Create Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click \"New Project\"
3. Enter project name: \"LinkedIn Hook Analyzer\"
4. Click \"Create\"
5. Select your new project from the dropdown

### 2.2 Enable Required APIs
1. Go to \"APIs & Services\" > \"Library\"
2. Search and enable these APIs:
   - **Google Sheets API**
   - **Google Drive API**

### 2.3 Create Service Account
1. Go to \"APIs & Services\" > \"Credentials\"
2. Click \"Create Credentials\" > \"Service Account\"
3. Enter details:
   - **Name**: `linkedin-analyzer-service`
   - **Description**: `Service account for LinkedIn Hook Analyzer`
4. Click \"Create and Continue\"
5. Skip role assignment (click \"Continue\")
6. Click \"Done\"

### 2.4 Generate Service Account Key
1. In \"Credentials\", click on your service account email
2. Go to \"Keys\" tab
3. Click \"Add Key\" > \"Create New Key\"
4. Choose \"JSON\" format
5. Click \"Create\" - file will download automatically
6. **Important**: Move this file to your project directory and rename to `service-account-key.json`

### 2.5 Prepare Your Google Sheet
1. Create or open your LinkedIn data Google Sheet
2. Ensure it has these exact column headers:
   ```
   Hook_Text | Impressions | Reactions | Comments | Date | Post_URL
   ```
3. Add some sample data for testing
4. **Share the sheet**:
   - Click \"Share\" button
   - Add the service account email (found in your JSON file under \"client_email\")
   - Give \"Viewer\" access
   - Click \"Send\"

### 2.6 Get Your Sheet ID
From your Google Sheet URL:
```
https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit
```
The Sheet ID is: `1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms`

## 📊 Step 3: Pinecone Setup

### 3.1 Create Pinecone Account
1. Go to [Pinecone.io](https://www.pinecone.io/)
2. Sign up for a free account
3. Verify your email address

### 3.2 Create an Index
1. In Pinecone dashboard, click \"Create Index\"
2. Enter configuration:
   - **Index Name**: `linkedin-hooks`
   - **Dimensions**: `300`
   - **Metric**: `cosine`
   - **Cloud Provider**: `AWS`
   - **Region**: `us-east-1` (or closest to you)
3. Click \"Create Index\"

### 3.3 Get API Credentials
1. In Pinecone dashboard, go to \"API Keys\"
2. Copy your **API Key**
3. Note your **Environment** (shown in dashboard)

## 🤗 Step 4: HuggingFace Setup (Optional)

### 4.1 Create Account
1. Go to [HuggingFace.co](https://huggingface.co/)
2. Sign up for a free account

### 4.2 Generate Access Token
1. Go to Settings > Access Tokens
2. Click \"New Token\"
3. Enter name: \"LinkedIn Analyzer\"
4. Select \"Read\" permission
5. Click \"Generate\"
6. Copy the token

## ⚙️ Step 5: Environment Configuration

### 5.1 Create Environment File
```bash
cp .env.example .env
```

### 5.2 Configure Environment Variables
Edit `.env` file with your actual values:

```env
# Google Sheets API Configuration
GOOGLE_SERVICE_ACCOUNT_FILE=./service-account-key.json
GOOGLE_SHEETS_ID=your_actual_sheet_id_here

# Pinecone Configuration
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_ENVIRONMENT=your_pinecone_environment_here
PINECONE_INDEX_NAME=linkedin-hooks

# HuggingFace Configuration (optional)
HUGGINGFACE_TOKEN=your_huggingface_token_here

# Processing Configuration (adjust as needed)
BATCH_SIZE=100
MAX_RETRIES=3
RATE_LIMIT_DELAY=1.0
FOLLOWER_COUNT=3200

# Logging Configuration
LOG_LEVEL=INFO
LOG_FILE=logs/pipeline.log
```

### 5.3 Create Logs Directory
```bash
mkdir logs
```

## ✅ Step 6: Testing Your Setup

### 6.1 Test Google Sheets Connection
```bash
python main.py test-connections
```

If successful, you should see:
```
✅ Google Sheets connection successful
✅ Pinecone connection successful
All connection tests passed!
```

### 6.2 Test Pipeline with Sample Data
```bash
python main.py run-pipeline
```

### 6.3 Test Search Functionality
```bash
python main.py search-hooks --query \"productivity\" --top-k 3
```

## 🐛 Troubleshooting Setup Issues

### Common Error Solutions

#### \"Service account file not found\"
```bash
# Check file path and name
ls -la service-account-key.json
# Ensure file is in project root directory
```

#### \"Permission denied\" for Google Sheets
1. Verify service account email in sharing settings
2. Check that service account has \"Viewer\" access
3. Ensure Sheet ID is correct

#### \"Pinecone authentication failed\"
1. Verify API key in `.env` file
2. Check environment name (case-sensitive)
3. Ensure index exists in Pinecone dashboard

#### \"Module not found\" errors
```bash
# Ensure virtual environment is activated
source venv/bin/activate  # macOS/Linux
# or
venv\\Scripts\\activate  # Windows

# Reinstall dependencies
pip install -r requirements.txt
```

#### \"CUDA out of memory\" during embedding generation
Add to `.env`:
```env
EMBEDDING_DEVICE=cpu
EMBEDDING_BATCH_SIZE=16
```

#### Rate limiting issues
Add to `.env`:
```env
RATE_LIMIT_DELAY=2.0
BATCH_SIZE=50
```

### Debug Mode
Enable detailed logging:
```env
LOG_LEVEL=DEBUG
```

Then check logs:
```bash
tail -f logs/pipeline.log
```

## 🎯 Step 7: Validation Checklist

Before proceeding with production use, verify:

- [ ] Google Sheets API connection works
- [ ] Service account can access your sheet
- [ ] Pinecone index is created and accessible
- [ ] Sample data processes successfully
- [ ] Embeddings generate without errors
- [ ] Vector search returns results
- [ ] All environment variables are set correctly
- [ ] Logs are being created in `logs/` directory

## 📱 Step 8: Optional Mobile/Remote Access

### 8.1 Cloud Deployment Considerations
If deploying to cloud (AWS, GCP, Azure):
- Store service account key securely (not in code)
- Use environment variables for all secrets
- Consider using cloud-native embedding services
- Monitor costs for Pinecone usage

### 8.2 Jupyter Notebook Setup
For interactive analysis:
```bash
pip install jupyter
jupyter notebook
```

Create a new notebook and test:
```python
import sys
sys.path.append('./src')

from main import LinkedInHookPipeline
pipeline = LinkedInHookPipeline()
pipeline.test_connections()
```

## 🔄 Step 9: Ongoing Maintenance

### Daily Operations
- Monitor log files for errors
- Check Pinecone usage dashboard
- Verify data processing completeness

### Weekly Maintenance
- Review performance metrics
- Update batch sizes if needed
- Clean old log files

### Monthly Updates
- Update Python dependencies
- Review API usage and costs
- Update documentation if needed

## 🆘 Getting Help

If you encounter issues not covered here:

1. **Check logs**: `tail -f logs/pipeline.log`
2. **Enable debug mode**: Set `LOG_LEVEL=DEBUG`
3. **Verify all APIs are enabled** in Google Cloud Console
4. **Check API quotas** in respective dashboards
5. **Review error messages** carefully - they often contain specific solutions

## 🚀 Next Steps

Once setup is complete:
1. Review the main README.md for usage examples
2. Explore example queries in `examples/query_examples.py`
3. Try advanced analytics in `examples/advanced_analytics.py`
4. Customize configuration for your specific needs
5. Set up monitoring and alerting for production use

Congratulations! Your LinkedIn Hook Analysis Pipeline is now ready for use.
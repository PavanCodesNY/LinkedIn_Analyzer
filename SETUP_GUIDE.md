# Complete Setup Guide - LinkedIn Hook Analysis Pipeline

This guide provides step-by-step instructions to get your LinkedIn Hook Analysis Pipeline fully operational with the three-tier architecture.

## 🚀 Quick Setup Checklist

- [ ] **Google Sheets API** - Service account and sheet access
- [ ] **MongoDB** - Local installation or Atlas cloud setup
- [ ] **Pinecone** - Vector database for similarity search
- [ ] **HuggingFace** - Token for embedding model access
- [ ] **Environment Configuration** - All API keys and settings
- [ ] **Test Connections** - Verify everything works

---

## 📋 Prerequisites

### System Requirements
- **Python 3.8+**
- **4GB+ RAM** (for embedding generation)
- **MongoDB 4.0+** (local or cloud)
- **Internet connection** for API access

---

## 🔑 API Keys & Services Setup

### 1. Google Sheets API Setup

#### Step 1: Create Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click "Select a project" → "New Project"
3. Enter project name: `linkedin-hook-analyzer`
4. Click "Create"

#### Step 2: Enable APIs
1. In the Google Cloud Console, go to "APIs & Services" → "Library"
2. Search and enable:
   - **Google Sheets API**
   - **Google Drive API**

#### Step 3: Create Service Account
1. Go to "APIs & Services" → "Credentials"
2. Click "Create Credentials" → "Service Account"
3. Enter details:
   - **Service account name**: `linkedin-analyzer`
   - **Service account ID**: `linkedin-analyzer`
   - **Description**: `Service account for LinkedIn hook analysis`
4. Click "Create and Continue"
5. Skip role assignment (click "Continue")
6. Click "Done"

#### Step 4: Generate JSON Key
1. Click on the created service account
2. Go to "Keys" tab
3. Click "Add Key" → "Create new key"
4. Select "JSON" format
5. Click "Create" - the JSON file will download
6. **Save this file securely** as `service-account-key.json`

#### Step 5: Share Google Sheet
1. Open your Google Sheet with LinkedIn data
2. Click "Share" button (top right)
3. Add the service account email (found in the JSON file under `client_email`)
4. Grant "Editor" permissions
5. Click "Send"

#### Step 6: Get Sheet ID
1. From your Google Sheet URL: `https://docs.google.com/spreadsheets/d/SHEET_ID/edit`
2. Copy the `SHEET_ID` part (long alphanumeric string)

**✅ Google Sheets Setup Complete**
- Service account JSON file downloaded
- Sheet shared with service account
- Sheet ID copied

---

### 2. MongoDB Setup

Choose **Option A** (Local) or **Option B** (Cloud):

#### Option A: Local MongoDB Installation

**macOS (Homebrew):**
```bash
# Install MongoDB
brew tap mongodb/brew
brew install mongodb-community@7.0

# Start MongoDB service
brew services start mongodb/brew/mongodb-community

# Verify installation
mongosh --eval "db.adminCommand('ismaster')"
```

**Ubuntu/Debian:**
```bash
# Import MongoDB public key
wget -qO - https://www.mongodb.org/static/pgp/server-7.0.asc | sudo apt-key add -

# Add MongoDB repository
echo "deb [ arch=amd64,arm64 ] https://repo.mongodb.org/apt/ubuntu jammy/mongodb-org/7.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-7.0.list

# Install MongoDB
sudo apt update
sudo apt install -y mongodb-org

# Start MongoDB
sudo systemctl start mongod
sudo systemctl enable mongod

# Verify installation
mongosh --eval "db.adminCommand('ismaster')"
```

**Windows:**
1. Download MongoDB Community Server from [MongoDB Download Center](https://www.mongodb.com/try/download/community)
2. Run the installer with default settings
3. MongoDB will start automatically as a Windows service

**Local MongoDB Connection String:**
```
mongodb://localhost:27017
```

#### Option B: MongoDB Atlas (Cloud)

1. **Sign up**: Go to [MongoDB Atlas](https://www.mongodb.com/atlas)
2. **Create cluster**:
   - Click "Build a Database"
   - Choose "Shared" (Free tier)
   - Select cloud provider and region
   - Click "Create Cluster"
3. **Create database user**:
   - Go to "Database Access"
   - Click "Add New Database User"
   - Choose "Password" authentication
   - Username: `linkedin-analyzer`
   - Generate secure password (save it!)
   - Database User Privileges: "Read and write to any database"
   - Click "Add User"
4. **Configure network access**:
   - Go to "Network Access"
   - Click "Add IP Address"
   - Choose "Add Current IP Address" or "Allow Access from Anywhere" (0.0.0.0/0)
   - Click "Confirm"
5. **Get connection string**:
   - Go to "Database" → Click "Connect" on your cluster
   - Choose "Connect your application"
   - Copy the connection string
   - Replace `<password>` with your actual password

**Atlas Connection String Example:**
```
mongodb+srv://linkedin-analyzer:YOUR_PASSWORD@cluster0.abc123.mongodb.net/
```

**✅ MongoDB Setup Complete**
- MongoDB running (local or cloud)
- Connection string ready
- Database accessible

---

### 3. Pinecone Setup

#### Step 1: Create Pinecone Account
1. Go to [Pinecone](https://www.pinecone.io/)
2. Sign up for free account
3. Verify your email

#### Step 2: Create Index
1. In Pinecone console, click "Create Index"
2. Configure index:
   - **Name**: `linkedin-hooks`
   - **Dimensions**: `300` (for EmbeddingGemma-300m)
   - **Metric**: `cosine`
   - **Cloud**: `AWS` (recommended)
   - **Region**: Choose closest to your location
3. Click "Create Index"

#### Step 3: Get API Credentials
1. Go to "API Keys" in sidebar
2. Copy your **API Key**
3. Note your **Environment** (shown in the index details)

**✅ Pinecone Setup Complete**
- Index created with correct dimensions
- API key and environment noted

---

### 4. HuggingFace Setup

#### Step 1: Create Account
1. Go to [HuggingFace](https://huggingface.co/)
2. Create free account
3. Verify email

#### Step 2: Generate Access Token
1. Click your profile → "Settings"
2. Go to "Access Tokens"
3. Click "New token"
4. Name: `linkedin-analyzer`
5. Type: "Read"
6. Click "Generate"
7. **Copy and save the token**

**✅ HuggingFace Setup Complete**
- Account created
- Access token generated

---

## 🔧 Project Installation & Configuration

### Step 1: Clone and Setup Project
```bash
# Clone repository
git clone <your-repo-url>
cd Cliqk_LinkedIn_Analyzer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Place Service Account File
```bash
# Move your downloaded Google service account JSON file to project root
mv ~/Downloads/service-account-key.json ./service-account-key.json
```

### Step 3: Create Environment File
```bash
# Copy example environment file
cp .env.example .env
```

### Step 4: Configure Environment Variables

Edit `.env` file with your API keys and settings:

```env
# =============================================================================
# GOOGLE SHEETS CONFIGURATION
# =============================================================================
GOOGLE_SERVICE_ACCOUNT_FILE=./service-account-key.json
GOOGLE_SHEETS_ID=YOUR_GOOGLE_SHEET_ID_HERE

# =============================================================================
# MONGODB CONFIGURATION
# =============================================================================
# For Local MongoDB:
MONGODB_URI=mongodb://localhost:27017
# For MongoDB Atlas:
# MONGODB_URI=mongodb+srv://linkedin-analyzer:YOUR_PASSWORD@cluster0.abc123.mongodb.net/

MONGODB_DATABASE=linkedin_hooks
MONGODB_CONNECTION_TIMEOUT=5000
MONGODB_SERVER_SELECTION_TIMEOUT=5000
MONGODB_MAX_POOL_SIZE=50

# =============================================================================
# PINECONE CONFIGURATION
# =============================================================================
PINECONE_API_KEY=YOUR_PINECONE_API_KEY_HERE
PINECONE_ENVIRONMENT=YOUR_PINECONE_ENVIRONMENT_HERE
PINECONE_INDEX_NAME=linkedin-hooks

# =============================================================================
# EMBEDDING MODEL CONFIGURATION
# =============================================================================
EMBEDDING_MODEL_NAME=google/embeddinggemma-300m
EMBEDDING_MAX_LENGTH=512
EMBEDDING_BATCH_SIZE=32
EMBEDDING_DEVICE=auto
HUGGINGFACE_TOKEN=YOUR_HUGGINGFACE_TOKEN_HERE

# =============================================================================
# PROCESSING CONFIGURATION
# =============================================================================
BATCH_SIZE=100
FOLLOWER_COUNT=3200
MAX_RETRIES=3
RATE_LIMIT_DELAY=1.0

# =============================================================================
# PIPELINE OPERATION MODE
# =============================================================================
# Options: full, incremental, resync
OPERATION_MODE=incremental
# Set to true to bypass MongoDB (original Google Sheets → Pinecone flow)
LEGACY_MODE=false

# =============================================================================
# LOGGING CONFIGURATION
# =============================================================================
LOG_LEVEL=INFO
```

**⚠️ Replace ALL placeholder values:**
- `YOUR_GOOGLE_SHEET_ID_HERE`
- `YOUR_PASSWORD` (for MongoDB Atlas)
- `YOUR_PINECONE_API_KEY_HERE`
- `YOUR_PINECONE_ENVIRONMENT_HERE`
- `YOUR_HUGGINGFACE_TOKEN_HERE`

---

## 📊 Google Sheet Data Requirements

Your Google Sheet **MUST** contain these columns (exact names in this exact order):

| Column Name | Required | Description | Example |
|-------------|----------|-------------|---------|
| `Date` | ✅ Yes | Post publication date | 2025-08-09 00:00:00 |
| `Hook_Text (First 2 lines)` | ✅ Yes | LinkedIn post hook text (can be multi-line, quotes optional) | "The most handsome man in SF liked my post\n\nChungin Lee, CEO of Cluely..." |
| `Impressions` | ✅ Yes | Number of post impressions | 72370 |
| `Reactions` | ❌ No | Number of reactions | 188 |
| `Comments` | ❌ No | Number of comments | 59 |
| `Post_URL` | ✅ Yes | LinkedIn post URL | https://www.linkedin.com/posts/pavankumarny_... |

**Column Requirements:**
- Column names are **case-sensitive** and must match exactly
- `Hook_Text (First 2 lines)` can contain multi-line text with line breaks
- Surrounding quotes in hook text are automatically removed
- `Impressions` can contain commas (will be cleaned automatically)
- `Reactions` and `Comments` default to 0 if missing
- `Post_URL` is used for deduplication - must be unique
- Date format: YYYY-MM-DD HH:MM:SS or YYYY-MM-DD
- Additional columns are allowed but ignored

**Sample Row Format:**
```
2025-08-09 00:00:00 | "The most handsome man in SF liked my post

Chungin Lee, CEO of Cluely - the most hyped startup - liked my post yesterday" | 72370 | 188 | 59 | https://www.linkedin.com/posts/pavankumarny_the-most-handsome-man-in-sf-liked-my-post-activity-7360079896628400129-Q46i?utm_source=social_share_send&utm_medium=member_desktop_web&rcm=ACoAAEKrCa0BjRIjnAdcqzndPl3tKlrfRSyb2kY
```

---

## ✅ Testing Your Setup

### Step 1: Test All Connections
```bash
python main.py test-connections
```

**Expected Output:**
```
✅ Google Sheets: Connected successfully
✅ MongoDB: Connected successfully
✅ Pinecone: Connected successfully
✅ Embedding Model: Loaded successfully
All connections are working!
```

### Step 2: Check Configuration
```bash
python main.py show-config
```

**Verify:**
- All API keys are masked but present
- MongoDB URI shows correct format
- Pinecone index name matches your setup
- Embedding model is "google/embeddinggemma-300m"

### Step 3: Run Pipeline Status Check
```bash
python main.py show-pipeline-status
```

**Expected Output:**
```
Pipeline Status: Ready
MongoDB: Connected
Pinecone: Connected
Collections: Created and indexed
```

### Step 4: Test with Sample Data
```bash
# Run incremental pipeline (safe for testing)
python main.py run-pipeline

# Check statistics
python main.py show-stats
```

---

## 🔧 Troubleshooting Common Issues

### Google Sheets Issues

**Error: "Failed to authenticate with Google Sheets API"**
```bash
# Check file path
ls -la service-account-key.json

# Verify JSON format
python -c "import json; json.load(open('service-account-key.json'))"

# Check sheet sharing
# Ensure service account email from JSON has Editor access to your sheet
```

### MongoDB Issues

**Error: "Failed to connect to MongoDB"**
```bash
# For local MongoDB - check if running
brew services list | grep mongodb  # macOS
systemctl status mongod           # Linux

# Test connection manually
mongosh "mongodb://localhost:27017"

# For MongoDB Atlas - verify connection string
python -c "
from pymongo import MongoClient
client = MongoClient('YOUR_MONGODB_URI')
print(client.admin.command('ping'))
"
```

### Pinecone Issues

**Error: "Failed to connect to Pinecone"**
```bash
# Test API key manually
python -c "
import pinecone
pinecone.init(api_key='YOUR_API_KEY', environment='YOUR_ENV')
print('Pinecone connection successful')
"

# Check index exists
python main.py show-stats
```

### HuggingFace Issues

**Error: "Failed to load embedding model"**
```bash
# Test token manually
python -c "
from huggingface_hub import HfApi
api = HfApi(token='YOUR_TOKEN')
print('HuggingFace token valid')
"

# Test model loading
python -c "
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('google/embeddinggemma-300m')
print('Model loaded successfully')
"
```

---

## 🚀 First Run Workflow

### Step 1: Initial Setup
```bash
# Ensure all connections work
python main.py test-connections

# Create Pinecone index if needed
python main.py setup-pinecone --create-index
```

### Step 2: First Data Sync
```bash
# Run three-tier pipeline for first time
python main.py run-pipeline

# This will:
# 1. Extract data from Google Sheets → MongoDB
# 2. Process data and calculate metrics
# 3. Generate embeddings using google/embeddinggemma-300m
# 4. Upload vectors to Pinecone
```

### Step 3: Verify Success
```bash
# Check statistics
python main.py show-stats

# Test search functionality
python main.py search-hooks --query "productivity tips" --top-k 5

# Check pipeline status
python main.py show-pipeline-status
```

---

## 🔄 Daily Operations

### Incremental Processing (Recommended)
```bash
# Process only new posts from Google Sheets
python main.py run-pipeline
```

### Full Reprocessing
```bash
# Reprocess all data
python main.py run-resync
```

### MongoDB Management
```bash
# Check MongoDB status
python main.py mongodb-status

# View processing candidates
python main.py mongodb-candidates --limit 10

# Reset processing status if needed
python main.py mongodb-reset-status
```

---

## 📁 File Checklist

Ensure these files exist in your project:

```
Cliqk_LinkedIn_Analyzer/
├── .env                          # ✅ Your API keys and configuration
├── service-account-key.json      # ✅ Google service account credentials
├── main.py                       # ✅ Main application (should exist)
├── requirements.txt              # ✅ Dependencies (should exist)
├── config/settings.py            # ✅ Configuration (should exist)
├── src/                          # ✅ Source code (should exist)
└── logs/                         # ✅ Will be created automatically
```

---

## 🔒 Security Best Practices

### API Key Security
- **Never commit** `.env` file to version control
- **Store backups** of API keys securely (password manager)
- **Rotate keys** periodically
- **Use environment variables** in production

### MongoDB Security
- **Use strong passwords** for MongoDB Atlas
- **Limit IP access** in MongoDB Atlas network settings
- **Regular backups** of important data
- **Monitor usage** and set up alerts

### Google Sheets Security
- **Limit service account permissions** to specific sheets only
- **Regular audit** of shared sheets
- **Use separate service accounts** for different projects

---

## 🎯 Success Verification

Your setup is complete when:

- [ ] ✅ `python main.py test-connections` shows all green
- [ ] ✅ `python main.py run-pipeline` completes without errors
- [ ] ✅ `python main.py show-stats` shows data in both MongoDB and Pinecone
- [ ] ✅ `python main.py search-hooks --query "test" --top-k 3` returns results
- [ ] ✅ All API services are accessible and responding
- [ ] ✅ Embedding model "google/embeddinggemma-300m" loads successfully

---

## 🆘 Support

If you encounter issues:

1. **Check logs**: `tail -f logs/pipeline.log`
2. **Enable debug mode**: Set `LOG_LEVEL=DEBUG` in `.env`
3. **Verify configuration**: `python main.py show-config`
4. **Test individual components** before running full pipeline
5. **Check API service status** pages
6. **Review this guide** for missed steps

---

## 🔗 Quick Reference

### Essential Commands
```bash
# Test everything
python main.py test-connections

# Run pipeline
python main.py run-pipeline

# Check status
python main.py show-stats

# Search hooks
python main.py search-hooks --query "your query" --top-k 5

# MongoDB status
python main.py mongodb-status
```

### Important Files
- `.env` - All your configuration
- `service-account-key.json` - Google Sheets access
- `logs/pipeline.log` - Application logs

### Model Confirmation
The system uses **google/embeddinggemma-300m** from HuggingFace for generating 300-dimensional embeddings, perfect for the configured Pinecone index.

---

**🎉 Your LinkedIn Hook Analysis Pipeline is now ready to use!**
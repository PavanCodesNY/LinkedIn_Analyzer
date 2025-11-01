# LinkedIn Hook Analysis Pipeline

A complete, production-ready three-tier system for extracting LinkedIn post data from Google Sheets, storing it in MongoDB for persistent management, processing it with advanced metrics calculation, generating embeddings using Google's EmbeddingGemma-300m model, and storing vectors in Pinecone for similarity search and analysis.

## 🏗️ Three-Tier Architecture

**Tier 1: Data Extraction** → Google Sheets API integration
**Tier 2: Data Storage** → MongoDB for persistent data management
**Tier 3: Vector Storage** → Pinecone for similarity search and analysis

**Data Flow**: `Google Sheets → MongoDB → Processing → Pinecone`

## 🚀 Features

- **Three-Tier Architecture**: Google Sheets → MongoDB → Pinecone data flow with persistent storage
- **Data Extraction**: Seamless integration with Google Sheets API for automated data retrieval
- **MongoDB Integration**: Persistent data storage with incremental processing and data deduplication
- **Advanced Analytics**: Comprehensive engagement metrics calculation including engagement rate, performance score, and follower multipliers
- **AI-Powered Embeddings**: Uses Google's EmbeddingGemma-300m model optimized for retrieval tasks
- **Vector Search**: Pinecone integration for fast similarity search and clustering analysis
- **Incremental Processing**: Supports full, incremental, and resync operation modes
- **Data Synchronization**: Cross-system sync tracking between MongoDB and Pinecone
- **Production Ready**: Comprehensive error handling, logging, monitoring, and retry mechanisms
- **CLI Interface**: Easy-to-use command-line interface for all operations including MongoDB management
- **Backwards Compatibility**: Legacy mode support for direct Google Sheets to Pinecone processing
- **Modular Architecture**: Clean, maintainable code structure with separate modules for each functionality

## 📋 Requirements

### Data Schema
Your Google Sheet must contain the following columns in this exact order:
- `Date`: Post publication date
- `Hook_Text (First 2 lines)`: The LinkedIn post hook text
- `Impressions`: Number of post impressions (commas will be automatically removed)
- `Reactions`: Number of reactions (defaults to 0 if missing)
- `Comments`: Number of comments (defaults to 0 if missing)
- `Post_URL`: URL to the LinkedIn post

### System Requirements
- Python 3.8 or higher
- 4GB+ RAM (for embedding generation)
- MongoDB 4.0+ (local or cloud instance)
- Internet connection for API access

## 🛠️ Installation

### 1. Clone the Repository
```bash
git clone <your-repo-url>
cd Cliqk_LinkedIn_Analyzer
```

### 2. Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\\Scripts\\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. MongoDB Setup
Install and configure MongoDB:

**Option A: Local MongoDB**
```bash
# macOS with Homebrew
brew install mongodb-community
brew services start mongodb-community

# Ubuntu/Debian
sudo apt install mongodb
sudo systemctl start mongodb

# Windows - Download from https://www.mongodb.com/try/download/community
```

**Option B: MongoDB Atlas (Cloud)**
1. Sign up at [MongoDB Atlas](https://www.mongodb.com/atlas)
2. Create a free cluster
3. Get connection string from "Connect" → "Connect your application"

### 5. Environment Setup
Copy the example environment file and configure your settings:
```bash
cp .env.example .env
```

Edit `.env` with your API keys and configuration:
```env
# Google Sheets API Configuration
GOOGLE_SERVICE_ACCOUNT_FILE=path/to/your/service-account-key.json
GOOGLE_SHEETS_ID=your_google_sheets_document_id

# MongoDB Configuration
MONGODB_URI=mongodb://localhost:27017  # For local MongoDB
# For MongoDB Atlas: mongodb+srv://username:password@cluster.mongodb.net
MONGODB_DATABASE=linkedin_hooks
MONGODB_CONNECTION_TIMEOUT=5000

# Pinecone Configuration
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_ENVIRONMENT=your_pinecone_environment
PINECONE_INDEX_NAME=linkedin-hooks

# Optional: HuggingFace Token (for private models)
HUGGINGFACE_TOKEN=your_huggingface_token

# Processing Configuration
BATCH_SIZE=100
FOLLOWER_COUNT=3200
LEGACY_MODE=false  # Set to true to use original Google Sheets → Pinecone flow
```

## 🔧 API Setup

### Google Sheets API
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable the Google Sheets API and Google Drive API
4. Create a service account and download the JSON key file
5. Share your Google Sheet with the service account email
6. Update `GOOGLE_SERVICE_ACCOUNT_FILE` and `GOOGLE_SHEETS_ID` in `.env`

### Pinecone Setup
1. Sign up at [Pinecone](https://www.pinecone.io/)
2. Create a new index with:
   - Dimension: 300
   - Metric: cosine
   - Cloud: AWS (recommended)
3. Get your API key and environment from the dashboard
4. Update `PINECONE_API_KEY` and `PINECONE_ENVIRONMENT` in `.env`

### MongoDB Configuration
After setting up MongoDB, the pipeline will automatically create the required collections:
- `raw_posts`: Stores original data from Google Sheets
- `processed_hooks`: Stores processed data with calculated metrics

Collections are automatically indexed for optimal performance.

### HuggingFace (Optional)
1. Create account at [HuggingFace](https://huggingface.co/)
2. Generate an access token from your settings
3. Update `HUGGINGFACE_TOKEN` in `.env` (only needed for private models)

## 📊 Calculated Metrics

The pipeline automatically calculates the following metrics for each hook:

- **Engagement Rate**: `(reactions + comments) / impressions * 100`
- **Performance Score**: `impressions / 1000`
- **Follower Multiplier**: `impressions / follower_count`
- **Total Engagement**: `reactions + comments`
- **Hook Length**: Character count of the hook text
- **Unique ID**: Format `hook_{impressions}_{reactions}_{hash}`

## 🚀 Usage

### Quick Start

#### Three-Tier Pipeline (Default)
Run the complete three-tier pipeline:
```bash
python main.py run-pipeline --mode three-tier
```

#### Legacy Mode
Run the original direct pipeline (Google Sheets → Pinecone):
```bash
python main.py run-pipeline --mode legacy
```

### MongoDB Operations

#### Sync Google Sheets to MongoDB
```bash
python main.py sync-sheets-to-mongodb
```

#### Process MongoDB Data
```bash
# Incremental processing (default - only unprocessed posts)
python main.py process-mongodb-data --mode incremental

# Full processing (all posts)
python main.py process-mongodb-data --mode full

# Resync (reset processing status and process all)
python main.py process-mongodb-data --mode resync
```

#### Sync MongoDB to Pinecone
```bash
python main.py sync-mongodb-to-pinecone
```

#### MongoDB Status and Management
```bash
# Check MongoDB connection and database stats
python main.py mongodb-status

# Get processing candidates
python main.py mongodb-candidates --limit 10

# Reset processing status for all posts
python main.py mongodb-reset-status
```

### Standard CLI Commands

#### Test Connections
```bash
python main.py test-connections
```

#### Setup Pinecone Index
```bash
python main.py setup-pinecone --create-index
```

#### Search for Similar Hooks
```bash
python main.py search-hooks --query \"productivity tips\" --top-k 5
```

#### Show Configuration
```bash
python main.py show-config
```

#### View Index Statistics
```bash
python main.py show-stats
```

### Python API Usage

```python
from main import LinkedInHookPipeline

# Initialize pipeline
pipeline = LinkedInHookPipeline()

# Three-tier pipeline (default)
results = pipeline.run_full_pipeline(mode="three-tier")

# Legacy pipeline (direct to Pinecone)
results = pipeline.run_full_pipeline(mode="legacy")

# Individual operations
pipeline.setup_components()
pipeline.test_connections()

# MongoDB operations
sync_result = pipeline.extract_and_sync_data()
processed_data, stats = pipeline.process_data_from_source("incremental")
pinecone_sync = pipeline.sync_mongodb_to_pinecone()

# Legacy operations
raw_data = pipeline.extract_data()
processed_data, stats = pipeline.process_data(raw_data)
data_with_embeddings, embeddings = pipeline.generate_embeddings(processed_data)
success = pipeline.upload_vectors(data_with_embeddings, embeddings)
```

### Search and Analytics

```python
from examples.query_examples import HookSearchExamples
from examples.advanced_analytics import HookAnalytics

# Example searches
search = HookSearchExamples()
search.search_by_topic(\"career advice\", 10)
search.search_high_engagement_hooks(5.0, 10)
search.search_viral_content(10000, 5)

# Advanced analytics
analytics = HookAnalytics()
analytics.analyze_top_performers('engagement_rate', 20)
analytics.analyze_engagement_distribution()
analytics.content_theme_analysis()
```

## 📁 Project Structure

```
Cliqk_LinkedIn_Analyzer/
├── main.py                 # Main CLI application with three-tier support
├── requirements.txt        # Python dependencies (includes MongoDB)
├── .env.example           # Environment template
├── config/
│   ├── __init__.py
│   └── settings.py        # Configuration management with MongoDB settings
├── src/
│   ├── data_extraction/   # Google Sheets integration with MongoDB sync
│   ├── database/          # MongoDB client and operations
│   │   ├── __init__.py
│   │   └── mongodb_client.py  # MongoDB operations and schema management
│   ├── processing/        # Data processing with MongoDB integration
│   ├── embeddings/        # Embedding generation
│   ├── vector_store/      # Pinecone operations with MongoDB sync
│   └── utils/            # Logging and monitoring
├── examples/
│   ├── query_examples.py     # Search examples
│   └── advanced_analytics.py # Analytics examples
├── docs/                  # Documentation
├── tests/                 # Test files
└── logs/                  # Log files
```

## 🔍 Example Queries

### Search by Topic
```python
# Find hooks about productivity
results = search_examples.search_by_topic(\"productivity\", 5)

# Find career advice hooks
results = search_examples.search_by_topic(\"career advice\", 10)
```

### Performance-Based Search
```python
# High engagement hooks (>5% engagement rate)
results = search_examples.search_high_engagement_hooks(5.0, 10)

# Viral content (>10,000 impressions)
results = search_examples.search_viral_content(10000, 5)

# High performance score
results = search_examples.search_by_performance_score(10.0, 10)
```

### Content Analysis
```python
# Find similar hooks to a sample
sample = \"Here's the biggest mistake I see people make\"
results = search_examples.find_similar_hooks(sample, 5)

# Analyze patterns in specific hook types
analysis = search_examples.analyze_hook_patterns(\"question\", 20)
```

## 📈 Performance Optimization

### Batch Processing
- Default batch size: 100 (configurable)
- Automatic memory management for large datasets
- Progress tracking for long operations

### Embedding Optimization
- Uses \"Retrieval-document\" prompt for EmbeddingGemma
- Automatic device selection (GPU/CPU)
- Memory clearing after processing

### Rate Limiting
- Configurable delays between API calls
- Retry mechanisms with exponential backoff
- Error handling for API limits

## 🚨 Troubleshooting

### Common Issues

#### MongoDB Connection Issues
```
Error: Failed to connect to MongoDB
```
**Solution**:
- Check MongoDB is running: `brew services list | grep mongodb` (macOS)
- Verify MONGODB_URI in `.env` file
- For MongoDB Atlas, ensure IP whitelist includes your IP
- Check network connectivity and firewall settings

#### Authentication Errors
```
Error: Failed to authenticate with Google Sheets API
```
**Solution**: Verify service account JSON file path and ensure the sheet is shared with the service account email.

#### Pinecone Connection Issues
```
Error: Failed to connect to Pinecone
```
**Solution**: Check API key, environment, and index name in `.env` file.

#### Memory Issues
```
Error: CUDA out of memory
```
**Solution**: Reduce batch size in configuration or use CPU instead of GPU.

#### Missing Dependencies
```
Error: No module named 'sentence_transformers'
```
**Solution**: Ensure all dependencies are installed: `pip install -r requirements.txt`

#### MongoDB Collection Issues
```
Error: Collection does not exist
```
**Solution**: Collections are created automatically. If persistent issues, run `python main.py mongodb-status` to check connection and database setup.

### Debug Mode
Enable debug logging by setting:
```env
LOG_LEVEL=DEBUG
```

### Performance Issues
- Reduce `BATCH_SIZE` for memory-constrained environments
- Use `EMBEDDING_DEVICE=cpu` if GPU issues occur
- Increase `RATE_LIMIT_DELAY` if hitting API limits
- For large datasets, use incremental processing: `python main.py process-mongodb-data --mode incremental`
- Monitor MongoDB performance with: `python main.py mongodb-status`

## 📝 Data Schema Documentation

### Input Schema (Google Sheets)
**Columns must be in this exact order:**

| Column | Type | Required | Description |
|--------|------|----------|-------------|
| Date | Date | Yes | Post publication date |
| Hook_Text (First 2 lines) | String | Yes | LinkedIn post hook text |
| Impressions | Integer | Yes | Number of post impressions |
| Reactions | Integer | No | Number of reactions (default: 0) |
| Comments | Integer | No | Number of comments (default: 0) |
| Post_URL | String | Yes | LinkedIn post URL (used for deduplication) |

### MongoDB Collections

#### raw_posts Collection
Stores original data from Google Sheets with additional metadata:
- All original columns from Google Sheets
- `created_at`: Document creation timestamp
- `updated_at`: Last update timestamp
- `processed`: Boolean indicating if post has been processed
- `processed_at`: Processing timestamp

#### processed_hooks Collection
Stores processed data with calculated metrics:
- All processed metrics and original data
- `raw_post_id`: Reference to original raw_posts document
- `pinecone_synced`: Boolean indicating sync status with Pinecone
- `pinecone_synced_at`: Pinecone sync timestamp

### Output Schema (Pinecone Metadata)
| Field | Type | Description |
|-------|------|-------------|
| unique_id | String | Unique identifier for the hook |
| Hook_First_Two_Lines | String | First two lines of hook text |
| Hook_Text | String | Full hook text |
| Impressions | Integer | Number of impressions |
| Reactions | Integer | Number of reactions |
| Comments | Integer | Number of comments |
| Date | String | Publication date |
| Post_URL | String | LinkedIn post URL |
| engagement_rate | Float | Calculated engagement rate (%) |
| performance_score | Float | Performance score (impressions/1000) |
| follower_multiplier | Float | Follower multiplier |
| total_engagement | Integer | Total reactions + comments |
| hook_length | Integer | Character count of hook |
| processed_at | String | Processing timestamp |
| embedding_dimension | Integer | Embedding vector dimension |
| embedding_model | String | Model used for embeddings |
| mongodb_hook_id | String | Reference to MongoDB processed_hooks document |

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make your changes and add tests
4. Run tests: `pytest tests/`
5. Commit changes: `git commit -am 'Add feature'`
6. Push to branch: `git push origin feature-name`
7. Submit a pull request

## 📜 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support and questions:
1. Check the troubleshooting section above
2. Review the documentation in the `docs/` folder
3. Open an issue on GitHub
4. Check the example files for usage patterns

## 🔄 Updates and Maintenance

### Regular Maintenance
- Update dependencies monthly: `pip install --upgrade -r requirements.txt`
- Monitor API rate limits and adjust configuration as needed
- Clean up old log files periodically
- Review and update embedding model if newer versions available
- Monitor MongoDB storage usage and performance
- Regular backup of MongoDB data (especially for production)

### Performance Monitoring
- Monitor processing times and adjust batch sizes
- Track embedding generation performance
- Monitor Pinecone usage and costs
- Monitor MongoDB query performance and indexing
- Review error logs for optimization opportunities
- Use `python main.py mongodb-status` for database health checks

### Data Management
- Use incremental processing to handle large datasets efficiently
- Monitor sync status between all three tiers (Sheets → MongoDB → Pinecone)
- Regular cleanup of outdated or duplicate data
- Backup MongoDB collections before major operations
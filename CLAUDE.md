# Claude.md - LinkedIn Hook Analysis Pipeline Quick Reference

## 📋 Project Summary

The LinkedIn Hook Analysis Pipeline is a production-ready system with **three-tier architecture** that extracts LinkedIn post data from Google Sheets, stores it in MongoDB for data management, calculates advanced engagement metrics, generates AI embeddings using Google's EmbeddingGemma-300m model, and stores vectors in Pinecone for similarity search and analytics. The enhanced system provides incremental processing, data deduplication, historical tracking, and improved data consistency through **Google Sheets → MongoDB → Pinecone** flow.

## 🚀 Essential Commands

### Quick Start - Three-Tier Pipeline
```bash
# Run complete three-tier pipeline (Google Sheets → MongoDB → Pinecone)
python main.py run-pipeline

# Run incremental processing (only new data)
python main.py run-incremental

# Run full resync (reprocess all data)
python main.py run-resync

# Test all connections (includes MongoDB)
python main.py test-connections
```

### Legacy Mode Commands
```bash
# Run in legacy mode (direct Google Sheets → Pinecone)
# Set LEGACY_MODE=true in .env file
python main.py run-pipeline
```

### Data Sync Commands
```bash
# Sync Google Sheets to MongoDB
python main.py sync-sheets-to-mongodb

# Sync MongoDB to Pinecone
python main.py sync-mongodb-to-pinecone

# Check pipeline status and sync health
python main.py show-pipeline-status
```

### Setup Commands
```bash
# Install dependencies (includes MongoDB drivers)
pip install -r requirements.txt

# Setup environment
cp .env.example .env
# Edit .env with your API keys (including MongoDB)

# Create Pinecone index
python main.py setup-pinecone --create-index

# View current configuration
python main.py show-config
```

### Monitoring Commands
```bash
# View all statistics (Pinecone + MongoDB)
python main.py show-stats

# View pipeline status and data consistency
python main.py show-pipeline-status

# Search for similar hooks
python main.py search-hooks --query "productivity tips" --top-k 5
```

### MongoDB Management Commands
```bash
# Reset processing status (for reprocessing)
python main.py reset-processing-status --confirm

# Clean up old data
python main.py cleanup-old-data --days 90 --confirm
```

## ✅ Configuration Checklist

### Required API Keys
- [ ] Google Sheets service account JSON file
- [ ] Google Sheets document ID
- [ ] **MongoDB connection URI** (local or Atlas)
- [ ] Pinecone API key and environment
- [ ] Pinecone index created (dimension: 300, metric: cosine)

### Environment Variables (.env)
```env
# Google Sheets
GOOGLE_SERVICE_ACCOUNT_FILE=./service-account-key.json
GOOGLE_SHEETS_ID=your_sheet_id

# MongoDB (NEW)
MONGODB_URI=mongodb://localhost:27017
# For Atlas: mongodb+srv://username:password@cluster.mongodb.net/
MONGODB_DATABASE=linkedin_hooks

# Pinecone
PINECONE_API_KEY=your_pinecone_key
PINECONE_ENVIRONMENT=your_pinecone_env
PINECONE_INDEX_NAME=linkedin-hooks

# Pipeline Operation (NEW)
OPERATION_MODE=incremental  # Options: full, incremental, resync
LEGACY_MODE=false  # Set true to bypass MongoDB

# Processing
FOLLOWER_COUNT=3200
BATCH_SIZE=100
```

### Required Sheet Columns (in exact order)
- `Date` - Publication date
- `Hook_Text (First 2 lines)` - LinkedIn post hook text
- `Impressions` - Number of impressions
- `Reactions` - Number of reactions
- `Comments` - Number of comments
- `Post_URL` - LinkedIn post URL

## 🔧 Common Troubleshooting

### Connection Issues
```bash
# Google Sheets authentication error
# Solution: Verify service account file path and sheet sharing

# MongoDB connection failed
# Solution: Check MONGODB_URI and ensure MongoDB is running
# For local: mongodb://localhost:27017
# For Atlas: check username/password in connection string

# Pinecone connection failed
# Solution: Check API key and environment in .env

# Test all connections
python main.py test-connections
```

### Data Sync Issues
```bash
# MongoDB sync failed
# Check data consistency
python main.py show-pipeline-status

# Reset and resync if needed
python main.py reset-processing-status --confirm
python main.py run-resync
```

### Memory Issues
```bash
# CUDA out of memory
# Add to .env:
EMBEDDING_DEVICE=cpu
EMBEDDING_BATCH_SIZE=16

# Reduce batch size
BATCH_SIZE=50
```

### Rate Limiting
```bash
# API rate limits hit
# Add to .env:
RATE_LIMIT_DELAY=2.0
MAX_RETRIES=5
```

### Debug Mode
```bash
# Enable detailed logging
# Add to .env:
LOG_LEVEL=DEBUG

# Check logs
tail -f logs/pipeline.log
```

### Legacy Mode Fallback
```bash
# If MongoDB issues persist, use legacy mode
# Add to .env:
LEGACY_MODE=true

# Run without MongoDB
python main.py run-pipeline
```

## 🔑 API Key Setup Reminders

### Google Cloud Console
1. Enable Google Sheets API + Google Drive API
2. Create service account → Download JSON key
3. Share sheet with service account email
4. Copy sheet ID from URL

### MongoDB Setup (NEW)
1. **Local MongoDB**: Install and run `mongod`
2. **MongoDB Atlas**: Create cluster → Get connection string
3. **Connection format**:
   - Local: `mongodb://localhost:27017`
   - Atlas: `mongodb+srv://username:password@cluster.mongodb.net/`
4. Set database name: `linkedin_hooks` (default)

### Pinecone Setup
1. Create account at pinecone.io
2. Create index: dimension=300, metric=cosine
3. Copy API key and environment

### HuggingFace (Optional)
1. Create account at huggingface.co
2. Generate access token
3. Add to .env for private models

## 💡 Quick Usage Examples

### Three-Tier Pipeline API
```python
from main import LinkedInHookPipeline

# Run three-tier pipeline
pipeline = LinkedInHookPipeline()
results = pipeline.run_full_pipeline()

# Run incremental processing
results = pipeline.run_incremental_pipeline()

# Check pipeline status
status = pipeline.get_pipeline_status()

# Individual steps for three-tier mode
pipeline.setup_components()
sync_result = pipeline.extract_and_sync_data()  # Google Sheets → MongoDB
processed_data, stats = pipeline.process_data_from_source("incremental")  # MongoDB → Process
sync_stats = pipeline.sync_mongodb_to_pinecone()  # MongoDB → Pinecone
```

### Legacy Mode API
```python
# Set LEGACY_MODE=true in .env first
from main import LinkedInHookPipeline

pipeline = LinkedInHookPipeline()
pipeline.setup_components()

# Direct processing (Google Sheets → Pinecone)
extraction_result = pipeline.extract_and_sync_data()
raw_data = extraction_result["data"]
processed_data, stats = pipeline.process_data(raw_data)
data_with_embeddings, embeddings = pipeline.generate_embeddings(processed_data)
success = pipeline.upload_vectors(data_with_embeddings, embeddings)
```

### Search Examples
```python
from examples.query_examples import HookSearchExamples

search = HookSearchExamples()
search.search_by_topic("career advice", 10)
search.search_high_engagement_hooks(5.0, 10)
search.search_viral_content(10000, 5)
```

### Advanced Analytics
```python
from examples.advanced_analytics import HookAnalytics

analytics = HookAnalytics()
analytics.analyze_top_performers('engagement_rate', 20)
analytics.analyze_engagement_distribution()
analytics.content_theme_analysis()
```

## 📊 Performance Metrics

### Expected Processing Times (Three-Tier)
- **Google Sheets → MongoDB sync**: ~3-5 seconds per 100 rows
- **MongoDB data processing**: ~2-4 seconds per 100 hooks
- **Embedding generation**: ~30-60 seconds per 100 hooks (GPU)
- **MongoDB → Pinecone sync**: ~10-20 seconds per 100 vectors
- **Search queries**: ~1-3 seconds per query
- **Incremental processing**: ~1-2 seconds per new hook

### Optimization Tips
- Use **incremental mode** for faster daily processing
- MongoDB provides efficient deduplication and caching
- Use GPU for faster embedding generation
- Monitor MongoDB and Pinecone usage
- **Three-tier benefits**: Better data consistency, resumable processing

### Memory Requirements
- **Minimum**: 4GB RAM
- **Recommended**: 8GB+ RAM
- **GPU**: 2GB+ VRAM for embedding generation
- **Storage**: 3GB+ free space (includes MongoDB data)
- **MongoDB**: Additional ~100MB per 10,000 hooks

## 🎯 Key Features

### Three-Tier Architecture Benefits
- **Data Persistence**: MongoDB stores all data with timestamps
- **Incremental Processing**: Only process new/changed data
- **Data Deduplication**: Automatic duplicate detection via Post_URL
- **Historical Tracking**: Keep all versions when data changes
- **Resumable Operations**: Failed processes can be resumed
- **Data Consistency**: Cross-system validation and sync health checks

### Calculated Metrics
- **Engagement Rate**: `(reactions + comments) / impressions * 100`
- **Performance Score**: `impressions / 1000`
- **Follower Multiplier**: `impressions / follower_count`
- **Unique ID**: `hook_{impressions}_{reactions}_{hash}`

### Pipeline Operation Modes
- **Full Mode**: Process all posts regardless of status
- **Incremental Mode**: Process only new/unprocessed posts
- **Resync Mode**: Reset processing status and reprocess all
- **Legacy Mode**: Direct Google Sheets → Pinecone (bypass MongoDB)

### Search Capabilities
- Semantic similarity search using embeddings
- Metadata filtering (engagement rate, impressions, etc.)
- Content theme analysis and clustering
- Performance-based hook discovery
- MongoDB-backed data correlation

### Production Features
- Comprehensive error handling and retry logic
- Progress tracking for long operations
- Detailed logging and monitoring
- Batch processing for efficiency
- Memory management for large datasets
- **Data audit trails** and **sync status monitoring**

## 🔍 Example Search Queries

```bash
# Find productive hooks
python main.py search-hooks --query "productivity" --top-k 5

# Search in Python
from src.vector_store import PineconeClient
from src.embeddings import EmbeddingGenerator

client = PineconeClient()
generator = EmbeddingGenerator()

# High engagement hooks
results = client.search_similar_hooks(
    query_embedding=generator.generate_single_embedding("LinkedIn post"),
    filter_dict={"engagement_rate": {"$gte": 5.0}},
    top_k=10
)

# Viral content
results = client.search_similar_hooks(
    query_embedding=generator.generate_single_embedding("viral post"),
    filter_dict={"Impressions": {"$gte": 10000}},
    top_k=5
)
```

## 📁 Project Structure Quick Reference

```
├── main.py                    # Main CLI application (enhanced)
├── requirements.txt           # Dependencies (includes MongoDB)
├── .env                      # Environment config (MongoDB added)
├── config/settings.py        # Configuration management (MongoDB config)
├── src/
│   ├── data_extraction/      # Google Sheets client (MongoDB sync)
│   ├── database/             # MongoDB client (NEW)
│   ├── processing/           # Metrics calculation (MongoDB integration)
│   ├── embeddings/           # AI embedding generation
│   ├── vector_store/         # Pinecone operations (MongoDB sync)
│   └── utils/               # Logging and monitoring
├── examples/                 # Usage examples
│   ├── query_examples.py     # Search examples
│   └── advanced_analytics.py # Analytics examples
├── docs/                     # Documentation
└── logs/                     # Log files
```

## ⚡ Performance Optimization

### For Large Datasets (1000+ hooks)
```env
BATCH_SIZE=200
EMBEDDING_BATCH_SIZE=64
RATE_LIMIT_DELAY=0.5
```

### For Memory-Constrained Systems
```env
BATCH_SIZE=50
EMBEDDING_BATCH_SIZE=16
EMBEDDING_DEVICE=cpu
```

### For Production Deployment
```env
LOG_LEVEL=INFO
MAX_RETRIES=5
RATE_LIMIT_DELAY=1.0
```

## 🎯 Quick Validation

After setup, run these commands to validate everything works:

```bash
# 1. Test connections
python main.py test-connections

# 2. Run pipeline with sample data
python main.py run-pipeline

# 3. Test search functionality
python main.py search-hooks --query "test" --top-k 3

# 4. Check statistics
python main.py show-stats

# 5. Run examples
python examples/query_examples.py
```

## 📞 Quick Support

**Common Issues:**
- Authentication errors → Check service account sharing
- Memory errors → Reduce batch sizes or use CPU
- Rate limiting → Increase delays between API calls
- Empty results → Verify data format and required columns

**Debug Steps:**
1. Enable debug logging: `LOG_LEVEL=DEBUG`
2. Check log file: `tail -f logs/pipeline.log`
3. Validate configuration: `python main.py show-config`
4. Test individual components before running full pipeline

## 🚀 Next Steps

1. **Production Setup**: Configure monitoring and alerting
2. **Custom Analytics**: Extend analytics for specific use cases
3. **Integration**: Connect to your existing data pipeline
4. **Scaling**: Optimize for larger datasets and concurrent usage
5. **Automation**: Set up scheduled processing with cron jobs

---

**Remember**: Always test with a small dataset first, monitor API usage and costs, and keep your API keys secure!
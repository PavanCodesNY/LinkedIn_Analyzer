# API Reference

Complete reference for all classes, methods, and functions in the LinkedIn Hook Analysis Pipeline.

## 📋 Table of Contents

- [Configuration](#configuration)
- [Data Extraction](#data-extraction)
- [Data Processing](#data-processing)
- [Embeddings](#embeddings)
- [Vector Store](#vector-store)
- [Utilities](#utilities)
- [Main Pipeline](#main-pipeline)

## 🔧 Configuration

### `config.settings`

#### `AppConfig`
Main application configuration class.

```python
class AppConfig(BaseSettings):
    google_sheets: GoogleSheetsConfig
    pinecone: PineconeConfig
    embedding: EmbeddingConfig
    processing: ProcessingConfig
    logging: LoggingConfig
    app_name: str = \"LinkedIn Hook Analyzer\"
    version: str = \"1.0.0\"
    debug: bool = False
    required_columns: List[str] = [\"Hook_Text\", \"Impressions\", ...]
```

#### `get_config() -> AppConfig`
Get application configuration instance.

```python
from config import get_config
config = get_config()
```

#### `validate_config(config: AppConfig) -> bool`
Validate configuration settings.

**Parameters:**
- `config`: Application configuration instance

**Returns:**
- `True` if configuration is valid

**Raises:**
- `ValueError`: If configuration is invalid

## 📊 Data Extraction

### `src.data_extraction.GoogleSheetsClient`

Client for extracting data from Google Sheets.

#### `__init__(service_account_file: Optional[str] = None, sheets_id: Optional[str] = None)`
Initialize Google Sheets client.

**Parameters:**
- `service_account_file`: Path to service account JSON file
- `sheets_id`: Google Sheets document ID

#### `test_connection() -> bool`
Test connection to Google Sheets.

**Returns:**
- `True` if connection is successful

**Raises:**
- `Exception`: If connection fails

```python
client = GoogleSheetsClient()
is_connected = client.test_connection()
```

#### `extract_linkedin_data(sheet_name: Optional[str] = None) -> pd.DataFrame`
Extract and validate LinkedIn post data from Google Sheets.

**Parameters:**
- `sheet_name`: Name of the worksheet to read from

**Returns:**
- Pandas DataFrame with validated LinkedIn post data

```python
data = client.extract_linkedin_data(\"Sheet1\")
```

#### `get_sheet_info() -> Dict[str, Any]`
Get information about the Google Sheet.

**Returns:**
- Dictionary containing sheet information

#### `validate_columns(headers: List[str]) -> bool`
Validate that required columns are present.

**Parameters:**
- `headers`: List of column headers from the sheet

**Returns:**
- `True` if all required columns are present

**Raises:**
- `ValueError`: If required columns are missing

## 🔄 Data Processing

### `src.processing.LinkedInDataProcessor`

Processes LinkedIn post data and calculates engagement metrics.

#### `__init__(follower_count: Optional[int] = None)`
Initialize the data processor.

**Parameters:**
- `follower_count`: Account follower count for calculating multipliers

#### `clean_data(df: pd.DataFrame) -> pd.DataFrame`
Clean and prepare raw LinkedIn data.

**Parameters:**
- `df`: Raw DataFrame from Google Sheets

**Returns:**
- Cleaned DataFrame

```python
processor = LinkedInDataProcessor(follower_count=5000)
cleaned_data = processor.clean_data(raw_data)
```

#### `calculate_engagement_metrics(row: pd.Series) -> Dict[str, float]`
Calculate engagement metrics for a single post.

**Parameters:**
- `row`: DataFrame row containing post data

**Returns:**
- Dictionary of calculated metrics:
  - `total_engagement`: Sum of reactions and comments
  - `engagement_rate`: Percentage engagement rate
  - `performance_score`: Impressions per 1000
  - `follower_multiplier`: Impressions divided by follower count
  - `hook_length`: Character count of hook text

#### `process_linkedin_data(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]`
Complete processing pipeline for LinkedIn data.

**Parameters:**
- `raw_df`: Raw DataFrame from Google Sheets

**Returns:**
- Tuple of (processed DataFrame, statistics dictionary)

```python
processed_data, stats = processor.process_linkedin_data(raw_data)
```

#### `generate_unique_id(row: pd.Series) -> str`
Generate a unique ID for a post using format \"hook_{impressions}_{reactions}_{hash}\".

**Parameters:**
- `row`: DataFrame row containing post data

**Returns:**
- Unique identifier string

## 🧠 Embeddings

### `src.embeddings.EmbeddingGenerator`

Generates embeddings using Google's EmbeddingGemma-300m model.

#### `__init__(model_name: Optional[str] = None, device: Optional[str] = None, max_length: Optional[int] = None)`
Initialize the embedding generator.

**Parameters:**
- `model_name`: HuggingFace model name (default: \"google/embedding-gemma-300m\")
- `device`: Device to run model on ('cpu', 'cuda', 'auto')
- `max_length`: Maximum token length for input text

#### `generate_single_embedding(text: str) -> np.ndarray`
Generate embedding for a single text.

**Parameters:**
- `text`: Input text

**Returns:**
- Embedding vector as numpy array

```python
generator = EmbeddingGenerator()
embedding = generator.generate_single_embedding(\"Sample hook text\")
```

#### `generate_batch_embeddings(texts: List[str]) -> np.ndarray`
Generate embeddings for a batch of texts.

**Parameters:**
- `texts`: List of input texts

**Returns:**
- Array of embeddings with shape (n_texts, embedding_dim)

#### `process_dataframe_embeddings(df: pd.DataFrame, text_column: str = 'Hook_First_Two_Lines') -> Tuple[pd.DataFrame, np.ndarray]`
Process a DataFrame and generate embeddings for all texts.

**Parameters:**
- `df`: DataFrame containing text data
- `text_column`: Column name containing text to embed

**Returns:**
- Tuple of (DataFrame with embedding metadata, embeddings array)

```python
data_with_embeddings, embeddings = generator.process_dataframe_embeddings(
    processed_data, 'Hook_First_Two_Lines'
)
```

#### `get_model_info() -> Dict[str, Any]`
Get information about the loaded model.

**Returns:**
- Dictionary containing model information

#### `clear_memory() -> None`
Clear model from memory to free up resources.

## 🗄️ Vector Store

### `src.vector_store.PineconeClient`

Client for managing LinkedIn hook vectors in Pinecone.

#### `__init__(api_key: Optional[str] = None, environment: Optional[str] = None, index_name: Optional[str] = None)`
Initialize Pinecone client.

**Parameters:**
- `api_key`: Pinecone API key
- `environment`: Pinecone environment
- `index_name`: Name of the Pinecone index

#### `test_connection() -> bool`
Test connection to Pinecone.

**Returns:**
- `True` if connection is successful

**Raises:**
- `Exception`: If connection fails

#### `create_index(dimension: Optional[int] = None) -> bool`
Create a new Pinecone index.

**Parameters:**
- `dimension`: Vector dimension (uses config default if None)

**Returns:**
- `True` if index was created successfully

```python
client = PineconeClient()
client.create_index(dimension=300)
```

#### `upload_dataframe(df: pd.DataFrame, embeddings: np.ndarray, batch_size: Optional[int] = None, id_column: str = 'unique_id') -> bool`
Upload complete DataFrame with embeddings to Pinecone.

**Parameters:**
- `df`: DataFrame containing metadata
- `embeddings`: Embedding vectors
- `batch_size`: Batch size for uploads
- `id_column`: Column name for vector IDs

**Returns:**
- `True` if all uploads were successful

```python
success = client.upload_dataframe(data_with_embeddings, embeddings)
```

#### `search_similar_hooks(query_embedding: np.ndarray, top_k: int = 10, filter_dict: Optional[Dict[str, Any]] = None, include_metadata: bool = True) -> List[Dict[str, Any]]`
Search for similar hooks using vector similarity.

**Parameters:**
- `query_embedding`: Query vector
- `top_k`: Number of results to return
- `filter_dict`: Optional metadata filters
- `include_metadata`: Whether to include metadata in results

**Returns:**
- List of similar hooks with scores and metadata

```python
results = client.search_similar_hooks(
    query_embedding=embedding,
    top_k=5,
    filter_dict={\"engagement_rate\": {\"$gte\": 5.0}}
)
```

#### `search_by_text(query_text: str, embedding_generator, top_k: int = 10, filter_dict: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]`
Search for similar hooks using text query.

**Parameters:**
- `query_text`: Text query to search for
- `embedding_generator`: EmbeddingGenerator instance
- `top_k`: Number of results to return
- `filter_dict`: Optional metadata filters

**Returns:**
- List of similar hooks with scores and metadata

```python
results = client.search_by_text(
    \"productivity tips\",
    embedding_generator,
    top_k=10
)
```

#### `get_index_stats() -> Dict[str, Any]`
Get current index statistics.

**Returns:**
- Dictionary containing index statistics

#### `get_vector_by_id(vector_id: str, include_metadata: bool = True) -> Optional[Dict[str, Any]]`
Fetch a specific vector by ID.

**Parameters:**
- `vector_id`: Vector ID to fetch
- `include_metadata`: Whether to include metadata

**Returns:**
- Vector data or None if not found

#### `delete_vectors(vector_ids: List[str]) -> bool`
Delete vectors by IDs.

**Parameters:**
- `vector_ids`: List of vector IDs to delete

**Returns:**
- `True` if deletion was successful

## 🛠️ Utilities

### `src.utils.PipelineLogger`

Centralized logging system for the pipeline.

#### `__init__(log_file: Optional[str] = None)`
Initialize the pipeline logger.

**Parameters:**
- `log_file`: Optional log file path

#### `info(message: str, **kwargs) -> None`
Log info message.

#### `error(message: str, **kwargs) -> None`
Log error message.

#### `success(message: str, **kwargs) -> None`
Log success message.

#### `print_banner(title: str, subtitle: Optional[str] = None) -> None`
Print a formatted banner to console.

#### `print_summary(title: str, data: Dict[str, Any]) -> None`
Print a formatted summary table.

```python
from src.utils import pipeline_logger

pipeline_logger.info(\"Processing started\")
pipeline_logger.success(\"Processing completed\")
pipeline_logger.print_summary(\"Results\", {\"Total\": 100, \"Success\": 95})
```

### `src.utils.PerformanceMonitor`

Performance monitoring and timing utilities.

#### `start_timer(name: str) -> None`
Start a named timer.

#### `stop_timer(name: str) -> float`
Stop a named timer and return elapsed time.

#### `increment_counter(name: str, value: int = 1) -> None`
Increment a named counter.

#### `set_metric(name: str, value: Any) -> None`
Set a named metric.

#### `get_all_metrics() -> Dict[str, Any]`
Get all metrics as a dictionary.

```python
from src.utils import performance_monitor

performance_monitor.start_timer(\"processing\")
# ... do work ...
elapsed = performance_monitor.stop_timer(\"processing\")
performance_monitor.set_metric(\"records_processed\", 1000)
```

### Decorators

#### `@timing_decorator(monitor: PerformanceMonitor, name: Optional[str] = None)`
Decorator for timing function execution.

#### `@retry_with_logging(logger: PipelineLogger, max_retries: int = 3, delay: float = 1.0, backoff_factor: float = 2.0)`
Decorator for retrying functions with exponential backoff and logging.

```python
from src.utils import timing_decorator, retry_with_logging, performance_monitor, pipeline_logger

@timing_decorator(performance_monitor)
@retry_with_logging(pipeline_logger, max_retries=3)
def my_function():
    # Function implementation
    pass
```

## 🚀 Main Pipeline

### `main.LinkedInHookPipeline`

Main pipeline orchestrator for LinkedIn hook analysis.

#### `__init__()`
Initialize the pipeline with all components.

#### `setup_components() -> None`
Initialize all pipeline components.

#### `test_connections() -> bool`
Test all external service connections.

#### `run_full_pipeline(sheet_name: Optional[str] = None) -> Dict[str, Any]`
Run the complete pipeline.

**Parameters:**
- `sheet_name`: Optional name of the Google Sheet to process

**Returns:**
- Dictionary containing final pipeline execution report

```python
from main import LinkedInHookPipeline

pipeline = LinkedInHookPipeline()
results = pipeline.run_full_pipeline()
```

#### Individual Pipeline Steps

```python
# Initialize pipeline
pipeline = LinkedInHookPipeline()
pipeline.setup_components()
pipeline.test_connections()

# Extract data
raw_data = pipeline.extract_data()

# Process data
processed_data, stats = pipeline.process_data(raw_data)

# Generate embeddings
data_with_embeddings, embeddings = pipeline.generate_embeddings(processed_data)

# Upload vectors
success = pipeline.upload_vectors(data_with_embeddings, embeddings)
```

## 🎯 Example Usage Patterns

### Basic Pipeline Execution
```python
from main import LinkedInHookPipeline

pipeline = LinkedInHookPipeline()
results = pipeline.run_full_pipeline()
print(f\"Processed {results['processing_statistics']['total_posts']} posts\")
```

### Custom Processing
```python
from src.data_extraction import GoogleSheetsClient
from src.processing import LinkedInDataProcessor
from src.embeddings import EmbeddingGenerator
from src.vector_store import PineconeClient

# Initialize components
sheets_client = GoogleSheetsClient()
processor = LinkedInDataProcessor(follower_count=5000)
embedding_gen = EmbeddingGenerator()
pinecone_client = PineconeClient()

# Extract and process data
raw_data = sheets_client.extract_linkedin_data()
processed_data, stats = processor.process_linkedin_data(raw_data)

# Generate embeddings
data_with_embeddings, embeddings = embedding_gen.process_dataframe_embeddings(
    processed_data, 'Hook_First_Two_Lines'
)

# Upload to Pinecone
success = pinecone_client.upload_dataframe(data_with_embeddings, embeddings)
```

### Search and Analytics
```python
from src.embeddings import EmbeddingGenerator
from src.vector_store import PineconeClient

# Initialize components
embedding_gen = EmbeddingGenerator()
pinecone_client = PineconeClient()

# Text search
results = pinecone_client.search_by_text(
    \"productivity tips\",
    embedding_gen,
    top_k=10
)

# Filtered search
high_engagement_results = pinecone_client.search_similar_hooks(
    query_embedding=embedding_gen.generate_single_embedding(\"LinkedIn post\"),
    top_k=20,
    filter_dict={\"engagement_rate\": {\"$gte\": 5.0}}
)
```

## 🐛 Error Handling

All methods include comprehensive error handling. Common exceptions:

- `ValueError`: Invalid input parameters or data format
- `ConnectionError`: API connection failures
- `AuthenticationError`: Invalid credentials
- `RuntimeError`: Processing failures

Use try-catch blocks for robust error handling:

```python
try:
    pipeline = LinkedInHookPipeline()
    results = pipeline.run_full_pipeline()
except ValueError as e:
    print(f\"Configuration error: {e}\")
except ConnectionError as e:
    print(f\"Connection error: {e}\")
except Exception as e:
    print(f\"Unexpected error: {e}\")
```
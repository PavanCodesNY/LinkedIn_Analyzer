"""
LinkedIn Hook Analysis Pipeline - Main Orchestrator
Complete pipeline for extracting, processing, and analyzing LinkedIn hooks.
"""

import sys
import json
from pathlib import Path
from typing import Optional, Dict, Any
import click
import pandas as pd
import numpy as np

# Add src to path for imports
sys.path.append(str(Path(__file__).parent / "src"))

from config import CONFIG, validate_config
from src.data_extraction import GoogleSheetsClient
from src.processing import LinkedInDataProcessor
from src.embeddings import EmbeddingGenerator
from src.vector_store import PineconeClient
from src.database import MongoDBClient
from src.utils import pipeline_logger, performance_monitor


class LinkedInHookPipeline:
    """Main pipeline orchestrator for LinkedIn hook analysis with three-tier architecture."""

    def __init__(self):
        """Initialize the pipeline with all components."""
        self.mongodb_client = None
        self.sheets_client = None
        self.data_processor = None
        self.embedding_generator = None
        self.pinecone_client = None

        # Determine operation mode
        self.legacy_mode = CONFIG.legacy_mode
        self.operation_mode = CONFIG.operation_mode

        pipeline_logger.print_banner(
            "LinkedIn Hook Analysis Pipeline",
            f"Version {CONFIG.app_name} - Three-Tier Architecture (Legacy mode: {self.legacy_mode})"
        )

    def setup_components(self) -> None:
        """Initialize all pipeline components."""
        pipeline_logger.info("Setting up pipeline components...")

        try:
            # Initialize MongoDB client (unless in legacy mode)
            if not self.legacy_mode:
                self.mongodb_client = MongoDBClient()
                pipeline_logger.success("✓ MongoDB client initialized")

                # Setup MongoDB collections and indexes
                self.mongodb_client.setup_collections()
                pipeline_logger.success("✓ MongoDB collections and indexes set up")

            # Initialize Google Sheets client with MongoDB integration
            self.sheets_client = GoogleSheetsClient(mongodb_client=self.mongodb_client)
            pipeline_logger.success("✓ Google Sheets client initialized")

            # Initialize data processor with MongoDB integration
            self.data_processor = LinkedInDataProcessor(mongodb_client=self.mongodb_client)
            pipeline_logger.success("✓ Data processor initialized")

            # Initialize embedding generator
            self.embedding_generator = EmbeddingGenerator()
            pipeline_logger.success("✓ Embedding generator initialized")

            # Initialize Pinecone client with MongoDB integration
            self.pinecone_client = PineconeClient(mongodb_client=self.mongodb_client)
            pipeline_logger.success("✓ Pinecone client initialized")

            pipeline_logger.success("All components initialized successfully")

        except Exception as e:
            pipeline_logger.error(f"Failed to setup components: {str(e)}")
            raise

    def test_connections(self) -> bool:
        """Test all external service connections."""
        pipeline_logger.info("Testing external service connections...")

        try:
            # Test MongoDB connection (unless in legacy mode)
            if not self.legacy_mode and self.mongodb_client:
                pipeline_logger.info("Testing MongoDB connection...")
                self.mongodb_client.test_connection()
                pipeline_logger.success("✓ MongoDB connection successful")

            # Test Google Sheets connection
            pipeline_logger.info("Testing Google Sheets connection...")
            self.sheets_client.test_connection()
            pipeline_logger.success("✓ Google Sheets connection successful")

            # Test Pinecone connection
            pipeline_logger.info("Testing Pinecone connection...")
            self.pinecone_client.test_connection()
            pipeline_logger.success("✓ Pinecone connection successful")

            pipeline_logger.success("All connection tests passed")
            return True

        except Exception as e:
            pipeline_logger.error(f"Connection test failed: {str(e)}")
            raise

    def extract_and_sync_data(self, sheet_name: Optional[str] = None) -> Dict[str, Any]:
        """Extract data from Google Sheets and sync to MongoDB (or return directly in legacy mode)."""
        pipeline_logger.info("Starting data extraction and sync...")

        with performance_monitor.timer_context("data_extraction_and_sync"):
            if self.legacy_mode:
                # Legacy mode: direct extraction
                raw_data = self.sheets_client.extract_linkedin_data(sheet_name)
                return {
                    "mode": "legacy",
                    "data": raw_data,
                    "mongodb_stats": None
                }
            else:
                # Three-tier mode: extract and sync to MongoDB
                sync_result = self.sheets_client.extract_and_sync_to_mongodb(sheet_name)
                return sync_result

    def process_data_from_source(self, operation_mode: Optional[str] = None) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Process data from the appropriate source based on architecture mode."""
        operation_mode = operation_mode or self.operation_mode

        pipeline_logger.info(f"Starting data processing (mode: {operation_mode})...")

        with performance_monitor.timer_context("data_processing"):
            if self.legacy_mode:
                # Legacy mode: process from extracted DataFrame
                # This would need the raw data to be passed in
                raise ValueError("Legacy mode requires raw_data parameter - use process_data() method instead")
            else:
                # Three-tier mode: process from MongoDB
                processed_data, stats = self.data_processor.process_mongodb_data(operation_mode)

        pipeline_logger.success(f"Data processing completed: {len(processed_data)} rows processed")
        return processed_data, stats

    def process_data(self, raw_data: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Process raw data and calculate metrics (legacy mode or manual processing)."""
        pipeline_logger.info("Starting data processing and metrics calculation...")

        with performance_monitor.timer_context("data_processing"):
            processed_data, stats = self.data_processor.process_linkedin_data(raw_data)

        pipeline_logger.success(f"Data processing completed: {len(processed_data)} rows processed")
        return processed_data, stats

    def generate_embeddings(self, processed_data: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
        """Generate embeddings for hook texts."""
        pipeline_logger.info("Starting embedding generation...")

        with performance_monitor.timer_context("embedding_generation"):
            data_with_embeddings, embeddings = self.embedding_generator.process_dataframe_embeddings(
                processed_data, 'Hook_First_Two_Lines'
            )

        pipeline_logger.success(f"Embedding generation completed: {len(embeddings)} embeddings generated")
        return data_with_embeddings, embeddings

    def upload_vectors(self, data: pd.DataFrame, embeddings: np.ndarray) -> bool:
        """Upload vectors to Pinecone."""
        pipeline_logger.info("Starting vector upload to Pinecone...")

        with performance_monitor.timer_context("vector_upload"):
            success = self.pinecone_client.upload_dataframe(data, embeddings)

        if success:
            pipeline_logger.success("Vector upload completed successfully")
        else:
            pipeline_logger.error("Vector upload completed with errors")

        return success

    def sync_mongodb_to_pinecone(self) -> Dict[str, Any]:
        """Sync processed hooks from MongoDB to Pinecone."""
        if self.legacy_mode:
            raise ValueError("MongoDB to Pinecone sync not available in legacy mode")

        pipeline_logger.info("Starting MongoDB to Pinecone sync...")

        with performance_monitor.timer_context("mongodb_to_pinecone_sync"):
            sync_stats = self.pinecone_client.upload_mongodb_hooks_to_pinecone()

        pipeline_logger.success("MongoDB to Pinecone sync completed")
        return sync_stats

    def run_full_pipeline(self, sheet_name: Optional[str] = None, operation_mode: Optional[str] = None) -> Dict[str, Any]:
        """Run the complete pipeline."""
        operation_mode = operation_mode or self.operation_mode

        pipeline_logger.print_banner(
            "Starting Full Pipeline Execution",
            f"Mode: {'Legacy' if self.legacy_mode else 'Three-tier'} | Operation: {operation_mode}"
        )

        try:
            # Setup components
            self.setup_components()

            # Test connections
            self.test_connections()

            if self.legacy_mode:
                # Legacy pipeline: Google Sheets → Process → Pinecone
                return self._run_legacy_pipeline(sheet_name)
            else:
                # Three-tier pipeline: Google Sheets → MongoDB → Process → Pinecone
                return self._run_three_tier_pipeline(sheet_name, operation_mode)

        except Exception as e:
            pipeline_logger.error(f"Pipeline execution failed: {str(e)}")
            raise

        finally:
            self._cleanup_resources()

    def _run_legacy_pipeline(self, sheet_name: Optional[str] = None) -> Dict[str, Any]:
        """Run legacy pipeline: Google Sheets → Process → Pinecone."""
        pipeline_logger.info("Executing legacy pipeline")

        # Step 1: Extract data from Google Sheets
        extraction_result = self.extract_and_sync_data(sheet_name)
        raw_data = extraction_result["data"]

        # Step 2: Process data
        processed_data, stats = self.process_data(raw_data)

        # Step 3: Generate embeddings
        data_with_embeddings, embeddings = self.generate_embeddings(processed_data)

        # Step 4: Upload vectors to Pinecone
        upload_success = self.upload_vectors(data_with_embeddings, embeddings)

        # Generate final report
        final_stats = self._generate_final_report(stats, upload_success)
        final_stats["pipeline_mode"] = "legacy"

        pipeline_logger.print_banner("Legacy Pipeline Execution Completed Successfully")
        return final_stats

    def _run_three_tier_pipeline(self, sheet_name: Optional[str] = None, operation_mode: str = "incremental") -> Dict[str, Any]:
        """Run three-tier pipeline: Google Sheets → MongoDB → Process → Pinecone."""
        pipeline_logger.info(f"Executing three-tier pipeline (operation mode: {operation_mode})")

        # Step 1: Extract and sync data from Google Sheets to MongoDB
        if operation_mode in ["full", "incremental"]:
            extraction_result = self.extract_and_sync_data(sheet_name)
            pipeline_logger.info(f"Google Sheets sync: {extraction_result['mongodb_stats']}")

        # Step 2: Process data from MongoDB
        processed_data, processing_stats = self.process_data_from_source(operation_mode)

        # Step 3: Sync processed hooks from MongoDB to Pinecone
        if not processed_data.empty:
            pinecone_sync_stats = self.sync_mongodb_to_pinecone()
        else:
            pinecone_sync_stats = {"total_hooks": 0, "uploaded": 0, "failed": 0}

        # Generate final report
        final_stats = {
            "pipeline_mode": "three_tier",
            "operation_mode": operation_mode,
            "processing_statistics": processing_stats,
            "pinecone_sync_statistics": pinecone_sync_stats,
            "mongodb_stats": self.mongodb_client.get_database_stats() if self.mongodb_client else None
        }

        # Add performance metrics
        performance_metrics = performance_monitor.get_all_metrics()
        final_stats["performance_metrics"] = performance_metrics

        pipeline_logger.print_banner("Three-Tier Pipeline Execution Completed Successfully")
        return final_stats

    def run_incremental_pipeline(self, sheet_name: Optional[str] = None) -> Dict[str, Any]:
        """Run incremental pipeline (only new/unprocessed data)."""
        return self.run_full_pipeline(sheet_name, "incremental")

    def run_resync_pipeline(self, sheet_name: Optional[str] = None) -> Dict[str, Any]:
        """Run resync pipeline (reprocess all data)."""
        return self.run_full_pipeline(sheet_name, "resync")

    def get_pipeline_status(self) -> Dict[str, Any]:
        """Get current pipeline status and data consistency."""
        if self.legacy_mode:
            return {"mode": "legacy", "status": "MongoDB integration not available"}

        try:
            # Get sync status between MongoDB and Pinecone
            sync_status = self.pinecone_client.get_sync_status()

            # Get processing candidates
            candidates = self.data_processor.get_processing_candidates(limit=100)

            status = {
                "mode": "three_tier",
                "operation_mode": self.operation_mode,
                "sync_status": sync_status,
                "processing_candidates": candidates,
                "mongodb_available": self.mongodb_client is not None,
                "components_status": {
                    "mongodb": "connected" if self.mongodb_client else "not_available",
                    "sheets": "initialized" if self.sheets_client else "not_initialized",
                    "pinecone": "initialized" if self.pinecone_client else "not_initialized"
                }
            }

            return status

        except Exception as e:
            return {"error": str(e), "mode": "three_tier"}

    def _generate_final_report(self, processing_stats: Dict[str, Any], upload_success: bool) -> Dict[str, Any]:
        """Generate final pipeline execution report."""
        performance_metrics = performance_monitor.get_all_metrics()

        final_report = {
            'pipeline_status': 'SUCCESS' if upload_success else 'PARTIAL_SUCCESS',
            'processing_statistics': processing_stats,
            'performance_metrics': performance_metrics,
            'configuration': {
                'batch_size': CONFIG.processing.batch_size,
                'embedding_model': CONFIG.embedding.model_name,
                'pinecone_index': CONFIG.pinecone.index_name,
                'follower_count': CONFIG.processing.follower_count
            }
        }

        pipeline_logger.print_summary("Final Pipeline Report", {
            "Status": final_report['pipeline_status'],
            "Total Posts Processed": processing_stats.get('total_posts', 0),
            "Embeddings Generated": performance_metrics.get('metrics', {}).get('total_embeddings_generated', 0),
            "Vectors Uploaded": performance_metrics.get('metrics', {}).get('total_vectors_in_pinecone', 0),
            "Processing Time": f"{performance_metrics.get('metrics', {}).get('full_processing_duration', 0):.2f}s"
        })

        return final_report

    def _cleanup_resources(self) -> None:
        """Clean up resources and close connections."""
        pipeline_logger.info("Cleaning up resources...")

        try:
            if self.embedding_generator:
                self.embedding_generator.clear_memory()

            if self.sheets_client:
                self.sheets_client.close()

            if self.pinecone_client:
                self.pinecone_client.close()

            pipeline_logger.success("Resource cleanup completed")

        except Exception as e:
            pipeline_logger.warning(f"Error during cleanup: {str(e)}")


# CLI Commands
@click.group()
@click.version_option(version="1.0.0")
def cli():
    """LinkedIn Hook Analysis Pipeline - Complete solution for analyzing LinkedIn hooks."""
    pass


@cli.command()
@click.option('--sheet-name', default=None, help='Name of the Google Sheet to process')
@click.option('--operation-mode', type=click.Choice(['full', 'incremental', 'resync']), default=None, help='Pipeline operation mode')
@click.option('--output-file', default=None, help='Save final report to JSON file')
def run_pipeline(sheet_name: Optional[str], operation_mode: Optional[str], output_file: Optional[str]):
    """Run the complete LinkedIn hook analysis pipeline."""
    try:
        # Validate configuration
        validate_config(CONFIG)

        # Initialize and run pipeline
        pipeline = LinkedInHookPipeline()
        final_report = pipeline.run_full_pipeline(sheet_name, operation_mode)

        # Save report if requested
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(final_report, f, indent=2, default=str)
            pipeline_logger.info(f"Final report saved to: {output_file}")

        click.echo("Pipeline execution completed successfully!")

    except Exception as e:
        pipeline_logger.error(f"Pipeline execution failed: {str(e)}")
        sys.exit(1)


@cli.command()
@click.option('--sheet-name', default=None, help='Name of the Google Sheet to process')
@click.option('--output-file', default=None, help='Save final report to JSON file')
def run_incremental(sheet_name: Optional[str], output_file: Optional[str]):
    """Run incremental pipeline (process only new/unprocessed data)."""
    try:
        validate_config(CONFIG)
        pipeline = LinkedInHookPipeline()
        final_report = pipeline.run_incremental_pipeline(sheet_name)

        if output_file:
            with open(output_file, 'w') as f:
                json.dump(final_report, f, indent=2, default=str)

        click.echo("Incremental pipeline execution completed successfully!")

    except Exception as e:
        pipeline_logger.error(f"Incremental pipeline failed: {str(e)}")
        sys.exit(1)


@cli.command()
@click.option('--sheet-name', default=None, help='Name of the Google Sheet to process')
@click.option('--output-file', default=None, help='Save final report to JSON file')
def run_resync(sheet_name: Optional[str], output_file: Optional[str]):
    """Run resync pipeline (reprocess all data)."""
    try:
        validate_config(CONFIG)
        pipeline = LinkedInHookPipeline()
        final_report = pipeline.run_resync_pipeline(sheet_name)

        if output_file:
            with open(output_file, 'w') as f:
                json.dump(final_report, f, indent=2, default=str)

        click.echo("Resync pipeline execution completed successfully!")

    except Exception as e:
        pipeline_logger.error(f"Resync pipeline failed: {str(e)}")
        sys.exit(1)


@cli.command()
def test_connections():
    """Test connections to all external services."""
    try:
        pipeline = LinkedInHookPipeline()
        pipeline.setup_components()
        pipeline.test_connections()
        click.echo("All connection tests passed!")

    except Exception as e:
        pipeline_logger.error(f"Connection tests failed: {str(e)}")
        sys.exit(1)


@cli.command()
@click.option('--query', required=True, help='Text query to search for similar hooks')
@click.option('--top-k', default=10, help='Number of results to return')
def search_hooks(query: str, top_k: int):
    """Search for similar hooks using text query."""
    try:
        # Initialize components
        embedding_generator = EmbeddingGenerator()
        pinecone_client = PineconeClient()

        # Perform search
        results = pinecone_client.search_by_text(query, embedding_generator, top_k)

        # Display results
        click.echo(f"\nFound {len(results)} similar hooks for query: '{query}'\n")

        for i, result in enumerate(results, 1):
            click.echo(f"{i}. Score: {result['score']:.4f}")
            click.echo(f"   ID: {result['id']}")
            if 'metadata' in result:
                metadata = result['metadata']
                if 'Hook_First_Two_Lines' in metadata:
                    click.echo(f"   Hook: {metadata['Hook_First_Two_Lines'][:100]}...")
                if 'engagement_rate' in metadata:
                    click.echo(f"   Engagement Rate: {metadata['engagement_rate']}%")
            click.echo()

    except Exception as e:
        pipeline_logger.error(f"Search failed: {str(e)}")
        sys.exit(1)


@cli.command()
def show_config():
    """Display current configuration."""
    try:
        config_info = {
            "Google Sheets": {
                "Service Account File": CONFIG.google_sheets.service_account_file,
                "Sheets ID": CONFIG.google_sheets.sheets_id,
                "Sheet Name": CONFIG.google_sheets.sheet_name
            },
            "Pinecone": {
                "Environment": CONFIG.pinecone.environment,
                "Index Name": CONFIG.pinecone.index_name,
                "Dimension": CONFIG.pinecone.dimension,
                "Metric": CONFIG.pinecone.metric
            },
            "Embedding": {
                "Model": CONFIG.embedding.model_name,
                "Max Length": CONFIG.embedding.max_length,
                "Batch Size": CONFIG.embedding.batch_size
            },
            "Processing": {
                "Batch Size": CONFIG.processing.batch_size,
                "Max Retries": CONFIG.processing.max_retries,
                "Follower Count": CONFIG.processing.follower_count
            }
        }

        for section, settings in config_info.items():
            click.echo(f"\n{section}:")
            for key, value in settings.items():
                # Hide sensitive information
                if 'key' in key.lower() or 'token' in key.lower():
                    value = "***hidden***"
                click.echo(f"  {key}: {value}")

    except Exception as e:
        pipeline_logger.error(f"Failed to display config: {str(e)}")
        sys.exit(1)


@cli.command()
@click.option('--create-index', is_flag=True, help='Create Pinecone index if it doesn\'t exist')
def setup_pinecone(create_index: bool):
    """Setup and configure Pinecone index."""
    try:
        pinecone_client = PineconeClient()

        # Test connection
        pinecone_client.test_connection()

        # Create index if requested
        if create_index:
            pinecone_client.create_index()

        # Show index info
        index_info = pinecone_client.get_index_info()
        click.echo("\nPinecone Index Information:")
        for key, value in index_info.items():
            click.echo(f"  {key}: {value}")

    except Exception as e:
        pipeline_logger.error(f"Pinecone setup failed: {str(e)}")
        sys.exit(1)


@cli.command()
def show_stats():
    """Show current index and database statistics."""
    try:
        # Show Pinecone stats
        pinecone_client = PineconeClient()
        pinecone_stats = pinecone_client.get_index_stats()

        click.echo("\nPinecone Index Statistics:")
        for key, value in pinecone_stats.items():
            click.echo(f"  {key}: {value}")

        # Show MongoDB stats if available
        if not CONFIG.legacy_mode:
            try:
                mongodb_client = MongoDBClient()
                mongodb_stats = mongodb_client.get_database_stats()

                click.echo("\nMongoDB Database Statistics:")
                click.echo(f"  Database: {mongodb_stats['database_name']}")
                click.echo(f"  Size: {mongodb_stats['database_size_mb']} MB")

                click.echo("\n  Raw Posts Collection:")
                raw_stats = mongodb_stats['collections']['raw_posts']
                for key, value in raw_stats.items():
                    click.echo(f"    {key}: {value}")

                click.echo("\n  Processed Hooks Collection:")
                hooks_stats = mongodb_stats['collections']['processed_hooks']
                for key, value in hooks_stats.items():
                    click.echo(f"    {key}: {value}")

            except Exception as e:
                click.echo(f"\nMongoDB stats unavailable: {str(e)}")

    except Exception as e:
        pipeline_logger.error(f"Failed to get stats: {str(e)}")
        sys.exit(1)


@cli.command()
def show_pipeline_status():
    """Show current pipeline status and data consistency."""
    try:
        pipeline = LinkedInHookPipeline()
        pipeline.setup_components()

        status = pipeline.get_pipeline_status()

        click.echo(f"\nPipeline Status:")
        click.echo(f"  Mode: {status.get('mode', 'unknown')}")

        if status['mode'] == 'three_tier':
            click.echo(f"  Operation Mode: {status.get('operation_mode', 'unknown')}")

            # Show sync status
            sync_status = status.get('sync_status', {})
            if 'error' not in sync_status:
                click.echo(f"\n  MongoDB Status:")
                mongodb_stats = sync_status.get('mongodb', {})
                for key, value in mongodb_stats.items():
                    click.echo(f"    {key}: {value}")

                click.echo(f"\n  Pinecone Status:")
                pinecone_stats = sync_status.get('pinecone', {})
                for key, value in pinecone_stats.items():
                    click.echo(f"    {key}: {value}")

                click.echo(f"\n  Sync Health:")
                sync_health = sync_status.get('sync_health', {})
                for key, value in sync_health.items():
                    click.echo(f"    {key}: {value}")

            # Show processing candidates
            candidates = status.get('processing_candidates', {})
            if 'error' not in candidates:
                click.echo(f"\n  Processing Queue:")
                click.echo(f"    Unprocessed posts: {candidates.get('unprocessed_count', 0)}")

        click.echo(f"\n  Components Status:")
        components = status.get('components_status', {})
        for component, status_val in components.items():
            click.echo(f"    {component}: {status_val}")

    except Exception as e:
        pipeline_logger.error(f"Failed to get pipeline status: {str(e)}")
        sys.exit(1)


@cli.command()
def sync_mongodb_to_pinecone():
    """Sync processed hooks from MongoDB to Pinecone."""
    try:
        if CONFIG.legacy_mode:
            click.echo("MongoDB sync not available in legacy mode")
            sys.exit(1)

        pipeline = LinkedInHookPipeline()
        pipeline.setup_components()

        click.echo("Starting MongoDB to Pinecone sync...")
        sync_stats = pipeline.sync_mongodb_to_pinecone()

        click.echo("\nSync Results:")
        for key, value in sync_stats.items():
            click.echo(f"  {key}: {value}")

    except Exception as e:
        pipeline_logger.error(f"MongoDB sync failed: {str(e)}")
        sys.exit(1)


@cli.command()
@click.option('--sheet-name', default=None, help='Name of the Google Sheet to sync')
def sync_sheets_to_mongodb(sheet_name: Optional[str]):
    """Sync data from Google Sheets to MongoDB."""
    try:
        if CONFIG.legacy_mode:
            click.echo("MongoDB sync not available in legacy mode")
            sys.exit(1)

        pipeline = LinkedInHookPipeline()
        pipeline.setup_components()

        click.echo("Starting Google Sheets to MongoDB sync...")
        sync_result = pipeline.extract_and_sync_data(sheet_name)

        if sync_result['mode'] == 'mongodb_sync':
            click.echo("\nSync Results:")
            click.echo(f"  Total posts: {sync_result['total_posts']}")
            mongodb_stats = sync_result['mongodb_stats']
            for key, value in mongodb_stats.items():
                click.echo(f"  {key}: {value}")

    except Exception as e:
        pipeline_logger.error(f"Google Sheets sync failed: {str(e)}")
        sys.exit(1)


@cli.command()
@click.option('--confirm', is_flag=True, help='Confirm the reset operation')
def reset_processing_status(confirm: bool):
    """Reset processing status for all posts in MongoDB."""
    try:
        if CONFIG.legacy_mode:
            click.echo("MongoDB operations not available in legacy mode")
            sys.exit(1)

        if not confirm:
            click.echo("This will reset processing status for ALL posts in MongoDB.")
            click.echo("Use --confirm flag to proceed.")
            sys.exit(1)

        mongodb_client = MongoDBClient()
        reset_count = mongodb_client.reset_processing_status()

        click.echo(f"Reset processing status for {reset_count} posts")

    except Exception as e:
        pipeline_logger.error(f"Reset operation failed: {str(e)}")
        sys.exit(1)


@cli.command()
@click.option('--days', default=90, help='Remove data older than this many days')
@click.option('--confirm', is_flag=True, help='Confirm the cleanup operation')
def cleanup_old_data(days: int, confirm: bool):
    """Clean up old processed data from MongoDB."""
    try:
        if CONFIG.legacy_mode:
            click.echo("MongoDB operations not available in legacy mode")
            sys.exit(1)

        if not confirm:
            click.echo(f"This will remove processed data older than {days} days from MongoDB.")
            click.echo("Use --confirm flag to proceed.")
            sys.exit(1)

        mongodb_client = MongoDBClient()
        cleanup_stats = mongodb_client.cleanup_old_data(days)

        click.echo("Cleanup Results:")
        for key, value in cleanup_stats.items():
            click.echo(f"  {key}: {value}")

    except Exception as e:
        pipeline_logger.error(f"Cleanup operation failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    cli()
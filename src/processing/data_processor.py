"""
LinkedIn Hook Analysis Pipeline - Data Processing and Metrics Calculation
Handles data cleaning, validation, and engagement metrics calculation.
"""

import hashlib
from typing import Dict, Any, Optional, Tuple, List
import pandas as pd
import numpy as np
from datetime import datetime

from config import CONFIG
from src.utils import pipeline_logger, performance_monitor, timing_decorator
from src.database import MongoDBClient


class LinkedInDataProcessor:
    """Processes LinkedIn post data and calculates engagement metrics."""

    def __init__(self,
                 follower_count: Optional[int] = None,
                 mongodb_client: Optional[MongoDBClient] = None):
        """
        Initialize the data processor.

        Args:
            follower_count: Account follower count for calculating multipliers
            mongodb_client: Optional MongoDB client for data operations
        """
        self.follower_count = follower_count or CONFIG.processing.follower_count
        self.mongodb_client = mongodb_client
        self.use_mongodb = mongodb_client is not None and not CONFIG.legacy_mode

        pipeline_logger.info(f"Initialized data processor (follower count: {self.follower_count}, MongoDB: {self.use_mongodb})")

    @timing_decorator(performance_monitor, "data_cleaning")
    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Clean and prepare raw LinkedIn data.

        Args:
            df: Raw DataFrame from Google Sheets

        Returns:
            Cleaned DataFrame
        """
        pipeline_logger.info("Starting data cleaning process")
        cleaned_df = df.copy()

        # Clean impressions data - remove commas and convert to integer
        if 'Impressions' in cleaned_df.columns:
            cleaned_df['Impressions'] = cleaned_df['Impressions'].astype(str).str.replace(',', '')
            cleaned_df['Impressions'] = pd.to_numeric(cleaned_df['Impressions'], errors='coerce')

        # Clean reactions data - handle missing values
        if 'Reactions' in cleaned_df.columns:
            cleaned_df['Reactions'] = pd.to_numeric(cleaned_df['Reactions'], errors='coerce').fillna(0)

        # Clean comments data - handle missing values
        if 'Comments' in cleaned_df.columns:
            cleaned_df['Comments'] = pd.to_numeric(cleaned_df['Comments'], errors='coerce').fillna(0)

        # Clean hook text
        if 'Hook_Text' in cleaned_df.columns:
            cleaned_df['Hook_Text'] = cleaned_df['Hook_Text'].astype(str).str.strip()
            # Remove surrounding quotes if present
            cleaned_df['Hook_Text'] = cleaned_df['Hook_Text'].str.strip('"\'')
            # Remove rows with empty hook text
            cleaned_df = cleaned_df[cleaned_df['Hook_Text'].notna() & (cleaned_df['Hook_Text'] != '')]

        # Clean date field
        if 'Date' in cleaned_df.columns:
            cleaned_df['Date'] = pd.to_datetime(cleaned_df['Date'], errors='coerce')

        # Clean Post_URL
        if 'Post_URL' in cleaned_df.columns:
            cleaned_df['Post_URL'] = cleaned_df['Post_URL'].astype(str).str.strip()

        # Remove rows with missing critical data
        initial_count = len(cleaned_df)
        cleaned_df = cleaned_df.dropna(subset=['Hook_Text', 'Impressions'])
        final_count = len(cleaned_df)

        if initial_count != final_count:
            removed_count = initial_count - final_count
            pipeline_logger.warning(f"Removed {removed_count} rows with missing critical data")

        pipeline_logger.success(f"Data cleaning completed. {len(cleaned_df)} rows remaining")
        performance_monitor.set_metric("rows_after_cleaning", len(cleaned_df))

        return cleaned_df

    def extract_first_two_lines(self, text: str) -> str:
        """
        Extract the first two lines from hook text.

        Args:
            text: Full hook text

        Returns:
            First two lines of the text
        """
        if not text or pd.isna(text):
            return ""

        lines = str(text).strip().split('\n')
        # Take first two non-empty lines
        non_empty_lines = [line.strip() for line in lines if line.strip()]
        return '\n'.join(non_empty_lines[:2])

    def calculate_engagement_metrics(self, row: pd.Series) -> Dict[str, float]:
        """
        Calculate engagement metrics for a single post.

        Args:
            row: DataFrame row containing post data

        Returns:
            Dictionary of calculated metrics
        """
        impressions = float(row.get('Impressions', 0))
        reactions = float(row.get('Reactions', 0))
        comments = float(row.get('Comments', 0))

        # Calculate total engagement
        total_engagement = reactions + comments

        # Calculate engagement rate (percentage)
        engagement_rate = (total_engagement / impressions * 100) if impressions > 0 else 0

        # Calculate performance score (impressions per 1000)
        performance_score = impressions / 1000 if impressions > 0 else 0

        # Calculate follower multiplier
        follower_multiplier = impressions / self.follower_count if self.follower_count > 0 else 0

        # Calculate hook length
        hook_text = str(row.get('Hook_Text', ''))
        hook_length = len(hook_text)

        return {
            'total_engagement': total_engagement,
            'engagement_rate': round(engagement_rate, 2),
            'performance_score': round(performance_score, 2),
            'follower_multiplier': round(follower_multiplier, 2),
            'hook_length': hook_length
        }

    def generate_unique_id(self, row: pd.Series) -> str:
        """
        Generate a unique ID for a post.

        Args:
            row: DataFrame row containing post data

        Returns:
            Unique identifier string
        """
        impressions = int(row.get('Impressions', 0))
        reactions = int(row.get('Reactions', 0))

        # Create base ID using format "hook_{impressions}_{reactions}"
        base_id = f"hook_{impressions}_{reactions}"

        # Add hash of hook text to ensure uniqueness
        hook_text = str(row.get('Hook_Text', ''))
        text_hash = hashlib.md5(hook_text.encode()).hexdigest()[:8]

        return f"{base_id}_{text_hash}"

    @timing_decorator(performance_monitor, "metrics_calculation")
    def process_metrics(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Process DataFrame and add all calculated metrics.

        Args:
            df: Cleaned DataFrame

        Returns:
            DataFrame with added metrics columns
        """
        pipeline_logger.info("Calculating engagement metrics for all posts")

        processed_df = df.copy()

        # Extract first two lines of hook text
        processed_df['Hook_First_Two_Lines'] = processed_df['Hook_Text'].apply(
            self.extract_first_two_lines
        )

        # Calculate metrics for each row
        metrics_list = []
        for _, row in processed_df.iterrows():
            metrics = self.calculate_engagement_metrics(row)
            metrics_list.append(metrics)

        # Add metrics as new columns
        metrics_df = pd.DataFrame(metrics_list)
        for col in metrics_df.columns:
            processed_df[col] = metrics_df[col]

        # Generate unique IDs
        processed_df['unique_id'] = processed_df.apply(self.generate_unique_id, axis=1)

        # Add processing timestamp
        processed_df['processed_at'] = datetime.now().isoformat()

        pipeline_logger.success(f"Metrics calculation completed for {len(processed_df)} posts")
        performance_monitor.set_metric("metrics_calculated", len(processed_df))

        return processed_df

    def validate_processed_data(self, df: pd.DataFrame) -> bool:
        """
        Validate processed data for quality and completeness.

        Args:
            df: Processed DataFrame

        Returns:
            True if validation passes

        Raises:
            ValueError: If validation fails
        """
        pipeline_logger.info("Validating processed data")

        # Check required columns
        required_columns = [
            'unique_id', 'Hook_First_Two_Lines', 'total_engagement',
            'engagement_rate', 'performance_score', 'follower_multiplier', 'hook_length'
        ]

        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            raise ValueError(f"Missing required columns after processing: {missing_columns}")

        # Check for duplicate IDs
        duplicate_ids = df['unique_id'].duplicated().sum()
        if duplicate_ids > 0:
            pipeline_logger.warning(f"Found {duplicate_ids} duplicate IDs")

        # Check for invalid metrics
        invalid_engagement_rates = (df['engagement_rate'] < 0).sum()
        if invalid_engagement_rates > 0:
            pipeline_logger.warning(f"Found {invalid_engagement_rates} negative engagement rates")

        # Check for empty hook text
        empty_hooks = (df['Hook_First_Two_Lines'].str.len() == 0).sum()
        if empty_hooks > 0:
            pipeline_logger.warning(f"Found {empty_hooks} posts with empty hook text")

        # Log data quality metrics
        metrics_summary = {
            'total_posts': len(df),
            'unique_ids': df['unique_id'].nunique(),
            'avg_engagement_rate': df['engagement_rate'].mean(),
            'avg_performance_score': df['performance_score'].mean(),
            'avg_hook_length': df['hook_length'].mean()
        }

        pipeline_logger.print_summary("Data Quality Metrics", {
            k: f"{v:.2f}" if isinstance(v, float) else str(v)
            for k, v in metrics_summary.items()
        })

        pipeline_logger.success("Data validation completed successfully")
        return True

    def get_data_statistics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Get comprehensive statistics about the processed data.

        Args:
            df: Processed DataFrame

        Returns:
            Dictionary containing various statistics
        """
        stats = {
            'total_posts': len(df),
            'date_range': {
                'earliest': df['Date'].min().isoformat() if 'Date' in df.columns and not df['Date'].isna().all() else None,
                'latest': df['Date'].max().isoformat() if 'Date' in df.columns and not df['Date'].isna().all() else None
            },
            'engagement_metrics': {
                'avg_engagement_rate': float(df['engagement_rate'].mean()),
                'median_engagement_rate': float(df['engagement_rate'].median()),
                'max_engagement_rate': float(df['engagement_rate'].max()),
                'min_engagement_rate': float(df['engagement_rate'].min())
            },
            'performance_metrics': {
                'avg_performance_score': float(df['performance_score'].mean()),
                'median_performance_score': float(df['performance_score'].median()),
                'max_performance_score': float(df['performance_score'].max()),
                'min_performance_score': float(df['performance_score'].min())
            },
            'content_metrics': {
                'avg_hook_length': float(df['hook_length'].mean()),
                'median_hook_length': float(df['hook_length'].median()),
                'max_hook_length': int(df['hook_length'].max()),
                'min_hook_length': int(df['hook_length'].min())
            },
            'impression_metrics': {
                'total_impressions': int(df['Impressions'].sum()),
                'avg_impressions': float(df['Impressions'].mean()),
                'median_impressions': float(df['Impressions'].median()),
                'max_impressions': int(df['Impressions'].max()),
                'min_impressions': int(df['Impressions'].min())
            }
        }

        return stats

    def process_mongodb_data(self, operation_mode: str = "incremental") -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Process LinkedIn data from MongoDB based on operation mode.

        Args:
            operation_mode: Processing mode ('full', 'incremental', 'resync')

        Returns:
            Tuple of (processed DataFrame, statistics dictionary)
        """
        if not self.use_mongodb:
            raise ValueError("MongoDB client not available for data processing")

        pipeline_logger.info(f"Starting MongoDB data processing in {operation_mode} mode")

        try:
            with performance_monitor.timer_context("mongodb_data_processing"):
                # Get data based on operation mode
                if operation_mode == "full":
                    # Process all posts regardless of status
                    raw_posts = self.mongodb_client.get_posts_by_criteria(processed=None)
                elif operation_mode == "incremental":
                    # Process only unprocessed posts
                    raw_posts = self.mongodb_client.get_unprocessed_posts()
                elif operation_mode == "resync":
                    # Reset processing status and process all
                    self.mongodb_client.reset_processing_status()
                    raw_posts = self.mongodb_client.get_unprocessed_posts()
                else:
                    raise ValueError(f"Invalid operation mode: {operation_mode}")

                if not raw_posts:
                    pipeline_logger.info("No posts found for processing")
                    return pd.DataFrame(), {"total_posts": 0, "operation_mode": operation_mode}

                pipeline_logger.info(f"Retrieved {len(raw_posts)} posts from MongoDB for processing")

                # Convert MongoDB documents to DataFrame
                processed_df = self._process_mongodb_documents(raw_posts)

                # Generate statistics
                stats = self.get_data_statistics(processed_df)
                stats["operation_mode"] = operation_mode
                stats["posts_from_mongodb"] = len(raw_posts)

                # Save processed data back to MongoDB
                if not processed_df.empty:
                    processed_records = processed_df.to_dict('records')

                    # Add MongoDB ObjectId references
                    for i, record in enumerate(processed_records):
                        record["raw_post_id"] = raw_posts[i]["_id"]

                    # Save to processed_hooks collection
                    saved_ids = self.mongodb_client.save_processed_hooks(processed_records)
                    pipeline_logger.success(f"Saved {len(saved_ids)} processed hooks to MongoDB")

                    # Mark original posts as processed
                    raw_post_ids = [post["_id"] for post in raw_posts]
                    marked_count = self.mongodb_client.mark_posts_as_processed(raw_post_ids)
                    pipeline_logger.info(f"Marked {marked_count} posts as processed in MongoDB")

                    # Add MongoDB IDs to DataFrame for reference
                    processed_df["mongodb_hook_id"] = [str(id) for id in saved_ids]

                pipeline_logger.success(f"MongoDB data processing completed ({operation_mode} mode)")
                performance_monitor.increment_counter("mongodb_processing_pipelines_completed")

                return processed_df, stats

        except Exception as e:
            pipeline_logger.error(f"MongoDB data processing failed: {str(e)}")
            raise

    def _process_mongodb_documents(self, mongodb_documents: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        Process MongoDB documents into LinkedIn metrics.

        Args:
            mongodb_documents: List of MongoDB documents

        Returns:
            Processed DataFrame with calculated metrics
        """
        pipeline_logger.info(f"Processing {len(mongodb_documents)} MongoDB documents")

        # Convert MongoDB documents to DataFrame, excluding MongoDB-specific fields
        cleaned_docs = []
        for doc in mongodb_documents:
            # Remove MongoDB-specific fields
            cleaned_doc = {k: v for k, v in doc.items() if not k.startswith('_') and k not in ['created_at', 'updated_at', 'processed', 'processed_at']}
            cleaned_docs.append(cleaned_doc)

        raw_df = pd.DataFrame(cleaned_docs)

        if raw_df.empty:
            return pd.DataFrame()

        # Step 1: Clean data
        cleaned_df = self.clean_data(raw_df)

        # Step 2: Calculate metrics
        processed_df = self.process_metrics(cleaned_df)

        # Step 3: Validate processed data
        self.validate_processed_data(processed_df)

        return processed_df

    @timing_decorator(performance_monitor, "full_processing")
    def process_linkedin_data(self, raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Complete processing pipeline for LinkedIn data.

        Args:
            raw_df: Raw DataFrame from Google Sheets

        Returns:
            Tuple of (processed DataFrame, statistics dictionary)
        """
        pipeline_logger.info("Starting complete LinkedIn data processing pipeline")

        # Step 1: Clean data
        cleaned_df = self.clean_data(raw_df)

        # Step 2: Calculate metrics
        processed_df = self.process_metrics(cleaned_df)

        # Step 3: Validate processed data
        self.validate_processed_data(processed_df)

        # Step 4: Generate statistics
        stats = self.get_data_statistics(processed_df)

        pipeline_logger.success("LinkedIn data processing pipeline completed successfully")
        performance_monitor.increment_counter("processing_pipelines_completed")

        return processed_df, stats

    def get_processing_candidates(self, limit: Optional[int] = None) -> Dict[str, Any]:
        """
        Get information about posts available for processing.

        Args:
            limit: Maximum number of candidates to analyze

        Returns:
            Dictionary with processing candidate information
        """
        if not self.use_mongodb:
            return {"error": "MongoDB not available"}

        try:
            # Get unprocessed posts
            unprocessed = self.mongodb_client.get_unprocessed_posts(limit)

            # Get database stats
            db_stats = self.mongodb_client.get_database_stats()

            candidates_info = {
                "unprocessed_count": len(unprocessed),
                "database_stats": db_stats,
                "next_batch_preview": []
            }

            # Add preview of next posts to process
            for post in unprocessed[:5]:  # Show first 5
                preview = {
                    "hook_text_preview": str(post.get("Hook_Text", ""))[:100],
                    "impressions": post.get("Impressions"),
                    "created_at": post.get("created_at")
                }
                candidates_info["next_batch_preview"].append(preview)

            return candidates_info

        except Exception as e:
            pipeline_logger.error(f"Failed to get processing candidates: {str(e)}")
            return {"error": str(e)}
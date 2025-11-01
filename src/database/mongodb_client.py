"""
LinkedIn Hook Analysis Pipeline - MongoDB Client
Handles MongoDB connection, operations, and data management for the three-tier architecture.
"""

import time
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError, DuplicateKeyError
from bson import ObjectId
import pandas as pd

from config import CONFIG
from src.utils import pipeline_logger, performance_monitor, timing_decorator, retry_with_logging


class MongoDBClient:
    """Client for managing LinkedIn hook data in MongoDB."""

    def __init__(self,
                 uri: Optional[str] = None,
                 database_name: Optional[str] = None):
        """
        Initialize MongoDB client.

        Args:
            uri: MongoDB connection URI
            database_name: Database name
        """
        self.uri = uri or CONFIG.mongodb.uri
        self.database_name = database_name or CONFIG.mongodb.database

        self._client = None
        self._database = None

        # Collection names
        self.raw_posts_collection = "linkedin_posts"
        self.processed_hooks_collection = "processed_hooks"

        pipeline_logger.info(f"Initialized MongoDB client for database: {self.database_name}")

    def _get_client(self) -> MongoClient:
        """Get MongoDB client with connection pooling."""
        if self._client is None:
            try:
                self._client = MongoClient(
                    self.uri,
                    connectTimeoutMS=CONFIG.mongodb.connection_timeout,
                    serverSelectionTimeoutMS=CONFIG.mongodb.server_selection_timeout,
                    maxPoolSize=CONFIG.mongodb.max_pool_size,
                    retryWrites=True,
                    retryReads=True
                )

                # Test connection
                self._client.admin.command('ping')
                pipeline_logger.success("Successfully connected to MongoDB")

            except Exception as e:
                pipeline_logger.error(f"Failed to connect to MongoDB: {str(e)}")
                raise

        return self._client

    def _get_database(self) -> Database:
        """Get MongoDB database."""
        if self._database is None:
            client = self._get_client()
            self._database = client[self.database_name]
        return self._database

    @retry_with_logging(pipeline_logger, max_retries=CONFIG.processing.max_retries)
    def test_connection(self) -> bool:
        """
        Test MongoDB connection.

        Returns:
            True if connection is successful

        Raises:
            Exception: If connection fails
        """
        try:
            db = self._get_database()

            # Test database access
            collections = db.list_collection_names()
            pipeline_logger.info(f"Successfully connected to MongoDB database: {self.database_name}")
            pipeline_logger.info(f"Available collections: {collections}")

            return True

        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            pipeline_logger.error(f"MongoDB connection test failed: {str(e)}")
            raise
        except Exception as e:
            pipeline_logger.error(f"Unexpected error during connection test: {str(e)}")
            raise

    def setup_collections(self) -> None:
        """Set up collections and indexes for optimal performance."""
        try:
            db = self._get_database()

            # Create collections if they don't exist
            existing_collections = db.list_collection_names()

            if self.raw_posts_collection not in existing_collections:
                db.create_collection(self.raw_posts_collection)
                pipeline_logger.info(f"Created collection: {self.raw_posts_collection}")

            if self.processed_hooks_collection not in existing_collections:
                db.create_collection(self.processed_hooks_collection)
                pipeline_logger.info(f"Created collection: {self.processed_hooks_collection}")

            # Set up indexes for linkedin_posts collection
            posts_collection = db[self.raw_posts_collection]

            # Index on Post_URL for deduplication
            posts_collection.create_index([("Post_URL", ASCENDING)], unique=True, sparse=True)

            # Index on created_at for temporal queries
            posts_collection.create_index([("created_at", DESCENDING)])

            # Index on updated_at for incremental processing
            posts_collection.create_index([("updated_at", DESCENDING)])

            # Compound index for efficient filtering
            posts_collection.create_index([
                ("processed", ASCENDING),
                ("created_at", DESCENDING)
            ])

            # Set up indexes for processed_hooks collection
            hooks_collection = db[self.processed_hooks_collection]

            # Index on raw_post_id for linking
            hooks_collection.create_index([("raw_post_id", ASCENDING)])

            # Index on engagement metrics for analytics
            hooks_collection.create_index([("engagement_rate", DESCENDING)])
            hooks_collection.create_index([("performance_score", DESCENDING)])
            hooks_collection.create_index([("Impressions", DESCENDING)])

            # Index on pinecone_synced for upload tracking
            hooks_collection.create_index([("pinecone_synced", ASCENDING)])

            # Index on processed_at for temporal queries
            hooks_collection.create_index([("processed_at", DESCENDING)])

            pipeline_logger.success("MongoDB collections and indexes set up successfully")

        except Exception as e:
            pipeline_logger.error(f"Failed to setup MongoDB collections: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "mongodb_upsert_posts")
    def upsert_raw_posts(self, posts_data: List[Dict[str, Any]]) -> Dict[str, int]:
        """
        Upsert raw posts data into MongoDB with deduplication.

        Args:
            posts_data: List of post dictionaries

        Returns:
            Dictionary with upsert statistics
        """
        if not posts_data:
            return {"inserted": 0, "modified": 0, "matched": 0}

        try:
            db = self._get_database()
            collection = db[self.raw_posts_collection]

            current_time = datetime.now(timezone.utc)

            inserted_count = 0
            modified_count = 0
            matched_count = 0

            with pipeline_logger.progress_context(
                "Upserting raw posts to MongoDB",
                total=len(posts_data)
            ) as (progress, task):

                for post in posts_data:
                    try:
                        # Prepare document
                        document = {
                            **post,
                            "updated_at": current_time,
                            "processed": False
                        }

                        # Add created_at only if it's a new document
                        filter_query = {"Post_URL": post.get("Post_URL")}

                        # Use upsert to handle duplicates
                        result = collection.update_one(
                            filter_query,
                            {
                                "$set": document,
                                "$setOnInsert": {"created_at": current_time}
                            },
                            upsert=True
                        )

                        if result.upserted_id:
                            inserted_count += 1
                        elif result.modified_count > 0:
                            modified_count += 1
                        else:
                            matched_count += 1

                    except DuplicateKeyError:
                        # Handle race condition in unique index
                        matched_count += 1
                        continue
                    except Exception as e:
                        pipeline_logger.warning(f"Failed to upsert post {post.get('Post_URL', 'unknown')}: {str(e)}")
                        continue

                    progress.update(task, advance=1)

            stats = {
                "inserted": inserted_count,
                "modified": modified_count,
                "matched": matched_count
            }

            pipeline_logger.success(f"Upserted {len(posts_data)} posts: {stats}")
            performance_monitor.set_metric("mongodb_posts_upserted", len(posts_data))

            return stats

        except Exception as e:
            pipeline_logger.error(f"Failed to upsert raw posts: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "mongodb_get_unprocessed")
    def get_unprocessed_posts(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get unprocessed posts from MongoDB.

        Args:
            limit: Maximum number of posts to return

        Returns:
            List of unprocessed post documents
        """
        try:
            db = self._get_database()
            collection = db[self.raw_posts_collection]

            # Query for unprocessed posts
            query = {"processed": False}
            cursor = collection.find(query).sort("created_at", ASCENDING)

            if limit:
                cursor = cursor.limit(limit)

            posts = list(cursor)

            pipeline_logger.info(f"Retrieved {len(posts)} unprocessed posts from MongoDB")
            performance_monitor.set_metric("unprocessed_posts_retrieved", len(posts))

            return posts

        except Exception as e:
            pipeline_logger.error(f"Failed to get unprocessed posts: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "mongodb_get_all_posts")
    def get_posts_by_criteria(self,
                             processed: Optional[bool] = None,
                             date_from: Optional[datetime] = None,
                             date_to: Optional[datetime] = None,
                             limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get posts by specific criteria.

        Args:
            processed: Filter by processed status
            date_from: Filter posts created after this date
            date_to: Filter posts created before this date
            limit: Maximum number of posts to return

        Returns:
            List of post documents matching criteria
        """
        try:
            db = self._get_database()
            collection = db[self.raw_posts_collection]

            # Build query
            query = {}

            if processed is not None:
                query["processed"] = processed

            if date_from or date_to:
                query["created_at"] = {}
                if date_from:
                    query["created_at"]["$gte"] = date_from
                if date_to:
                    query["created_at"]["$lte"] = date_to

            # Execute query
            cursor = collection.find(query).sort("created_at", DESCENDING)

            if limit:
                cursor = cursor.limit(limit)

            posts = list(cursor)

            pipeline_logger.info(f"Retrieved {len(posts)} posts matching criteria")
            return posts

        except Exception as e:
            pipeline_logger.error(f"Failed to get posts by criteria: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "mongodb_mark_processed")
    def mark_posts_as_processed(self, post_ids: List[ObjectId]) -> int:
        """
        Mark posts as processed in MongoDB.

        Args:
            post_ids: List of post ObjectIds to mark as processed

        Returns:
            Number of posts updated
        """
        try:
            if not post_ids:
                return 0

            db = self._get_database()
            collection = db[self.raw_posts_collection]

            # Update posts to mark as processed
            result = collection.update_many(
                {"_id": {"$in": post_ids}},
                {
                    "$set": {
                        "processed": True,
                        "processed_at": datetime.now(timezone.utc)
                    }
                }
            )

            pipeline_logger.info(f"Marked {result.modified_count} posts as processed")
            performance_monitor.increment_counter("posts_marked_processed", result.modified_count)

            return result.modified_count

        except Exception as e:
            pipeline_logger.error(f"Failed to mark posts as processed: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "mongodb_save_processed_hooks")
    def save_processed_hooks(self, processed_data: List[Dict[str, Any]]) -> List[ObjectId]:
        """
        Save processed hooks data to MongoDB.

        Args:
            processed_data: List of processed hook dictionaries

        Returns:
            List of inserted ObjectIds
        """
        try:
            if not processed_data:
                return []

            db = self._get_database()
            collection = db[self.processed_hooks_collection]

            current_time = datetime.now(timezone.utc)

            # Prepare documents with metadata
            documents = []
            for data in processed_data:
                document = {
                    **data,
                    "processed_at": current_time,
                    "pinecone_synced": False,
                    "pinecone_synced_at": None
                }
                documents.append(document)

            # Insert documents
            result = collection.insert_many(documents)

            pipeline_logger.success(f"Saved {len(result.inserted_ids)} processed hooks to MongoDB")
            performance_monitor.increment_counter("processed_hooks_saved", len(result.inserted_ids))

            return result.inserted_ids

        except Exception as e:
            pipeline_logger.error(f"Failed to save processed hooks: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "mongodb_get_unsynced_hooks")
    def get_unsynced_hooks(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get processed hooks that haven't been synced to Pinecone.

        Args:
            limit: Maximum number of hooks to return

        Returns:
            List of unsynced hook documents
        """
        try:
            db = self._get_database()
            collection = db[self.processed_hooks_collection]

            # Query for unsynced hooks
            query = {"pinecone_synced": False}
            cursor = collection.find(query).sort("processed_at", ASCENDING)

            if limit:
                cursor = cursor.limit(limit)

            hooks = list(cursor)

            pipeline_logger.info(f"Retrieved {len(hooks)} unsynced hooks from MongoDB")
            return hooks

        except Exception as e:
            pipeline_logger.error(f"Failed to get unsynced hooks: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "mongodb_mark_synced")
    def mark_hooks_as_synced(self, hook_ids: List[ObjectId]) -> int:
        """
        Mark hooks as synced to Pinecone.

        Args:
            hook_ids: List of hook ObjectIds to mark as synced

        Returns:
            Number of hooks updated
        """
        try:
            if not hook_ids:
                return 0

            db = self._get_database()
            collection = db[self.processed_hooks_collection]

            # Update hooks to mark as synced
            result = collection.update_many(
                {"_id": {"$in": hook_ids}},
                {
                    "$set": {
                        "pinecone_synced": True,
                        "pinecone_synced_at": datetime.now(timezone.utc)
                    }
                }
            )

            pipeline_logger.info(f"Marked {result.modified_count} hooks as synced to Pinecone")
            performance_monitor.increment_counter("hooks_marked_synced", result.modified_count)

            return result.modified_count

        except Exception as e:
            pipeline_logger.error(f"Failed to mark hooks as synced: {str(e)}")
            raise

    def get_database_stats(self) -> Dict[str, Any]:
        """
        Get database statistics.

        Returns:
            Dictionary containing database statistics
        """
        try:
            db = self._get_database()

            # Get collection stats
            raw_posts_count = db[self.raw_posts_collection].count_documents({})
            processed_posts_count = db[self.raw_posts_collection].count_documents({"processed": True})
            unprocessed_posts_count = db[self.raw_posts_collection].count_documents({"processed": False})

            processed_hooks_count = db[self.processed_hooks_collection].count_documents({})
            synced_hooks_count = db[self.processed_hooks_collection].count_documents({"pinecone_synced": True})
            unsynced_hooks_count = db[self.processed_hooks_collection].count_documents({"pinecone_synced": False})

            # Get database size
            db_stats = db.command("dbStats")

            stats = {
                "database_name": self.database_name,
                "database_size_mb": round(db_stats.get("dataSize", 0) / (1024 * 1024), 2),
                "collections": {
                    "raw_posts": {
                        "total": raw_posts_count,
                        "processed": processed_posts_count,
                        "unprocessed": unprocessed_posts_count
                    },
                    "processed_hooks": {
                        "total": processed_hooks_count,
                        "synced_to_pinecone": synced_hooks_count,
                        "unsynced": unsynced_hooks_count
                    }
                }
            }

            pipeline_logger.info("Retrieved MongoDB database statistics")
            return stats

        except Exception as e:
            pipeline_logger.error(f"Failed to get database stats: {str(e)}")
            raise

    def cleanup_old_data(self, days_old: int = 90) -> Dict[str, int]:
        """
        Clean up old processed data to manage database size.

        Args:
            days_old: Remove data older than this many days

        Returns:
            Dictionary with cleanup statistics
        """
        try:
            db = self._get_database()
            cutoff_date = datetime.now(timezone.utc) - pd.Timedelta(days=days_old)

            # Remove old processed hooks that are synced
            hooks_result = db[self.processed_hooks_collection].delete_many({
                "pinecone_synced": True,
                "processed_at": {"$lt": cutoff_date}
            })

            # Remove old raw posts that are processed
            posts_result = db[self.raw_posts_collection].delete_many({
                "processed": True,
                "processed_at": {"$lt": cutoff_date}
            })

            cleanup_stats = {
                "processed_hooks_removed": hooks_result.deleted_count,
                "raw_posts_removed": posts_result.deleted_count
            }

            pipeline_logger.info(f"Cleanup completed: {cleanup_stats}")
            return cleanup_stats

        except Exception as e:
            pipeline_logger.error(f"Failed to cleanup old data: {str(e)}")
            raise

    def reset_processing_status(self) -> int:
        """
        Reset processing status for all posts (useful for reprocessing).

        Returns:
            Number of posts reset
        """
        try:
            db = self._get_database()
            collection = db[self.raw_posts_collection]

            result = collection.update_many(
                {},
                {
                    "$set": {"processed": False},
                    "$unset": {"processed_at": ""}
                }
            )

            pipeline_logger.info(f"Reset processing status for {result.modified_count} posts")
            return result.modified_count

        except Exception as e:
            pipeline_logger.error(f"Failed to reset processing status: {str(e)}")
            raise

    def close(self) -> None:
        """Close MongoDB connection."""
        if self._client:
            self._client.close()
            self._client = None
            self._database = None
            pipeline_logger.info("MongoDB connection closed")

    def __del__(self):
        """Cleanup when object is destroyed."""
        self.close()
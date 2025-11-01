"""
LinkedIn Hook Analysis Pipeline - Pinecone Vector Database Operations
Handles vector storage, indexing, and similarity search using Pinecone.
"""

import time
from typing import List, Dict, Any, Optional, Tuple, Union
import numpy as np
import pandas as pd
import pinecone
from pinecone import Pinecone, Index

from config import CONFIG
from src.utils import pipeline_logger, performance_monitor, timing_decorator, retry_with_logging
from src.database import MongoDBClient


class PineconeClient:
    """Client for managing LinkedIn hook vectors in Pinecone with MongoDB integration."""

    def __init__(self,
                 api_key: Optional[str] = None,
                 environment: Optional[str] = None,
                 index_name: Optional[str] = None,
                 mongodb_client: Optional[MongoDBClient] = None):
        """
        Initialize Pinecone client.

        Args:
            api_key: Pinecone API key
            environment: Pinecone environment
            index_name: Name of the Pinecone index
            mongodb_client: Optional MongoDB client for sync tracking
        """
        self.api_key = api_key or CONFIG.pinecone.api_key
        self.environment = environment or CONFIG.pinecone.environment
        self.index_name = index_name or CONFIG.pinecone.index_name
        self.dimension = CONFIG.pinecone.dimension
        self.metric = CONFIG.pinecone.metric

        self._pc = None
        self._index = None

        # MongoDB integration for sync tracking
        self.mongodb_client = mongodb_client
        self.use_mongodb = mongodb_client is not None and not CONFIG.legacy_mode

        pipeline_logger.info(f"Initialized Pinecone client (index: {self.index_name}, MongoDB integration: {self.use_mongodb})")

    def _get_pinecone_client(self) -> Pinecone:
        """Get authenticated Pinecone client."""
        if self._pc is None:
            try:
                self._pc = Pinecone(api_key=self.api_key)
                pipeline_logger.success("Successfully authenticated with Pinecone")
            except Exception as e:
                pipeline_logger.error(f"Failed to authenticate with Pinecone: {str(e)}")
                raise
        return self._pc

    def _get_index(self) -> Index:
        """Get Pinecone index instance."""
        if self._index is None:
            try:
                pc = self._get_pinecone_client()
                self._index = pc.Index(self.index_name)
                pipeline_logger.success(f"Connected to Pinecone index: {self.index_name}")
            except Exception as e:
                pipeline_logger.error(f"Failed to connect to index {self.index_name}: {str(e)}")
                raise
        return self._index

    @retry_with_logging(pipeline_logger, max_retries=CONFIG.processing.max_retries)
    def test_connection(self) -> bool:
        """
        Test connection to Pinecone.

        Returns:
            True if connection is successful

        Raises:
            Exception: If connection fails
        """
        try:
            pc = self._get_pinecone_client()
            indexes = pc.list_indexes()
            pipeline_logger.info(f"Successfully connected to Pinecone. Available indexes: {[idx.name for idx in indexes]}")
            return True
        except Exception as e:
            pipeline_logger.error(f"Pinecone connection test failed: {str(e)}")
            raise

    def create_index(self, dimension: Optional[int] = None) -> bool:
        """
        Create a new Pinecone index.

        Args:
            dimension: Vector dimension (uses config default if None)

        Returns:
            True if index was created successfully
        """
        dimension = dimension or self.dimension

        try:
            pc = self._get_pinecone_client()

            # Check if index already exists
            existing_indexes = [idx.name for idx in pc.list_indexes()]
            if self.index_name in existing_indexes:
                pipeline_logger.info(f"Index {self.index_name} already exists")
                return True

            # Create the index
            pipeline_logger.info(f"Creating Pinecone index: {self.index_name}")

            pc.create_index(
                name=self.index_name,
                dimension=dimension,
                metric=self.metric,
                spec=pinecone.ServerlessSpec(
                    cloud='aws',
                    region='us-east-1'  # Use appropriate region
                )
            )

            # Wait for index to be ready
            pipeline_logger.info("Waiting for index to be ready...")
            while not pc.describe_index(self.index_name).status['ready']:
                time.sleep(1)

            pipeline_logger.success(f"Index {self.index_name} created successfully")
            return True

        except Exception as e:
            pipeline_logger.error(f"Failed to create index: {str(e)}")
            raise

    def get_index_info(self) -> Dict[str, Any]:
        """
        Get information about the current index.

        Returns:
            Dictionary containing index information
        """
        try:
            pc = self._get_pinecone_client()
            index_info = pc.describe_index(self.index_name)

            info = {
                'name': index_info.name,
                'dimension': index_info.dimension,
                'metric': index_info.metric,
                'host': index_info.host,
                'status': index_info.status
            }

            # Get index statistics
            index = self._get_index()
            stats = index.describe_index_stats()
            info['total_vector_count'] = stats.total_vector_count
            info['namespaces'] = stats.namespaces

            pipeline_logger.info(f"Retrieved info for index {self.index_name}")
            return info

        except Exception as e:
            pipeline_logger.error(f"Failed to get index info: {str(e)}")
            raise

    def prepare_vectors_for_upload(self,
                                 df: pd.DataFrame,
                                 embeddings: np.ndarray,
                                 id_column: str = 'unique_id') -> List[Dict[str, Any]]:
        """
        Prepare vectors and metadata for Pinecone upload.

        Args:
            df: DataFrame containing metadata
            embeddings: Embedding vectors
            id_column: Column name for vector IDs

        Returns:
            List of vectors formatted for Pinecone
        """
        if len(df) != len(embeddings):
            raise ValueError(f"DataFrame length ({len(df)}) doesn't match embeddings length ({len(embeddings)})")

        vectors = []
        for idx, (_, row) in enumerate(df.iterrows()):
            # Convert numpy types to Python native types for JSON serialization
            metadata = {}
            for col, value in row.items():
                if col == id_column:
                    continue  # Skip ID column as it's used as vector ID

                # Convert numpy/pandas types to native Python types
                if pd.isna(value):
                    metadata[col] = None
                elif isinstance(value, (np.integer, np.int64, np.int32)):
                    metadata[col] = int(value)
                elif isinstance(value, (np.floating, np.float64, np.float32)):
                    metadata[col] = float(value)
                elif isinstance(value, (np.bool_, bool)):
                    metadata[col] = bool(value)
                else:
                    metadata[col] = str(value)

            vector = {
                'id': str(row[id_column]),
                'values': embeddings[idx].tolist(),
                'metadata': metadata
            }
            vectors.append(vector)

        pipeline_logger.info(f"Prepared {len(vectors)} vectors for upload")
        return vectors

    @timing_decorator(performance_monitor, "vector_upload")
    @retry_with_logging(pipeline_logger, max_retries=CONFIG.processing.max_retries)
    def upload_vectors_batch(self, vectors: List[Dict[str, Any]]) -> bool:
        """
        Upload a batch of vectors to Pinecone.

        Args:
            vectors: List of vectors to upload

        Returns:
            True if upload was successful
        """
        try:
            index = self._get_index()

            pipeline_logger.debug(f"Uploading batch of {len(vectors)} vectors")

            # Upload vectors
            upsert_response = index.upsert(vectors=vectors)

            # Check response
            upserted_count = upsert_response.get('upserted_count', 0)
            if upserted_count != len(vectors):
                pipeline_logger.warning(
                    f"Upserted count ({upserted_count}) doesn't match batch size ({len(vectors)})"
                )

            performance_monitor.increment_counter("vectors_uploaded", upserted_count)
            pipeline_logger.debug(f"Successfully uploaded {upserted_count} vectors")

            return True

        except Exception as e:
            pipeline_logger.error(f"Failed to upload vector batch: {str(e)}")
            raise

    def upload_dataframe(self,
                        df: pd.DataFrame,
                        embeddings: np.ndarray,
                        batch_size: Optional[int] = None,
                        id_column: str = 'unique_id') -> bool:
        """
        Upload complete DataFrame with embeddings to Pinecone.

        Args:
            df: DataFrame containing metadata
            embeddings: Embedding vectors
            batch_size: Batch size for uploads
            id_column: Column name for vector IDs

        Returns:
            True if all uploads were successful
        """
        batch_size = batch_size or CONFIG.processing.batch_size

        pipeline_logger.info(f"Starting upload of {len(df)} vectors to Pinecone")

        # Prepare all vectors
        vectors = self.prepare_vectors_for_upload(df, embeddings, id_column)

        # Upload in batches
        total_batches = (len(vectors) + batch_size - 1) // batch_size
        successful_uploads = 0

        with pipeline_logger.progress_context(
            f"Uploading vectors (batch size: {batch_size})",
            total=total_batches
        ) as (progress, task):

            for i in range(0, len(vectors), batch_size):
                batch = vectors[i:i + batch_size]

                try:
                    self.upload_vectors_batch(batch)
                    successful_uploads += len(batch)

                    progress.update(task, advance=1)

                    # Rate limiting to avoid API limits
                    if CONFIG.processing.rate_limit_delay > 0:
                        time.sleep(CONFIG.processing.rate_limit_delay)

                except Exception as e:
                    pipeline_logger.error(f"Failed to upload batch {i//batch_size + 1}: {str(e)}")
                    continue

        pipeline_logger.success(f"Upload completed. {successful_uploads}/{len(vectors)} vectors uploaded")
        performance_monitor.set_metric("total_vectors_in_pinecone", successful_uploads)

        return successful_uploads == len(vectors)

    def upload_mongodb_hooks_to_pinecone(self, batch_size: Optional[int] = None) -> Dict[str, Any]:
        """
        Upload unsynced hooks from MongoDB to Pinecone.

        Args:
            batch_size: Batch size for processing

        Returns:
            Dictionary with upload statistics
        """
        if not self.use_mongodb:
            raise ValueError("MongoDB integration not available")

        batch_size = batch_size or CONFIG.processing.batch_size

        try:
            pipeline_logger.info("Starting MongoDB hooks to Pinecone sync")

            # Get unsynced hooks from MongoDB
            unsynced_hooks = self.mongodb_client.get_unsynced_hooks()

            if not unsynced_hooks:
                pipeline_logger.info("No unsynced hooks found in MongoDB")
                return {
                    "total_hooks": 0,
                    "uploaded": 0,
                    "failed": 0,
                    "mongodb_ids_synced": []
                }

            pipeline_logger.info(f"Found {len(unsynced_hooks)} unsynced hooks in MongoDB")

            # Convert to DataFrame for processing
            df = pd.DataFrame(unsynced_hooks)

            # Use MongoDB ObjectId as vector ID if available, otherwise use unique_id
            if 'mongodb_hook_id' in df.columns:
                id_column = 'mongodb_hook_id'
            elif '_id' in df.columns:
                # Convert ObjectId to string for Pinecone
                df['mongodb_id'] = df['_id'].astype(str)
                id_column = 'mongodb_id'
            else:
                id_column = 'unique_id'

            # Get embeddings (assume they're stored in the DataFrame or need to be generated)
            # For now, we'll assume embeddings need to be generated
            from src.embeddings import EmbeddingGenerator

            embedding_generator = EmbeddingGenerator()
            _, embeddings = embedding_generator.process_dataframe_embeddings(
                df, 'Hook_First_Two_Lines'
            )

            # Prepare vectors for upload
            vectors = self.prepare_vectors_for_upload(df, embeddings, id_column)

            # Upload to Pinecone in batches
            uploaded_count = 0
            failed_count = 0
            synced_mongodb_ids = []

            total_batches = (len(vectors) + batch_size - 1) // batch_size

            with pipeline_logger.progress_context(
                f"Syncing MongoDB hooks to Pinecone (batch size: {batch_size})",
                total=total_batches
            ) as (progress, task):

                for i in range(0, len(vectors), batch_size):
                    batch = vectors[i:i + batch_size]
                    batch_hooks = unsynced_hooks[i:i + batch_size]

                    try:
                        self.upload_vectors_batch(batch)
                        uploaded_count += len(batch)

                        # Track successfully uploaded MongoDB IDs
                        batch_ids = [hook['_id'] for hook in batch_hooks]
                        synced_mongodb_ids.extend(batch_ids)

                        progress.update(task, advance=1)

                        # Rate limiting
                        if CONFIG.processing.rate_limit_delay > 0:
                            time.sleep(CONFIG.processing.rate_limit_delay)

                    except Exception as e:
                        pipeline_logger.error(f"Failed to upload batch {i//batch_size + 1}: {str(e)}")
                        failed_count += len(batch)
                        continue

            # Mark successfully uploaded hooks as synced in MongoDB
            if synced_mongodb_ids:
                marked_count = self.mongodb_client.mark_hooks_as_synced(synced_mongodb_ids)
                pipeline_logger.success(f"Marked {marked_count} hooks as synced in MongoDB")

            stats = {
                "total_hooks": len(unsynced_hooks),
                "uploaded": uploaded_count,
                "failed": failed_count,
                "mongodb_ids_synced": len(synced_mongodb_ids)
            }

            pipeline_logger.success(f"MongoDB to Pinecone sync completed: {stats}")
            performance_monitor.set_metric("mongodb_to_pinecone_sync_completed", 1)

            return stats

        except Exception as e:
            pipeline_logger.error(f"Failed to sync MongoDB hooks to Pinecone: {str(e)}")
            raise

    def get_sync_status(self) -> Dict[str, Any]:
        """
        Get synchronization status between MongoDB and Pinecone.

        Returns:
            Dictionary with sync status information
        """
        if not self.use_mongodb:
            return {"error": "MongoDB integration not available"}

        try:
            # Get MongoDB stats
            mongodb_stats = self.mongodb_client.get_database_stats()

            # Get Pinecone stats
            pinecone_stats = self.get_index_stats()

            # Calculate sync status
            processed_hooks = mongodb_stats["collections"]["processed_hooks"]["total"]
            synced_hooks = mongodb_stats["collections"]["processed_hooks"]["synced_to_pinecone"]
            unsynced_hooks = mongodb_stats["collections"]["processed_hooks"]["unsynced"]
            pinecone_vectors = pinecone_stats["total_vector_count"]

            sync_status = {
                "mongodb": {
                    "processed_hooks": processed_hooks,
                    "synced_hooks": synced_hooks,
                    "unsynced_hooks": unsynced_hooks
                },
                "pinecone": {
                    "total_vectors": pinecone_vectors
                },
                "sync_health": {
                    "sync_percentage": (synced_hooks / processed_hooks * 100) if processed_hooks > 0 else 0,
                    "needs_sync": unsynced_hooks > 0,
                    "potential_issues": pinecone_vectors != synced_hooks
                }
            }

            return sync_status

        except Exception as e:
            pipeline_logger.error(f"Failed to get sync status: {str(e)}")
            return {"error": str(e)}

    @timing_decorator(performance_monitor, "vector_search")
    def search_similar_hooks(self,
                           query_embedding: np.ndarray,
                           top_k: int = 10,
                           filter_dict: Optional[Dict[str, Any]] = None,
                           include_metadata: bool = True) -> List[Dict[str, Any]]:
        """
        Search for similar hooks using vector similarity.

        Args:
            query_embedding: Query vector
            top_k: Number of results to return
            filter_dict: Optional metadata filters
            include_metadata: Whether to include metadata in results

        Returns:
            List of similar hooks with scores and metadata
        """
        try:
            index = self._get_index()

            pipeline_logger.debug(f"Searching for {top_k} similar hooks")

            # Perform search
            query_response = index.query(
                vector=query_embedding.tolist(),
                top_k=top_k,
                filter=filter_dict,
                include_metadata=include_metadata,
                include_values=False
            )

            results = []
            for match in query_response.matches:
                result = {
                    'id': match.id,
                    'score': float(match.score)
                }
                if include_metadata and match.metadata:
                    result['metadata'] = match.metadata

                results.append(result)

            pipeline_logger.debug(f"Found {len(results)} similar hooks")
            performance_monitor.increment_counter("searches_performed")

            return results

        except Exception as e:
            pipeline_logger.error(f"Failed to search similar hooks: {str(e)}")
            raise

    def search_by_text(self,
                      query_text: str,
                      embedding_generator,
                      top_k: int = 10,
                      filter_dict: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Search for similar hooks using text query.

        Args:
            query_text: Text query to search for
            embedding_generator: EmbeddingGenerator instance
            top_k: Number of results to return
            filter_dict: Optional metadata filters

        Returns:
            List of similar hooks with scores and metadata
        """
        try:
            # Generate embedding for query text
            query_embedding = embedding_generator.generate_single_embedding(query_text)

            # Perform search
            results = self.search_similar_hooks(
                query_embedding=query_embedding,
                top_k=top_k,
                filter_dict=filter_dict
            )

            pipeline_logger.info(f"Text search for '{query_text}' returned {len(results)} results")
            return results

        except Exception as e:
            pipeline_logger.error(f"Failed to search by text: {str(e)}")
            raise

    def get_vector_by_id(self, vector_id: str, include_metadata: bool = True) -> Optional[Dict[str, Any]]:
        """
        Fetch a specific vector by ID.

        Args:
            vector_id: Vector ID to fetch
            include_metadata: Whether to include metadata

        Returns:
            Vector data or None if not found
        """
        try:
            index = self._get_index()

            fetch_response = index.fetch(
                ids=[vector_id],
                include_metadata=include_metadata
            )

            if vector_id in fetch_response.vectors:
                vector_data = fetch_response.vectors[vector_id]
                result = {
                    'id': vector_id,
                    'values': vector_data.values if hasattr(vector_data, 'values') else None
                }
                if include_metadata and hasattr(vector_data, 'metadata'):
                    result['metadata'] = vector_data.metadata

                return result

            return None

        except Exception as e:
            pipeline_logger.error(f"Failed to fetch vector {vector_id}: {str(e)}")
            raise

    def delete_vectors(self, vector_ids: List[str]) -> bool:
        """
        Delete vectors by IDs.

        Args:
            vector_ids: List of vector IDs to delete

        Returns:
            True if deletion was successful
        """
        try:
            index = self._get_index()

            delete_response = index.delete(ids=vector_ids)
            pipeline_logger.info(f"Deleted {len(vector_ids)} vectors")

            return True

        except Exception as e:
            pipeline_logger.error(f"Failed to delete vectors: {str(e)}")
            raise

    def clear_index(self) -> bool:
        """
        Clear all vectors from the index.

        Returns:
            True if clearing was successful
        """
        try:
            index = self._get_index()

            # Delete all vectors
            index.delete(delete_all=True)
            pipeline_logger.warning("Cleared all vectors from index")

            return True

        except Exception as e:
            pipeline_logger.error(f"Failed to clear index: {str(e)}")
            raise

    def get_index_stats(self) -> Dict[str, Any]:
        """
        Get current index statistics.

        Returns:
            Dictionary containing index statistics
        """
        try:
            index = self._get_index()
            stats = index.describe_index_stats()

            return {
                'total_vector_count': stats.total_vector_count,
                'dimension': stats.dimension if hasattr(stats, 'dimension') else self.dimension,
                'index_fullness': stats.index_fullness if hasattr(stats, 'index_fullness') else None,
                'namespaces': dict(stats.namespaces) if stats.namespaces else {}
            }

        except Exception as e:
            pipeline_logger.error(f"Failed to get index stats: {str(e)}")
            raise

    def close(self) -> None:
        """Clean up resources."""
        self._index = None
        self._pc = None
        pipeline_logger.info("Pinecone client closed")
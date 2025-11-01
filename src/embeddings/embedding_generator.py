"""
LinkedIn Hook Analysis Pipeline - Embedding Generation
Generates embeddings using Google's EmbeddingGemma-300m model for vector search.
"""

import os
import gc
import time
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import pandas as pd
import torch
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer, AutoModel
from tqdm import tqdm

from config import CONFIG
from src.utils import pipeline_logger, performance_monitor, timing_decorator, retry_with_logging


class EmbeddingGenerator:
    """Generates embeddings for LinkedIn hook text using EmbeddingGemma-300m."""

    def __init__(self,
                 model_name: Optional[str] = None,
                 device: Optional[str] = None,
                 max_length: Optional[int] = None):
        """
        Initialize the embedding generator.

        Args:
            model_name: HuggingFace model name
            device: Device to run model on ('cpu', 'cuda', 'auto')
            max_length: Maximum token length for input text
        """
        self.model_name = model_name or CONFIG.embedding.model_name
        self.max_length = max_length or CONFIG.embedding.max_length
        self.batch_size = CONFIG.embedding.batch_size
        self.huggingface_token = CONFIG.embedding.huggingface_token

        # Determine device
        if device == "auto" or device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device

        self.model = None
        self.tokenizer = None

        pipeline_logger.info(f"Initialized embedding generator with model: {self.model_name}")
        pipeline_logger.info(f"Device: {self.device}, Max length: {self.max_length}")

    def _setup_model(self) -> None:
        """Load and setup the embedding model."""
        try:
            pipeline_logger.info(f"Loading embedding model: {self.model_name}")

            # Set up authentication if token is provided
            auth_kwargs = {}
            if self.huggingface_token:
                auth_kwargs['use_auth_token'] = self.huggingface_token

            # Try to load as SentenceTransformer first (recommended)
            try:
                self.model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                    **auth_kwargs
                )
                pipeline_logger.success("Model loaded successfully using SentenceTransformers")

            except Exception as e:
                pipeline_logger.warning(f"SentenceTransformers loading failed: {e}")
                pipeline_logger.info("Attempting to load using transformers library...")

                # Fallback to transformers library
                self.tokenizer = AutoTokenizer.from_pretrained(
                    self.model_name,
                    **auth_kwargs
                )
                self.model = AutoModel.from_pretrained(
                    self.model_name,
                    **auth_kwargs
                ).to(self.device)

                pipeline_logger.success("Model loaded successfully using transformers")

        except Exception as e:
            pipeline_logger.error(f"Failed to load embedding model: {str(e)}")
            raise

    def _get_model(self):
        """Get the loaded model, loading it if necessary."""
        if self.model is None:
            self._setup_model()
        return self.model

    def _prepare_text_for_embedding(self, text: str) -> str:
        """
        Prepare text for embedding generation with Retrieval-document prompt.

        Args:
            text: Input text

        Returns:
            Formatted text optimized for search tasks
        """
        if not text or pd.isna(text):
            return ""

        # Clean the text
        cleaned_text = str(text).strip()

        # Use "Retrieval-document" prompt for EmbeddingGemma to optimize for search tasks
        formatted_text = f"Retrieval-document: {cleaned_text}"

        return formatted_text

    @timing_decorator(performance_monitor, "single_embedding")
    def generate_single_embedding(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single text.

        Args:
            text: Input text

        Returns:
            Embedding vector as numpy array
        """
        try:
            model = self._get_model()
            prepared_text = self._prepare_text_for_embedding(text)

            if isinstance(model, SentenceTransformer):
                # Using SentenceTransformer
                embedding = model.encode(
                    prepared_text,
                    convert_to_tensor=False,
                    normalize_embeddings=True
                )
            else:
                # Using transformers library
                inputs = self.tokenizer(
                    prepared_text,
                    return_tensors="pt",
                    max_length=self.max_length,
                    truncation=True,
                    padding=True
                ).to(self.device)

                with torch.no_grad():
                    outputs = model(**inputs)
                    # Use mean pooling of last hidden states
                    embedding = outputs.last_hidden_state.mean(dim=1).cpu().numpy()[0]

            return embedding

        except Exception as e:
            pipeline_logger.error(f"Failed to generate embedding for text: {str(e)}")
            raise

    @timing_decorator(performance_monitor, "batch_embeddings")
    @retry_with_logging(pipeline_logger, max_retries=2)
    def generate_batch_embeddings(self, texts: List[str]) -> np.ndarray:
        """
        Generate embeddings for a batch of texts.

        Args:
            texts: List of input texts

        Returns:
            Array of embeddings with shape (n_texts, embedding_dim)
        """
        try:
            if not texts:
                return np.array([])

            model = self._get_model()
            prepared_texts = [self._prepare_text_for_embedding(text) for text in texts]

            pipeline_logger.debug(f"Generating embeddings for batch of {len(texts)} texts")

            if isinstance(model, SentenceTransformer):
                # Using SentenceTransformer - more efficient for batches
                embeddings = model.encode(
                    prepared_texts,
                    batch_size=self.batch_size,
                    convert_to_tensor=False,
                    normalize_embeddings=True,
                    show_progress_bar=False
                )
            else:
                # Using transformers library - process in smaller batches
                embeddings = []
                for i in range(0, len(prepared_texts), self.batch_size):
                    batch_texts = prepared_texts[i:i + self.batch_size]

                    inputs = self.tokenizer(
                        batch_texts,
                        return_tensors="pt",
                        max_length=self.max_length,
                        truncation=True,
                        padding=True
                    ).to(self.device)

                    with torch.no_grad():
                        outputs = model(**inputs)
                        batch_embeddings = outputs.last_hidden_state.mean(dim=1).cpu().numpy()
                        embeddings.append(batch_embeddings)

                embeddings = np.vstack(embeddings)

            pipeline_logger.debug(f"Generated embeddings with shape: {embeddings.shape}")
            return embeddings

        except Exception as e:
            pipeline_logger.error(f"Failed to generate batch embeddings: {str(e)}")
            raise

    def process_dataframe_embeddings(self,
                                   df: pd.DataFrame,
                                   text_column: str = 'Hook_First_Two_Lines') -> Tuple[pd.DataFrame, np.ndarray]:
        """
        Process a DataFrame and generate embeddings for all texts.

        Args:
            df: DataFrame containing text data
            text_column: Column name containing text to embed

        Returns:
            Tuple of (DataFrame with embedding metadata, embeddings array)
        """
        pipeline_logger.info(f"Processing embeddings for {len(df)} texts from column '{text_column}'")

        if text_column not in df.columns:
            raise ValueError(f"Column '{text_column}' not found in DataFrame")

        # Extract texts
        texts = df[text_column].astype(str).tolist()

        # Generate embeddings with progress tracking
        all_embeddings = []
        total_batches = (len(texts) + self.batch_size - 1) // self.batch_size

        with pipeline_logger.progress_context(
            f"Generating embeddings (batch size: {self.batch_size})",
            total=total_batches
        ) as (progress, task):

            for i in range(0, len(texts), self.batch_size):
                batch_texts = texts[i:i + self.batch_size]

                try:
                    batch_embeddings = self.generate_batch_embeddings(batch_texts)
                    all_embeddings.append(batch_embeddings)

                    progress.update(task, advance=1)
                    performance_monitor.increment_counter("embedding_batches_processed")

                except Exception as e:
                    pipeline_logger.error(f"Failed to process batch {i//self.batch_size + 1}: {str(e)}")
                    # Continue with next batch instead of failing completely
                    continue

                # Memory management
                if i % (self.batch_size * 10) == 0:
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()

        # Combine all embeddings
        if not all_embeddings:
            raise ValueError("No embeddings were generated successfully")

        embeddings_array = np.vstack(all_embeddings)

        # Add embedding metadata to DataFrame
        result_df = df.copy()
        result_df['embedding_dimension'] = embeddings_array.shape[1]
        result_df['embedding_model'] = self.model_name
        result_df['embedding_generated_at'] = pd.Timestamp.now().isoformat()

        # Validate embeddings
        self._validate_embeddings(embeddings_array, len(df))

        pipeline_logger.success(
            f"Successfully generated {len(embeddings_array)} embeddings "
            f"with dimension {embeddings_array.shape[1]}"
        )

        performance_monitor.set_metric("total_embeddings_generated", len(embeddings_array))
        performance_monitor.set_metric("embedding_dimension", embeddings_array.shape[1])

        return result_df, embeddings_array

    def _validate_embeddings(self, embeddings: np.ndarray, expected_count: int) -> None:
        """
        Validate generated embeddings.

        Args:
            embeddings: Generated embeddings array
            expected_count: Expected number of embeddings

        Raises:
            ValueError: If validation fails
        """
        if embeddings.shape[0] != expected_count:
            raise ValueError(
                f"Embedding count mismatch: expected {expected_count}, got {embeddings.shape[0]}"
            )

        if len(embeddings.shape) != 2:
            raise ValueError(f"Embeddings should be 2D array, got shape: {embeddings.shape}")

        # Check for NaN or infinite values
        if np.isnan(embeddings).any():
            nan_count = np.isnan(embeddings).sum()
            pipeline_logger.warning(f"Found {nan_count} NaN values in embeddings")

        if np.isinf(embeddings).any():
            inf_count = np.isinf(embeddings).sum()
            pipeline_logger.warning(f"Found {inf_count} infinite values in embeddings")

        # Log embedding statistics
        embedding_stats = {
            'mean': float(np.mean(embeddings)),
            'std': float(np.std(embeddings)),
            'min': float(np.min(embeddings)),
            'max': float(np.max(embeddings))
        }

        pipeline_logger.debug(f"Embedding statistics: {embedding_stats}")

    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about the loaded model.

        Returns:
            Dictionary containing model information
        """
        model = self._get_model()

        info = {
            'model_name': self.model_name,
            'device': self.device,
            'max_length': self.max_length,
            'batch_size': self.batch_size,
            'model_type': type(model).__name__
        }

        if isinstance(model, SentenceTransformer):
            info['embedding_dimension'] = model.get_sentence_embedding_dimension()
        elif hasattr(model, 'config'):
            info['embedding_dimension'] = model.config.hidden_size

        return info

    def clear_memory(self) -> None:
        """Clear model from memory to free up resources."""
        if self.model is not None:
            del self.model
            self.model = None

        if self.tokenizer is not None:
            del self.tokenizer
            self.tokenizer = None

        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        pipeline_logger.info("Cleared embedding model from memory")

    def __del__(self):
        """Cleanup when object is destroyed."""
        self.clear_memory()
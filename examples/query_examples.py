"""
LinkedIn Hook Analysis Pipeline - Example Queries and Usage
Demonstrates how to use the vector search capabilities for finding similar hooks.
"""

import sys
from pathlib import Path
from typing import List, Dict, Any

# Add src to path for imports
sys.path.append(str(Path(__file__).parent.parent / "src"))

from src.embeddings import EmbeddingGenerator
from src.vector_store import PineconeClient
from src.utils import pipeline_logger


class HookSearchExamples:
    """Example queries and search patterns for LinkedIn hooks."""

    def __init__(self):
        """Initialize search components."""
        self.embedding_generator = EmbeddingGenerator()
        self.pinecone_client = PineconeClient()

        pipeline_logger.info("Initialized hook search examples")

    def search_by_topic(self, topic: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Search hooks by topic or theme.

        Args:
            topic: Topic to search for (e.g., "productivity", "career advice")
            top_k: Number of results to return

        Returns:
            List of similar hooks
        """
        query = f"LinkedIn post about {topic}"
        results = self.pinecone_client.search_by_text(query, self.embedding_generator, top_k)

        print(f"\n🔍 Searching for hooks about: {topic}")
        self._display_results(results)
        return results

    def search_high_engagement_hooks(self, min_engagement_rate: float = 5.0, top_k: int = 10) -> List[Dict[str, Any]]:
        """
        Search for high-engagement hooks.

        Args:
            min_engagement_rate: Minimum engagement rate percentage
            top_k: Number of results to return

        Returns:
            List of high-engagement hooks
        """
        # Create filter for high engagement
        filter_dict = {
            "engagement_rate": {"$gte": min_engagement_rate}
        }

        # Use a general query embedding
        query_embedding = self.embedding_generator.generate_single_embedding(
            "High engagement LinkedIn post hook"
        )

        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_dict=filter_dict
        )

        print(f"\n📈 High engagement hooks (≥{min_engagement_rate}%):")
        self._display_results(results)
        return results

    def search_by_performance_score(self, min_score: float = 5.0, top_k: int = 10) -> List[Dict[str, Any]]:
        """
        Search hooks by performance score.

        Args:
            min_score: Minimum performance score
            top_k: Number of results to return

        Returns:
            List of high-performing hooks
        """
        filter_dict = {
            "performance_score": {"$gte": min_score}
        }

        query_embedding = self.embedding_generator.generate_single_embedding(
            "High performing LinkedIn post"
        )

        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_dict=filter_dict
        )

        print(f"\n🚀 High performance hooks (score ≥{min_score}):")
        self._display_results(results)
        return results

    def search_viral_content(self, min_impressions: int = 10000, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Search for viral content based on impressions.

        Args:
            min_impressions: Minimum number of impressions
            top_k: Number of results to return

        Returns:
            List of viral hooks
        """
        filter_dict = {
            "Impressions": {"$gte": min_impressions}
        }

        query_embedding = self.embedding_generator.generate_single_embedding(
            "Viral LinkedIn post with high impressions"
        )

        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_dict=filter_dict
        )

        print(f"\n🔥 Viral content (≥{min_impressions:,} impressions):")
        self._display_results(results)
        return results

    def search_by_hook_length(self, min_length: int = 50, max_length: int = 200, top_k: int = 10) -> List[Dict[str, Any]]:
        """
        Search hooks by character length.

        Args:
            min_length: Minimum hook length
            max_length: Maximum hook length
            top_k: Number of results to return

        Returns:
            List of hooks within length range
        """
        filter_dict = {
            "hook_length": {
                "$gte": min_length,
                "$lte": max_length
            }
        }

        query_embedding = self.embedding_generator.generate_single_embedding(
            "Concise LinkedIn post hook"
        )

        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_dict=filter_dict
        )

        print(f"\n📏 Hooks with length {min_length}-{max_length} characters:")
        self._display_results(results)
        return results

    def find_similar_hooks(self, sample_hook: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Find hooks similar to a given sample.

        Args:
            sample_hook: Sample hook text to find similar ones
            top_k: Number of results to return

        Returns:
            List of similar hooks
        """
        results = self.pinecone_client.search_by_text(sample_hook, self.embedding_generator, top_k)

        print(f"\n🎯 Hooks similar to: '{sample_hook[:50]}...'")
        self._display_results(results)
        return results

    def analyze_hook_patterns(self, hook_type: str, top_k: int = 10) -> Dict[str, Any]:
        """
        Analyze patterns in specific types of hooks.

        Args:
            hook_type: Type of hook to analyze (e.g., "question", "story", "tip")
            top_k: Number of hooks to analyze

        Returns:
            Analysis results
        """
        # Search for hooks of specific type
        results = self.search_by_topic(hook_type, top_k)

        if not results:
            return {"error": f"No hooks found for type: {hook_type}"}

        # Analyze patterns
        engagement_rates = []
        performance_scores = []
        hook_lengths = []

        for result in results:
            metadata = result.get('metadata', {})
            if 'engagement_rate' in metadata:
                engagement_rates.append(metadata['engagement_rate'])
            if 'performance_score' in metadata:
                performance_scores.append(metadata['performance_score'])
            if 'hook_length' in metadata:
                hook_lengths.append(metadata['hook_length'])

        analysis = {
            'hook_type': hook_type,
            'sample_size': len(results),
            'avg_engagement_rate': sum(engagement_rates) / len(engagement_rates) if engagement_rates else 0,
            'avg_performance_score': sum(performance_scores) / len(performance_scores) if performance_scores else 0,
            'avg_hook_length': sum(hook_lengths) / len(hook_lengths) if hook_lengths else 0,
            'max_engagement_rate': max(engagement_rates) if engagement_rates else 0,
            'max_performance_score': max(performance_scores) if performance_scores else 0
        }

        print(f"\n📊 Analysis for '{hook_type}' hooks:")
        for key, value in analysis.items():
            if isinstance(value, float):
                print(f"  {key}: {value:.2f}")
            else:
                print(f"  {key}: {value}")

        return analysis

    def _display_results(self, results: List[Dict[str, Any]]) -> None:
        """Display search results in a formatted way."""
        if not results:
            print("  No results found.")
            return

        for i, result in enumerate(results, 1):
            score = result.get('score', 0)
            metadata = result.get('metadata', {})

            print(f"\n  {i}. Similarity Score: {score:.4f}")

            # Display hook text
            hook_text = metadata.get('Hook_First_Two_Lines', 'N/A')
            print(f"     Hook: {hook_text[:100]}{'...' if len(hook_text) > 100 else ''}")

            # Display key metrics
            if 'engagement_rate' in metadata:
                print(f"     Engagement Rate: {metadata['engagement_rate']}%")
            if 'performance_score' in metadata:
                print(f"     Performance Score: {metadata['performance_score']}")
            if 'Impressions' in metadata:
                print(f"     Impressions: {metadata['Impressions']:,}")
            if 'total_engagement' in metadata:
                print(f"     Total Engagement: {metadata['total_engagement']}")


def run_example_queries():
    """Run a comprehensive set of example queries."""
    print("🚀 LinkedIn Hook Analysis - Example Queries\n")

    try:
        search_examples = HookSearchExamples()

        # Example 1: Search by topic
        search_examples.search_by_topic("productivity tips", 3)

        # Example 2: High engagement hooks
        search_examples.search_high_engagement_hooks(3.0, 5)

        # Example 3: Viral content
        search_examples.search_viral_content(5000, 3)

        # Example 4: Hook length analysis
        search_examples.search_by_hook_length(50, 150, 5)

        # Example 5: Pattern analysis
        search_examples.analyze_hook_patterns("career advice", 5)

        # Example 6: Similar hooks
        sample_hook = "Here's the biggest mistake I see people make in their careers"
        search_examples.find_similar_hooks(sample_hook, 3)

        print("\n✅ Example queries completed successfully!")

    except Exception as e:
        print(f"❌ Error running examples: {str(e)}")


if __name__ == "__main__":
    run_example_queries()
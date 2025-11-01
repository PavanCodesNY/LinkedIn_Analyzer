"""
LinkedIn Hook Analysis Pipeline - Advanced Analytics Examples
Demonstrates advanced analytics and insights from the hook database.
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Tuple
import numpy as np
import pandas as pd
from collections import Counter

# Add src to path for imports
sys.path.append(str(Path(__file__).parent.parent / "src"))

from src.embeddings import EmbeddingGenerator
from src.vector_store import PineconeClient
from src.utils import pipeline_logger


class HookAnalytics:
    """Advanced analytics for LinkedIn hook performance."""

    def __init__(self):
        """Initialize analytics components."""
        self.embedding_generator = EmbeddingGenerator()
        self.pinecone_client = PineconeClient()

    def analyze_top_performers(self, metric: str = 'engagement_rate', top_n: int = 20) -> Dict[str, Any]:
        """
        Analyze top performing hooks by a specific metric.

        Args:
            metric: Metric to analyze ('engagement_rate', 'performance_score', 'Impressions')
            top_n: Number of top performers to analyze

        Returns:
            Analysis results
        """
        print(f"\n📊 Analyzing top {top_n} performers by {metric}")

        # Search for all hooks and sort by metric
        query_embedding = self.embedding_generator.generate_single_embedding("LinkedIn hook")

        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=1000  # Get large sample
        )

        # Sort by metric
        valid_results = [r for r in results if metric in r.get('metadata', {})]
        sorted_results = sorted(
            valid_results,
            key=lambda x: x['metadata'][metric],
            reverse=True
        )[:top_n]

        # Analyze patterns
        metrics_values = [r['metadata'][metric] for r in sorted_results]
        hook_lengths = [r['metadata'].get('hook_length', 0) for r in sorted_results]

        analysis = {
            'metric': metric,
            'top_n': top_n,
            'avg_metric_value': np.mean(metrics_values),
            'median_metric_value': np.median(metrics_values),
            'max_metric_value': max(metrics_values),
            'min_metric_value': min(metrics_values),
            'avg_hook_length': np.mean(hook_lengths),
            'top_hooks': []
        }

        # Get top hooks details
        for i, result in enumerate(sorted_results[:5]):
            metadata = result['metadata']
            analysis['top_hooks'].append({
                'rank': i + 1,
                'hook_text': metadata.get('Hook_First_Two_Lines', '')[:100],
                'metric_value': metadata[metric],
                'engagement_rate': metadata.get('engagement_rate'),
                'impressions': metadata.get('Impressions'),
                'hook_length': metadata.get('hook_length')
            })

        self._print_top_performers_analysis(analysis)
        return analysis

    def analyze_engagement_distribution(self) -> Dict[str, Any]:
        """Analyze the distribution of engagement rates."""
        print("\n📈 Analyzing engagement rate distribution")

        # Get large sample of hooks
        query_embedding = self.embedding_generator.generate_single_embedding("LinkedIn post")
        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=1000
        )

        engagement_rates = []
        for result in results:
            metadata = result.get('metadata', {})
            if 'engagement_rate' in metadata:
                engagement_rates.append(metadata['engagement_rate'])

        if not engagement_rates:
            return {'error': 'No engagement data found'}

        # Calculate distribution statistics
        analysis = {
            'total_hooks': len(engagement_rates),
            'mean': np.mean(engagement_rates),
            'median': np.median(engagement_rates),
            'std': np.std(engagement_rates),
            'min': min(engagement_rates),
            'max': max(engagement_rates),
            'percentiles': {
                '25th': np.percentile(engagement_rates, 25),
                '50th': np.percentile(engagement_rates, 50),
                '75th': np.percentile(engagement_rates, 75),
                '90th': np.percentile(engagement_rates, 90),
                '95th': np.percentile(engagement_rates, 95)
            },
            'distribution_categories': self._categorize_engagement(engagement_rates)
        }

        self._print_engagement_distribution(analysis)
        return analysis

    def find_hook_clusters(self, sample_size: int = 100) -> Dict[str, Any]:
        """
        Find clusters of similar hooks to identify patterns.

        Args:
            sample_size: Number of hooks to analyze

        Returns:
            Clustering analysis results
        """
        print(f"\n🎯 Finding hook clusters (sample size: {sample_size})")

        # Get sample of hooks with embeddings
        query_embedding = self.embedding_generator.generate_single_embedding("LinkedIn hook")
        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=sample_size
        )

        # For each hook, find its most similar hooks
        clusters = {}
        cluster_id = 0

        for i, result in enumerate(results[:20]):  # Analyze top 20 as cluster centers
            hook_text = result['metadata'].get('Hook_First_Two_Lines', '')
            if not hook_text:
                continue

            # Find similar hooks
            similar_hooks = self.pinecone_client.search_by_text(
                hook_text[:100],  # Use first 100 chars
                self.embedding_generator,
                top_k=10
            )

            # Create cluster
            cluster_hooks = []
            for similar in similar_hooks[1:6]:  # Skip first (same hook), take next 5
                if similar['score'] > 0.8:  # High similarity threshold
                    cluster_hooks.append({
                        'hook': similar['metadata'].get('Hook_First_Two_Lines', '')[:50],
                        'similarity': similar['score'],
                        'engagement_rate': similar['metadata'].get('engagement_rate')
                    })

            if cluster_hooks:
                clusters[f"cluster_{cluster_id}"] = {
                    'center_hook': hook_text[:50],
                    'center_engagement': result['metadata'].get('engagement_rate'),
                    'similar_hooks': cluster_hooks,
                    'avg_engagement': np.mean([h['engagement_rate'] for h in cluster_hooks if h['engagement_rate']])
                }
                cluster_id += 1

        self._print_clusters(clusters)
        return clusters

    def analyze_temporal_patterns(self) -> Dict[str, Any]:
        """Analyze performance patterns over time."""
        print("\n📅 Analyzing temporal patterns")

        # Get hooks with date information
        query_embedding = self.embedding_generator.generate_single_embedding("LinkedIn post")
        results = self.pinecone_client.search_similar_hooks(
            query_embedding=query_embedding,
            top_k=1000
        )

        # Group by time periods
        temporal_data = {}
        for result in results:
            metadata = result.get('metadata', {})
            date_str = metadata.get('Date')
            if date_str and 'engagement_rate' in metadata:
                # Simple month-year grouping
                try:
                    month_year = date_str[:7]  # Assuming YYYY-MM format
                    if month_year not in temporal_data:
                        temporal_data[month_year] = []
                    temporal_data[month_year].append(metadata['engagement_rate'])
                except:
                    continue

        # Calculate monthly averages
        monthly_stats = {}
        for month, engagement_rates in temporal_data.items():
            if len(engagement_rates) >= 3:  # Minimum sample size
                monthly_stats[month] = {
                    'avg_engagement': np.mean(engagement_rates),
                    'median_engagement': np.median(engagement_rates),
                    'post_count': len(engagement_rates),
                    'max_engagement': max(engagement_rates)
                }

        analysis = {
            'total_months_analyzed': len(monthly_stats),
            'monthly_stats': monthly_stats,
            'overall_trend': self._calculate_trend(monthly_stats)
        }

        self._print_temporal_analysis(analysis)
        return analysis

    def content_theme_analysis(self) -> Dict[str, Any]:
        """Analyze content themes and their performance."""
        print("\n🏷️ Analyzing content themes")

        # Define theme keywords
        themes = {
            'career_advice': ['career', 'job', 'work', 'professional', 'interview', 'resume'],
            'productivity': ['productivity', 'efficient', 'time', 'focus', 'goals', 'habits'],
            'leadership': ['leadership', 'team', 'manage', 'leader', 'decision', 'vision'],
            'networking': ['network', 'connection', 'relationship', 'meeting', 'contact'],
            'entrepreneurship': ['startup', 'business', 'entrepreneur', 'venture', 'company'],
            'personal_growth': ['growth', 'development', 'learning', 'skill', 'improve', 'better']
        }

        theme_analysis = {}

        for theme_name, keywords in themes.items():
            print(f"  Analyzing {theme_name}...")

            # Search for hooks containing theme keywords
            theme_hooks = []
            for keyword in keywords[:3]:  # Limit to avoid too many API calls
                query = f"LinkedIn post about {keyword}"
                results = self.pinecone_client.search_by_text(
                    query,
                    self.embedding_generator,
                    top_k=20
                )
                theme_hooks.extend(results)

            # Analyze theme performance
            if theme_hooks:
                engagement_rates = [
                    r['metadata'].get('engagement_rate', 0)
                    for r in theme_hooks
                    if 'metadata' in r and 'engagement_rate' in r['metadata']
                ]

                if engagement_rates:
                    theme_analysis[theme_name] = {
                        'sample_size': len(engagement_rates),
                        'avg_engagement': np.mean(engagement_rates),
                        'median_engagement': np.median(engagement_rates),
                        'max_engagement': max(engagement_rates),
                        'top_hook': max(theme_hooks, key=lambda x: x['metadata'].get('engagement_rate', 0))['metadata'].get('Hook_First_Two_Lines', '')[:100]
                    }

        self._print_theme_analysis(theme_analysis)
        return theme_analysis

    def _categorize_engagement(self, engagement_rates: List[float]) -> Dict[str, int]:
        """Categorize engagement rates into buckets."""
        categories = {
            'very_low': 0,    # 0-1%
            'low': 0,         # 1-2%
            'medium': 0,      # 2-5%
            'high': 0,        # 5-10%
            'very_high': 0    # 10%+
        }

        for rate in engagement_rates:
            if rate < 1:
                categories['very_low'] += 1
            elif rate < 2:
                categories['low'] += 1
            elif rate < 5:
                categories['medium'] += 1
            elif rate < 10:
                categories['high'] += 1
            else:
                categories['very_high'] += 1

        return categories

    def _calculate_trend(self, monthly_stats: Dict[str, Dict]) -> str:
        """Calculate overall trend from monthly data."""
        if len(monthly_stats) < 2:
            return "insufficient_data"

        months = sorted(monthly_stats.keys())
        values = [monthly_stats[month]['avg_engagement'] for month in months]

        # Simple trend calculation
        if len(values) >= 3:
            recent_avg = np.mean(values[-3:])
            earlier_avg = np.mean(values[:3])

            if recent_avg > earlier_avg * 1.1:
                return "improving"
            elif recent_avg < earlier_avg * 0.9:
                return "declining"
            else:
                return "stable"

        return "unclear"

    def _print_top_performers_analysis(self, analysis: Dict[str, Any]) -> None:
        """Print top performers analysis."""
        print(f"  Metric: {analysis['metric']}")
        print(f"  Average: {analysis['avg_metric_value']:.2f}")
        print(f"  Median: {analysis['median_metric_value']:.2f}")
        print(f"  Max: {analysis['max_metric_value']:.2f}")
        print(f"  Average hook length: {analysis['avg_hook_length']:.0f} characters")

        print(f"\n  Top 5 hooks:")
        for hook in analysis['top_hooks']:
            print(f"    {hook['rank']}. {hook['metric_value']:.2f} - {hook['hook_text']}...")

    def _print_engagement_distribution(self, analysis: Dict[str, Any]) -> None:
        """Print engagement distribution analysis."""
        print(f"  Total hooks analyzed: {analysis['total_hooks']}")
        print(f"  Mean engagement: {analysis['mean']:.2f}%")
        print(f"  Median engagement: {analysis['median']:.2f}%")
        print(f"  Standard deviation: {analysis['std']:.2f}%")

        print(f"\n  Percentiles:")
        for percentile, value in analysis['percentiles'].items():
            print(f"    {percentile}: {value:.2f}%")

        print(f"\n  Distribution:")
        for category, count in analysis['distribution_categories'].items():
            percentage = (count / analysis['total_hooks']) * 100
            print(f"    {category}: {count} hooks ({percentage:.1f}%)")

    def _print_clusters(self, clusters: Dict[str, Any]) -> None:
        """Print cluster analysis."""
        print(f"  Found {len(clusters)} hook clusters")

        for cluster_id, cluster_data in list(clusters.items())[:3]:  # Show top 3 clusters
            print(f"\n  {cluster_id}:")
            print(f"    Center: {cluster_data['center_hook']}...")
            print(f"    Center engagement: {cluster_data['center_engagement']:.2f}%")
            print(f"    Avg cluster engagement: {cluster_data['avg_engagement']:.2f}%")
            print(f"    Similar hooks: {len(cluster_data['similar_hooks'])}")

    def _print_temporal_analysis(self, analysis: Dict[str, Any]) -> None:
        """Print temporal analysis."""
        print(f"  Analyzed {analysis['total_months_analyzed']} months")
        print(f"  Overall trend: {analysis['overall_trend']}")

        if analysis['monthly_stats']:
            print(f"\n  Recent monthly performance:")
            sorted_months = sorted(analysis['monthly_stats'].keys())
            for month in sorted_months[-3:]:  # Show last 3 months
                stats = analysis['monthly_stats'][month]
                print(f"    {month}: {stats['avg_engagement']:.2f}% avg ({stats['post_count']} posts)")

    def _print_theme_analysis(self, theme_analysis: Dict[str, Any]) -> None:
        """Print theme analysis."""
        print(f"  Analyzed {len(theme_analysis)} content themes")

        # Sort themes by average engagement
        sorted_themes = sorted(
            theme_analysis.items(),
            key=lambda x: x[1]['avg_engagement'],
            reverse=True
        )

        print(f"\n  Theme performance ranking:")
        for i, (theme, data) in enumerate(sorted_themes, 1):
            print(f"    {i}. {theme}: {data['avg_engagement']:.2f}% avg ({data['sample_size']} hooks)")


def run_advanced_analytics():
    """Run comprehensive advanced analytics."""
    print("🔬 LinkedIn Hook Analysis - Advanced Analytics\n")

    try:
        analytics = HookAnalytics()

        # Run various analytics
        analytics.analyze_top_performers('engagement_rate', 15)
        analytics.analyze_engagement_distribution()
        analytics.find_hook_clusters(50)
        analytics.analyze_temporal_patterns()
        analytics.content_theme_analysis()

        print("\n✅ Advanced analytics completed successfully!")

    except Exception as e:
        print(f"❌ Error running analytics: {str(e)}")


if __name__ == "__main__":
    run_advanced_analytics()
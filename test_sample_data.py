#!/usr/bin/env python3
"""
Test script to verify sample data processing.
This script tests the data format you provided to ensure it works correctly.
"""

import pandas as pd
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from processing.data_processor import DataProcessor
from config.settings import get_config

def test_sample_data():
    """Test the sample data format provided by user."""

    # Your sample data
    sample_data = {
        'Date': ['2025-08-09 00:00:00'],
        'Hook_Text (First 2 lines)': ['"The most handsome man in SF liked my post\n\nChungin Lee, CEO of Cluely - the most hyped startup - liked my post yesterday"'],
        'Impressions': [72370],
        'Reactions': [188],
        'Comments': [59],
        'Post_URL': ['https://www.linkedin.com/posts/pavankumarny_the-most-handsome-man-in-sf-liked-my-post-activity-7360079896628400129-Q46i?utm_source=social_share_send&utm_medium=member_desktop_web&rcm=ACoAAEKrCa0BjRIjnAdcqzndPl3tKlrfRSyb2kY']
    }

    print("🧪 Testing Sample Data Processing")
    print("=" * 50)

    # Create DataFrame with original column names
    df = pd.DataFrame(sample_data)
    print("✅ Original data created")
    print(f"Columns: {list(df.columns)}")
    print(f"Hook text preview: {df['Hook_Text (First 2 lines)'].iloc[0][:100]}...")

    # Simulate column mapping (as done in sheets_client.py)
    column_mapping = {
        "Date": "Date",
        "Hook_Text (First 2 lines)": "Hook_Text",
        "Impressions": "Impressions",
        "Reactions": "Reactions",
        "Comments": "Comments",
        "Post_URL": "Post_URL"
    }

    df = df.rename(columns=column_mapping)
    print("✅ Column mapping applied")
    print(f"Mapped columns: {list(df.columns)}")

    # Initialize processor
    config = get_config()
    processor = DataProcessor()

    # Test data cleaning
    try:
        cleaned_df = processor.clean_data(df)
        print("✅ Data cleaning successful")
        print(f"Cleaned hook text: {cleaned_df['Hook_Text'].iloc[0][:100]}...")

        # Test metrics calculation
        processed_df, stats = processor.process_data(cleaned_df)
        print("✅ Metrics calculation successful")

        # Display results
        row = processed_df.iloc[0]
        print("\n📊 Calculated Metrics:")
        print(f"Hook First Two Lines: {row.get('Hook_First_Two_Lines', 'N/A')}")
        print(f"Engagement Rate: {row.get('engagement_rate', 'N/A'):.2f}%")
        print(f"Performance Score: {row.get('performance_score', 'N/A'):.2f}")
        print(f"Total Engagement: {row.get('total_engagement', 'N/A')}")
        print(f"Hook Length: {row.get('hook_length', 'N/A')}")
        print(f"Unique ID: {row.get('unique_id', 'N/A')}")

        print("\n📈 Processing Stats:")
        for key, value in stats.items():
            print(f"{key}: {value}")

        print("\n🎉 All tests passed! Your data format is fully compatible.")
        return True

    except Exception as e:
        print(f"❌ Error during processing: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_sample_data()
    sys.exit(0 if success else 1)
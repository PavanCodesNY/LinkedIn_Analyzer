"""
LinkedIn Hook Analysis Pipeline - Google Sheets Data Extraction
Handles authentication and data extraction from Google Sheets.
"""

import time
from typing import List, Dict, Any, Optional
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import CONFIG
from src.utils import pipeline_logger, performance_monitor, retry_with_logging
from src.database import MongoDBClient


class GoogleSheetsClient:
    """Client for extracting data from Google Sheets and syncing with MongoDB."""

    def __init__(self,
                 service_account_file: Optional[str] = None,
                 sheets_id: Optional[str] = None,
                 mongodb_client: Optional[MongoDBClient] = None):
        """
        Initialize Google Sheets client.

        Args:
            service_account_file: Path to service account JSON file
            sheets_id: Google Sheets document ID
            mongodb_client: Optional MongoDB client for data sync
        """
        self.service_account_file = service_account_file or CONFIG.google_sheets.service_account_file
        self.sheets_id = sheets_id or CONFIG.google_sheets.sheets_id
        self.sheet_name = CONFIG.google_sheets.sheet_name

        self._credentials = None
        self._client = None
        self._service = None

        # MongoDB integration
        self.mongodb_client = mongodb_client
        self.use_mongodb = mongodb_client is not None and not CONFIG.legacy_mode

        pipeline_logger.info(f"Initializing Google Sheets client (MongoDB integration: {self.use_mongodb})")

    def _authenticate(self) -> None:
        """Authenticate with Google Sheets API."""
        try:
            # Define the required scopes
            scopes = [
                'https://www.googleapis.com/auth/spreadsheets.readonly',
                'https://www.googleapis.com/auth/drive.readonly'
            ]

            # Load credentials from service account file
            self._credentials = Credentials.from_service_account_file(
                self.service_account_file,
                scopes=scopes
            )

            # Initialize gspread client
            self._client = gspread.authorize(self._credentials)

            # Initialize Google Sheets API service
            self._service = build('sheets', 'v4', credentials=self._credentials)

            pipeline_logger.success("Successfully authenticated with Google Sheets API")

        except Exception as e:
            pipeline_logger.error(f"Failed to authenticate with Google Sheets API: {str(e)}")
            raise

    def _get_client(self) -> gspread.Client:
        """Get authenticated gspread client."""
        if self._client is None:
            self._authenticate()
        return self._client

    def _get_service(self):
        """Get authenticated Google Sheets API service."""
        if self._service is None:
            self._authenticate()
        return self._service

    @retry_with_logging(pipeline_logger, max_retries=CONFIG.processing.max_retries)
    def test_connection(self) -> bool:
        """
        Test connection to Google Sheets.

        Returns:
            True if connection is successful

        Raises:
            Exception: If connection fails
        """
        try:
            client = self._get_client()
            sheet = client.open_by_key(self.sheets_id)
            pipeline_logger.info(f"Successfully connected to sheet: {sheet.title}")
            return True

        except Exception as e:
            pipeline_logger.error(f"Connection test failed: {str(e)}")
            raise

    @retry_with_logging(pipeline_logger, max_retries=CONFIG.processing.max_retries)
    def get_sheet_info(self) -> Dict[str, Any]:
        """
        Get information about the Google Sheet.

        Returns:
            Dictionary containing sheet information
        """
        try:
            client = self._get_client()
            sheet = client.open_by_key(self.sheets_id)

            # Get all worksheets
            worksheets = [ws.title for ws in sheet.worksheets()]

            info = {
                'title': sheet.title,
                'id': sheet.id,
                'url': sheet.url,
                'worksheets': worksheets,
                'worksheet_count': len(worksheets)
            }

            pipeline_logger.info(f"Retrieved sheet info: {info['title']} with {info['worksheet_count']} worksheets")
            return info

        except Exception as e:
            pipeline_logger.error(f"Failed to get sheet info: {str(e)}")
            raise

    @retry_with_logging(pipeline_logger, max_retries=CONFIG.processing.max_retries)
    def get_raw_data(self, sheet_name: Optional[str] = None) -> List[List[str]]:
        """
        Get raw data from Google Sheet.

        Args:
            sheet_name: Name of the worksheet to read from

        Returns:
            List of rows, where each row is a list of cell values
        """
        sheet_name = sheet_name or self.sheet_name

        try:
            with performance_monitor.timer_context("sheets_data_extraction"):
                client = self._get_client()
                sheet = client.open_by_key(self.sheets_id)
                worksheet = sheet.worksheet(sheet_name)

                # Get all values
                raw_data = worksheet.get_all_values()

                pipeline_logger.info(f"Retrieved {len(raw_data)} rows from worksheet '{sheet_name}'")
                performance_monitor.set_metric("raw_rows_extracted", len(raw_data))

                return raw_data

        except gspread.WorksheetNotFound:
            pipeline_logger.error(f"Worksheet '{sheet_name}' not found")
            raise
        except Exception as e:
            pipeline_logger.error(f"Failed to get raw data: {str(e)}")
            raise

    def validate_columns(self, headers: List[str]) -> bool:
        """
        Validate that required columns are present and map them to internal format.

        Args:
            headers: List of column headers from the sheet

        Returns:
            True if all required columns are present

        Raises:
            ValueError: If required columns are missing
        """
        actual_columns = set(headers)
        expected_columns = set(CONFIG.column_mapping.keys())

        missing_columns = expected_columns - actual_columns

        if missing_columns:
            error_msg = f"Missing required columns: {', '.join(missing_columns)}"
            pipeline_logger.error(error_msg)
            pipeline_logger.info(f"Expected columns: {', '.join(expected_columns)}")
            pipeline_logger.info(f"Found columns: {', '.join(actual_columns)}")
            raise ValueError(error_msg)

        pipeline_logger.success(f"All required columns found: {', '.join(expected_columns)}")
        return True

    def map_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Map Google Sheets column names to internal format.

        Args:
            df: DataFrame with original column names

        Returns:
            DataFrame with mapped column names
        """
        # Create a mapping for columns that exist in the DataFrame
        rename_mapping = {}
        for original_name, internal_name in CONFIG.column_mapping.items():
            if original_name in df.columns:
                rename_mapping[original_name] = internal_name

        if rename_mapping:
            df = df.rename(columns=rename_mapping)
            pipeline_logger.info(f"Mapped columns: {rename_mapping}")

        return df

    def extract_linkedin_data(self, sheet_name: Optional[str] = None) -> pd.DataFrame:
        """
        Extract and validate LinkedIn post data from Google Sheets.

        Args:
            sheet_name: Name of the worksheet to read from

        Returns:
            Pandas DataFrame with validated LinkedIn post data
        """
        try:
            pipeline_logger.info("Starting LinkedIn data extraction from Google Sheets")

            # Get raw data
            raw_data = self.get_raw_data(sheet_name)

            if not raw_data:
                raise ValueError("No data found in the sheet")

            if len(raw_data) < 2:
                raise ValueError("Sheet must contain at least a header row and one data row")

            # Extract headers and data
            headers = raw_data[0]
            data_rows = raw_data[1:]

            # Validate required columns
            self.validate_columns(headers)

            # Create DataFrame
            df = pd.DataFrame(data_rows, columns=headers)

            # Remove empty rows
            df = df.dropna(how='all')

            # Map column names to internal format
            df = self.map_columns(df)

            # Basic data validation
            if df.empty:
                raise ValueError("No valid data rows found after cleaning")

            pipeline_logger.success(
                f"Successfully extracted {len(df)} rows with columns: {', '.join(df.columns)}"
            )

            # Log data quality metrics
            performance_monitor.set_metric("total_rows_extracted", len(df))
            performance_monitor.set_metric("columns_count", len(df.columns))

            # Check for empty critical fields
            critical_fields = ['Hook_Text', 'Impressions']
            for field in critical_fields:
                if field in df.columns:
                    empty_count = df[field].isna().sum() + (df[field] == '').sum()
                    if empty_count > 0:
                        pipeline_logger.warning(f"Found {empty_count} empty values in '{field}' column")

            return df

        except Exception as e:
            pipeline_logger.error(f"Failed to extract LinkedIn data: {str(e)}")
            raise

    def extract_and_sync_to_mongodb(self, sheet_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Extract LinkedIn data from Google Sheets and sync to MongoDB.

        Args:
            sheet_name: Name of the worksheet to read from

        Returns:
            Dictionary with sync statistics and operation results
        """
        if not self.use_mongodb:
            # Fall back to regular extraction
            df = self.extract_linkedin_data(sheet_name)
            return {
                "mode": "legacy",
                "sheets_data": df,
                "mongodb_stats": None
            }

        try:
            pipeline_logger.info("Starting Google Sheets to MongoDB sync")

            # Extract data from Google Sheets
            df = self.extract_linkedin_data(sheet_name)

            # Convert DataFrame to list of dictionaries for MongoDB
            posts_data = df.to_dict('records')

            # Ensure Post_URL is available for deduplication
            for post in posts_data:
                if not post.get('Post_URL'):
                    # Generate a fallback identifier if Post_URL is missing
                    hook_text = str(post.get('Hook_Text', ''))[:50]
                    impressions = str(post.get('Impressions', '0'))
                    post['Post_URL'] = f"fallback_{hash(hook_text + impressions)}"

            # Sync to MongoDB
            sync_stats = self.mongodb_client.upsert_raw_posts(posts_data)

            pipeline_logger.success(f"Google Sheets to MongoDB sync completed: {sync_stats}")

            result = {
                "mode": "mongodb_sync",
                "sheets_data": df,
                "mongodb_stats": sync_stats,
                "total_posts": len(posts_data)
            }

            # Set performance metrics
            performance_monitor.set_metric("sheets_to_mongodb_sync_completed", 1)
            performance_monitor.set_metric("posts_synced_to_mongodb", len(posts_data))

            return result

        except Exception as e:
            pipeline_logger.error(f"Failed to sync Google Sheets data to MongoDB: {str(e)}")
            raise

    def get_mongodb_data_summary(self) -> Optional[Dict[str, Any]]:
        """
        Get summary of data in MongoDB.

        Returns:
            Dictionary with MongoDB data summary or None if not using MongoDB
        """
        if not self.use_mongodb:
            return None

        try:
            return self.mongodb_client.get_database_stats()
        except Exception as e:
            pipeline_logger.error(f"Failed to get MongoDB data summary: {str(e)}")
            return None

    @retry_with_logging(pipeline_logger, max_retries=CONFIG.processing.max_retries)
    def get_data_with_range(self, range_name: str) -> List[List[str]]:
        """
        Get data from a specific range in the sheet.

        Args:
            range_name: A1 notation range (e.g., 'A1:F100')

        Returns:
            List of rows within the specified range
        """
        try:
            service = self._get_service()

            result = service.spreadsheets().values().get(
                spreadsheetId=self.sheets_id,
                range=range_name
            ).execute()

            values = result.get('values', [])
            pipeline_logger.info(f"Retrieved {len(values)} rows from range '{range_name}'")

            return values

        except HttpError as e:
            pipeline_logger.error(f"HTTP error while getting range data: {str(e)}")
            raise
        except Exception as e:
            pipeline_logger.error(f"Failed to get range data: {str(e)}")
            raise

    def get_sheet_metadata(self) -> Dict[str, Any]:
        """
        Get metadata about the spreadsheet.

        Returns:
            Dictionary containing spreadsheet metadata
        """
        try:
            service = self._get_service()

            result = service.spreadsheets().get(
                spreadsheetId=self.sheets_id,
                includeGridData=False
            ).execute()

            metadata = {
                'title': result.get('properties', {}).get('title'),
                'locale': result.get('properties', {}).get('locale'),
                'timeZone': result.get('properties', {}).get('timeZone'),
                'sheets': []
            }

            # Get information about each sheet
            for sheet in result.get('sheets', []):
                sheet_props = sheet.get('properties', {})
                metadata['sheets'].append({
                    'title': sheet_props.get('title'),
                    'sheetId': sheet_props.get('sheetId'),
                    'sheetType': sheet_props.get('sheetType'),
                    'rowCount': sheet_props.get('gridProperties', {}).get('rowCount'),
                    'columnCount': sheet_props.get('gridProperties', {}).get('columnCount')
                })

            pipeline_logger.info(f"Retrieved metadata for spreadsheet: {metadata['title']}")
            return metadata

        except Exception as e:
            pipeline_logger.error(f"Failed to get sheet metadata: {str(e)}")
            raise

    def close(self) -> None:
        """Clean up resources."""
        self._client = None
        self._service = None
        self._credentials = None
        pipeline_logger.info("Google Sheets client closed")
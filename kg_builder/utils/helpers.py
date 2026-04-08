"""
Knowledge Graph Builder - Helper Utilities
Common utility functions
"""

import json
import csv
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime


def save_json(data: Any, filepath: str, indent: int = 2):
    """
    Save data to JSON file

    Args:
        data: Data to save
        filepath: Output path
        indent: JSON indentation
    """
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)


def load_json(filepath: str) -> Any:
    """
    Load JSON from file

    Args:
        filepath: Input path

    Returns:
        Loaded data
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_csv(data: List[Dict], filepath: str, fieldnames: List[str] = None):
    """
    Save list of dictionaries to CSV

    Args:
        data: List of dictionaries
        filepath: Output path
        fieldnames: CSV column names (auto-detected if None)
    """
    if not data:
        raise ValueError("No data to save")

    Path(filepath).parent.mkdir(parents=True, exist_ok=True)

    if fieldnames is None:
        fieldnames = list(data[0].keys())

    with open(filepath, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)


def generate_timestamp() -> str:
    """Generate ISO format timestamp"""
    return datetime.now().isoformat()


def sanitize_filename(filename: str, max_length: int = 100) -> str:
    """
    Sanitize string for use as filename

    Args:
        filename: Original filename
        max_length: Maximum length

    Returns:
        Sanitized filename
    """
    # Replace problematic characters
    safe = filename.replace(' ', '_')
    safe = safe.replace('/', '_').replace('\\', '_')
    safe = safe.replace('?', '').replace('&', '').replace('=', '')
    safe = safe.replace('"', '').replace("'", '')
    safe = safe.replace('<', '').replace('>', '')
    safe = safe.replace(':', '').replace('*', '')
    safe = safe.replace('|', '').replace('#', '')

    # Truncate
    if len(safe) > max_length:
        safe = safe[:max_length]

    return safe or "untitled"


def format_number(num: int) -> str:
    """Format number with commas"""
    return f"{num:,}"


def calculate_percentage(part: int, total: int, decimals: int = 1) -> str:
    """Calculate percentage string"""
    if total == 0:
        return "0.0%"
    return f"{(part/total)*100:.{decimals}f}%"

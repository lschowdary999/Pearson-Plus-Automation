#!/usr/bin/env python3
"""
Helper script to set up resume configuration easily
Usage:
    python set_resume.py --help
    python set_resume.py --url "https://..."
    python set_resume.py --index 13
    python set_resume.py --page 14
    python set_resume.py --disable
"""

import argparse
import re
from pathlib import Path

def update_config(enable_resume, resume_from_url="", resume_from_page_index=0, resume_from_page_number=""):
    """Update config.py with resume settings"""
    config_file = Path("config.py")

    if not config_file.exists():
        print("❌ config.py not found!")
        return False

    # Read current config
    with open(config_file, 'r') as f:
        content = f.read()

    # Update resume settings
    patterns_replacements = [
        (r'enable_resume = (True|False)', f'enable_resume = {enable_resume}'),
        (r'resume_from_url = ".*"', f'resume_from_url = "{resume_from_url}"'),
        (r'resume_from_page_index = \d+', f'resume_from_page_index = {resume_from_page_index}'),
        (r'resume_from_page_number = ".*"', f'resume_from_page_number = "{resume_from_page_number}"'),
    ]

    for pattern, replacement in patterns_replacements:
        content = re.sub(pattern, replacement, content)

    # Write updated config
    with open(config_file, 'w') as f:
        f.write(content)

    return True

def main():
    parser = argparse.ArgumentParser(description='Set resume configuration for Pearson automation')

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--url', type=str, help='Resume from specific URL')
    group.add_argument('--index', type=int, help='Resume from page index (0-based)')
    group.add_argument('--page', type=str, help='Resume from page number (as displayed in book)')
    group.add_argument('--disable', action='store_true', help='Disable resume functionality')

    args = parser.parse_args()

    if args.disable:
        # Disable resume
        if update_config(False):
            print("✅ Resume functionality disabled")
        else:
            print("❌ Failed to update config")

    elif args.url:
        # Resume from URL
        if update_config(True, resume_from_url=args.url):
            print(f"✅ Resume configured from URL: {args.url}")
        else:
            print("❌ Failed to update config")

    elif args.index is not None:
        # Resume from page index
        if update_config(True, resume_from_page_index=args.index):
            print(f"✅ Resume configured from page index: {args.index}")
            print(f"   This will start processing from the {args.index + 1}th page in the list")
        else:
            print("❌ Failed to update config")

    elif args.page:
        # Resume from page number
        if update_config(True, resume_from_page_number=args.page):
            print(f"✅ Resume configured from page number: {args.page}")
            print("   The script will scan through pages until it finds this page number")
        else:
            print("❌ Failed to update config")

    print("\n📋 Current resume settings in config.py:")
    try:
        with open('config.py', 'r') as f:
            lines = f.readlines()

        for line in lines:
            if any(keyword in line for keyword in ['enable_resume', 'resume_from_url', 'resume_from_page_index', 'resume_from_page_number']):
                print(f"   {line.strip()}")

    except Exception as e:
        print(f"❌ Error reading config: {e}")

if __name__ == "__main__":
    main()
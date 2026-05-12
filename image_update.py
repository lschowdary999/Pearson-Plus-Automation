import requests
from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from io import BytesIO
import io
from PIL import Image as PILImage
import json
import os
import re
import time
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.reader.excel import load_workbook
from selenium import webdriver
from selenium.common import TimeoutException, NoSuchElementException, ElementClickInterceptedException
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from bs4 import BeautifulSoup
import base64
from config import *

def debug_log(message, level="INFO"):
    """Simple logging with timestamps"""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")

def download_image(url, driver):
    """Download image using driver's session cookies"""
    try:
        cookies = driver.get_cookies()
        cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        response = requests.get(url, headers=headers, cookies=cookies_dict, timeout=10)

        if response.status_code == 200:
            return response.content
        else:
            debug_log(f"Failed to download image from {url}, status code: {response.status_code}", "ERROR")
            return None
            
    except Exception as e:
        debug_log(f"Error downloading image from {url}: {e}", "ERROR")
        return None

def download_image_from_base64(base64_data):
    """Convert base64 data to image content for processing"""
    try:
        if base64_data.startswith('data:image'):
            # Remove data:image/png;base64, prefix if present
            base64_data = base64_data.split(',')[1]
        
        img_content = base64.b64decode(base64_data)
        return img_content
    except Exception as e:
        debug_log(f"Error converting base64 to image: {e}", "ERROR")
        return None

def process_and_resize_image(img_content, max_width=200):
    """Process and resize image content"""
    try:
        # Use PIL to resize and compress
        pil_img = PILImage.open(BytesIO(img_content))
        
        # Handle different color modes that can't be saved as PNG
        if pil_img.mode == 'CMYK':
            debug_log("Converting CMYK image to RGB", "INFO")
            pil_img = pil_img.convert('RGB')
        elif pil_img.mode == 'P':
            # Palette mode - convert to RGB
            debug_log("Converting palette image to RGB", "INFO")
            pil_img = pil_img.convert('RGB')
        elif pil_img.mode in ['LA', 'PA']:
            # Grayscale with alpha or Palette with alpha
            debug_log(f"Converting {pil_img.mode} image to RGBA", "INFO")
            pil_img = pil_img.convert('RGBA')
        elif pil_img.mode == 'L':
            # Grayscale - convert to RGB for consistency
            debug_log("Converting grayscale image to RGB", "INFO")
            pil_img = pil_img.convert('RGB')
        elif pil_img.mode == '1':
            # 1-bit images
            debug_log("Converting 1-bit image to RGB", "INFO")
            pil_img = pil_img.convert('RGB')
        
        aspect_ratio = pil_img.height / pil_img.width
        new_height = int(max_width * aspect_ratio)

        pil_img_resized = pil_img.resize((max_width, new_height), PILImage.LANCZOS)

        buffer = io.BytesIO()
        pil_img_resized.save(buffer, format='PNG', optimize=True)
        buffer.seek(0)

        img = Image(buffer)
        img.width = max_width
        img.height = new_height
        
        return img
    except Exception as e:
        debug_log(f"Error processing image: {e}", "ERROR")
        return None

def add_image_to_specific_cell(ws, row, image_data, driver, column="U"):
    """Add a single image to a specific cell immediately"""
    try:
        cell_location = f"{column}{row}"
        
        # Handle different types of image data
        img_content = None
        
        # Check if image_data has base64 content
        if isinstance(image_data, dict) and 'base64' in image_data:
            img_content = download_image_from_base64(image_data['base64'])
        
        # Handle URL-based images (check both dict format and direct URL)
        elif isinstance(image_data, dict) and 'url' in image_data:
            url = image_data['url']
            if url and driver:
                img_content = download_image(url, driver)
        
        # Handle direct URL string
        elif isinstance(image_data, str) and image_data.startswith('http'):
            if driver:
                img_content = download_image(image_data, driver)
        
        # Fallback to F column URL (original logic)
        else:
            url = ws[f"F{row}"].value if hasattr(ws[f"F{row}"], 'value') else None
            if url and driver:
                img_content = download_image(url, driver)
        
        # Process and add the image if we got content
        if img_content:
            img = process_and_resize_image(img_content)
            if img:
                ws.add_image(img, cell_location)
                
                # AUTO-ADJUST ROW HEIGHT TO FIT IMAGE
                # Convert image height from pixels to Excel row height units
                # Excel row height is measured in points (1 point = 1/72 inch)
                # Typical conversion: 1 pixel ≈ 0.75 points
                image_height_points = img.height * 0.75
                
                # Set row height with some padding (add 5 points)
                ws.row_dimensions[row].height = image_height_points + 5
                
                debug_log(f"✅ Added image to {cell_location} with row height {image_height_points + 5:.1f}", "INFO")
                return True
        
        debug_log(f"❌ Could not add image to {cell_location}", "WARNING")
        return False
        
    except Exception as e:
        debug_log(f"❌ Failed to add image to row {row}: {e}", "ERROR")
        return False

def add_images_immediate(report_data, images_data):
    """
    NEW FUNCTION: Add images immediately for the current page being processed
    """
    try:
        if not report_data or not images_data:
            debug_log("No report data or images data provided for immediate addition", "WARNING")
            return

        worksheet = report_data.get('worksheet')
        if not worksheet:
            debug_log("No worksheet found in report data", "ERROR")
            return

        images_added = 0
        debug_log(f"Starting immediate addition of {len(images_data)} images", "INFO")

        # Set header for image column if not already set
        if not worksheet["U1"].value:
            worksheet["U1"] = "Image"

        # Process each image in the images_data
        for image_key, image_info in images_data.items():
            try:
                # Find corresponding row in the report
                row_number = None
                
                # Look for the image in the report data
                for row_data in report_data.get('rows', []):
                    if (row_data.get('image_name') == image_key or 
                        row_data.get('image_key') == image_key or
                        row_data.get('iframe_id') == image_key):
                        row_number = row_data.get('row_number')
                        break

                if row_number is None:
                    debug_log(f"Could not find row for image: {image_key}", "WARNING")
                    continue

                # Add image to the specific row
                if add_image_to_specific_cell(worksheet, row_number, image_info, None):
                    images_added += 1

            except Exception as e:
                debug_log(f"Error processing image {image_key}: {e}", "ERROR")
                continue

        debug_log(f"Successfully added {images_added}/{len(images_data)} images immediately", "INFO")
        
        # Save the workbook immediately
        if 'output_file' in report_data and 'workbook' in report_data:
            try:
                report_data['workbook'].save(report_data['output_file'])
                debug_log("Workbook saved after immediate image addition", "INFO")
            except Exception as e:
                debug_log(f"Error saving workbook: {e}", "ERROR")

    except Exception as e:
        debug_log(f"Error in immediate image addition: {e}", "ERROR")

def add_images(xlsx, driver):
    """
    ORIGINAL FUNCTION: Add images to excel after report is generated
    Now serves as backup/final check since images should already be added immediately
    """
    try:
        debug_log("Running image addition process", "INFO")
        
        wb = load_workbook(xlsx)
        ws = wb.active

        # Set header if not present
        if not ws["U1"].value:
            ws["U1"] = "Image"

        images_processed = 0
        images_skipped = 0
        total_rows = ws.max_row

        debug_log(f"Processing {total_rows-1} rows for images", "INFO")

        # Iterate through rows starting from the second row (assuming row 1 is header)
        for row in range(2, total_rows + 1):
            
            # Check if image already exists in this cell (simple check)
            cell_location = f"U{row}"
            has_image = False
            
            # Check if there are images in the worksheet
            if hasattr(ws, '_images'):
                has_image = any(img.anchor == cell_location for img in ws._images)
            
            if has_image:
                images_skipped += 1
                continue  # Skip if image already exists

            # Get URL from F column
            url = ws[f"F{row}"].value

            if url:
                try:
                    img_content = download_image(url, driver)
                    if img_content:
                        img = process_and_resize_image(img_content)
                        if img:
                            ws.add_image(img, cell_location)
                            
                            # AUTO-ADJUST ROW HEIGHT TO FIT IMAGE
                            image_height_points = img.height * 0.75
                            ws.row_dimensions[row].height = image_height_points + 5
                            
                            images_processed += 1
                            debug_log(f"✅ Added image at {cell_location} with height {image_height_points + 5:.1f}", "DEBUG")

                except Exception as e:
                    debug_log(f"❌ Failed to process image for row {row} - URL: {url} - Error: {e}", "ERROR")

        # Save the modified Excel file
        wb.save(xlsx)
        
        debug_log(f"Image addition completed: {images_processed} added, {images_skipped} already present", "INFO")
        return xlsx

    except Exception as e:
        debug_log(f"Error in image addition: {e}", "ERROR")
        return xlsx

def adjust_worksheet_dimensions(ws, image_column="U"):
    """
    Adjust column width and row heights for better image display
    """
    try:
        # Set the image column width to accommodate 200px wide images
        # Excel column width is measured in character units
        # Approximate conversion: 200px ≈ 25-30 character units
        ws.column_dimensions[image_column].width = 30
        
        debug_log(f"Set column {image_column} width to 30 for images", "INFO")
        
        # If there are existing images, adjust their row heights
        if hasattr(ws, '_images'):
            for img in ws._images:
                if img.anchor and img.anchor.startswith(image_column):
                    # Extract row number from anchor (e.g., "U5" -> 5)
                    row_num = int(img.anchor[1:])
                    
                    # Set row height based on image height
                    if hasattr(img, 'height'):
                        image_height_points = img.height * 0.75 + 5
                        ws.row_dimensions[row_num].height = image_height_points
                        
        debug_log("Adjusted worksheet dimensions for images", "INFO")
        
    except Exception as e:
        debug_log(f"Error adjusting worksheet dimensions: {e}", "ERROR")
    """Capture screenshot if image couldn't be downloaded"""
    try:
        if not driver:
            return None
            
        # Take a screenshot of the current viewport
        screenshot = driver.get_screenshot_as_base64()
        
        return {
            'base64': screenshot,
            'source': 'screenshot',
            'timestamp': time.time()
        }
        
    except Exception as e:
        debug_log(f"Error capturing screenshot: {e}", "ERROR")
        return None
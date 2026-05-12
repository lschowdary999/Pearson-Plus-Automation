import os
import time
import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from PIL import Image as PILImage
from io import BytesIO

# Your existing config imports
from config import run_url, pearson_hub_apps_dashboard, pearson_plus_nav_button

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

def process_and_resize_image(img_content, max_width=200):
    """Process and resize image content"""
    try:
        # Use PIL to resize and compress
        pil_img = PILImage.open(BytesIO(img_content))
        
        # Handle different color modes that can't be saved as PNG
        if pil_img.mode == 'CMYK':
            debug_log("Converting CMYK image to RGB", "DEBUG")
            pil_img = pil_img.convert('RGB')
        elif pil_img.mode == 'P':
            debug_log("Converting palette image to RGB", "DEBUG")
            pil_img = pil_img.convert('RGB')
        elif pil_img.mode in ['LA', 'PA']:
            debug_log(f"Converting {pil_img.mode} image to RGBA", "DEBUG")
            pil_img = pil_img.convert('RGBA')
        elif pil_img.mode == 'L':
            debug_log("Converting grayscale image to RGB", "DEBUG")
            pil_img = pil_img.convert('RGB')
        elif pil_img.mode == '1':
            debug_log("Converting 1-bit image to RGB", "DEBUG")
            pil_img = pil_img.convert('RGB')
        
        aspect_ratio = pil_img.height / pil_img.width
        new_height = int(max_width * aspect_ratio)

        pil_img_resized = pil_img.resize((max_width, new_height), PILImage.LANCZOS)

        buffer = BytesIO()
        pil_img_resized.save(buffer, format='PNG', optimize=True)
        buffer.seek(0)

        img = Image(buffer)
        img.width = max_width
        img.height = new_height
        
        return img
    except Exception as e:
        debug_log(f"Error processing image: {e}", "ERROR")
        return None

def create_image_addition_driver():
    """
    Create a separate driver instance specifically for image addition
    """
    try:
        debug_log("Creating dedicated image addition driver", "INFO")
        
        # Create new Edge driver instance
        edgedriver_path = "msedgedriver.exe"
        service = Service(edgedriver_path)
        image_driver = webdriver.Edge(service=service)
        image_driver.maximize_window()
        
        # Login to Pearson (same as your main driver)
        debug_log("Logging into Pearson for image driver", "INFO")
        image_driver.get(pearson_hub_apps_dashboard)
        time.sleep(15)
        
        button = image_driver.find_element(By.XPATH, pearson_plus_nav_button)
        button.click()
        time.sleep(40)
        
        # Navigate to ebook URL to get session cookies
        image_driver.get(run_url)
        time.sleep(20)
        
        debug_log("Image addition driver ready", "INFO")
        return image_driver
        
    except Exception as e:
        debug_log(f"Error creating image addition driver: {e}", "ERROR")
        return None

def add_images_to_existing_excel(excel_file_path, driver=None, image_column="U", url_column="F"):
    """
    Add images to an existing Excel file that has data but missing images
    
    Args:
        excel_file_path (str): Path to the existing Excel file
        driver: Selenium WebDriver instance (optional, will create if None)
        image_column (str): Column where images should be added (default: "U")
        url_column (str): Column containing image URLs (default: "F")
    
    Returns:
        tuple: (success_count, total_rows, error_count)
    """
    
    debug_log(f"Starting image addition to existing Excel file: {excel_file_path}", "INFO")
    
    # Verify file exists
    if not os.path.exists(excel_file_path):
        debug_log(f"Excel file not found: {excel_file_path}", "ERROR")
        return 0, 0, 1
    
    # Create driver if not provided
    driver_created_locally = False
    if driver is None:
        debug_log("Creating WebDriver for image downloads", "INFO")
        driver = create_image_addition_driver()
        driver_created_locally = True
        
        if not driver:
            debug_log("Failed to create driver", "ERROR")
            return 0, 0, 1
    
    try:
        # Load existing workbook
        debug_log("Loading existing workbook", "INFO")
        wb = load_workbook(excel_file_path)
        ws = wb.active
        
        # Get total rows with data
        total_rows = ws.max_row
        debug_log(f"Found {total_rows} total rows in the workbook", "INFO")
        
        # Set image column header if not present
        if not ws[f"{image_column}1"].value:
            ws[f"{image_column}1"] = "Image"
            debug_log(f"Added header 'Image' to column {image_column}", "INFO")
        
        # Counters
        images_added = 0
        images_skipped = 0
        images_failed = 0
        
        # Process each row (skip header row)
        for row in range(2, total_rows + 1):
            debug_log(f"Processing row {row}/{total_rows}", "DEBUG")
            
            # Check if image already exists (basic check)
            image_cell = f"{image_column}{row}"
            has_existing_image = False
            
            # Check if there are images in the worksheet at this location
            if hasattr(ws, '_images'):
                for img in ws._images:
                    if hasattr(img, 'anchor') and img.anchor == image_cell:
                        has_existing_image = True
                        break
            
            if has_existing_image:
                debug_log(f"Image already exists at {image_cell}, skipping", "DEBUG")
                images_skipped += 1
                continue
            
            # Get URL from the specified column
            url_cell = f"{url_column}{row}"
            image_url = ws[url_cell].value
            
            if not image_url:
                debug_log(f"No URL found in {url_cell}, skipping", "DEBUG")
                images_failed += 1
                continue
            
            # Download and process image
            try:
                debug_log(f"Downloading image from: {image_url}", "DEBUG")
                
                # Download image content
                img_content = download_image(image_url, driver)
                
                if img_content:
                    # Process and resize image
                    img = process_and_resize_image(img_content, max_width=200)
                    
                    if img:
                        # Add image to worksheet
                        ws.add_image(img, image_cell)
                        
                        # Auto-adjust row height to fit image
                        image_height_points = img.height * 0.75 + 5
                        ws.row_dimensions[row].height = image_height_points
                        
                        images_added += 1
                        debug_log(f"✅ Added image to {image_cell} (height: {image_height_points:.1f})", "INFO")
                    else:
                        debug_log(f"❌ Failed to process image for row {row}", "ERROR")
                        images_failed += 1
                else:
                    debug_log(f"❌ Failed to download image for row {row}", "ERROR")
                    images_failed += 1
                    
            except Exception as e:
                debug_log(f"❌ Error processing image for row {row}: {e}", "ERROR")
                images_failed += 1
            
            # Add small delay to avoid overwhelming the server
            time.sleep(0.1)
        
        # Adjust column width for images
        ws.column_dimensions[image_column].width = 30
        
        # Save the updated workbook
        debug_log("Saving updated workbook with images", "INFO")
        wb.save(excel_file_path)
        
        # Summary
        debug_log("="*50, "INFO")
        debug_log("IMAGE ADDITION COMPLETED", "INFO")
        debug_log(f"Total rows processed: {total_rows - 1}", "INFO")
        debug_log(f"Images added: {images_added}", "INFO")
        debug_log(f"Images skipped (already present): {images_skipped}", "INFO")
        debug_log(f"Images failed: {images_failed}", "INFO")
        debug_log(f"Success rate: {(images_added/(total_rows-1-images_skipped))*100:.1f}%" if (total_rows-1-images_skipped) > 0 else "0%", "INFO")
        debug_log("="*50, "INFO")
        
        return images_added, total_rows - 1, images_failed
        
    except Exception as e:
        debug_log(f"Critical error in image addition: {e}", "ERROR")
        return 0, 0, 1
        
    finally:
        # Clean up driver if we created it
        if driver_created_locally and driver:
            try:
                driver.quit()
                debug_log("WebDriver closed", "INFO")
            except:
                pass

def verify_images_in_excel(excel_file_path):
    """
    Verify how many images are present in an Excel file
    """
    
    try:
        wb = load_workbook(excel_file_path)
        ws = wb.active
        
        total_rows = ws.max_row - 1  # Exclude header
        images_present = 0
        
        if hasattr(ws, '_images'):
            images_present = len(ws._images)
        
        urls_with_data = 0
        for row in range(2, ws.max_row + 1):
            if ws[f"F{row}"].value:  # Assuming URLs are in column F
                urls_with_data += 1
        
        summary = {
            'total_rows': total_rows,
            'images_present': images_present,
            'urls_with_data': urls_with_data,
            'missing_images': urls_with_data - images_present,
            'coverage_percentage': (images_present / urls_with_data * 100) if urls_with_data > 0 else 0
        }
        
        debug_log("="*40, "INFO")
        debug_log(f"EXCEL IMAGE VERIFICATION: {excel_file_path}", "INFO")
        debug_log(f"Total data rows: {summary['total_rows']}", "INFO")
        debug_log(f"Rows with URLs: {summary['urls_with_data']}", "INFO")
        debug_log(f"Images present: {summary['images_present']}", "INFO")
        debug_log(f"Missing images: {summary['missing_images']}", "INFO")
        debug_log(f"Image coverage: {summary['coverage_percentage']:.1f}%", "INFO")
        debug_log("="*40, "INFO")
        
        return summary
        
    except Exception as e:
        debug_log(f"Error verifying Excel file: {e}", "ERROR")
        return None

def check_driver_resource_usage():
    """Check how many driver processes are running"""
    try:
        import psutil
        
        edge_processes = []
        chrome_processes = []
        
        for proc in psutil.process_iter(['pid', 'name', 'memory_info']):
            try:
                if 'msedge' in proc.info['name'].lower():
                    edge_processes.append({
                        'pid': proc.info['pid'],
                        'name': proc.info['name'],
                        'memory_mb': proc.info['memory_info'].rss / 1024 / 1024
                    })
                elif 'chrome' in proc.info['name'].lower():
                    chrome_processes.append({
                        'pid': proc.info['pid'], 
                        'name': proc.info['name'],
                        'memory_mb': proc.info['memory_info'].rss / 1024 / 1024
                    })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        
        debug_log(f"Current Edge processes: {len(edge_processes)}", "INFO")
        debug_log(f"Current Chrome processes: {len(chrome_processes)}", "INFO")
        
        total_memory = sum(p['memory_mb'] for p in edge_processes + chrome_processes)
        debug_log(f"Total browser memory usage: {total_memory:.1f} MB", "INFO")
        
        return edge_processes, chrome_processes
    
    except ImportError:
        debug_log("psutil not available - install with: pip install psutil", "WARNING")
        return [], []

# MAIN EXECUTION
if __name__ == "__main__":
    
    # Check current resource usage (optional)
    debug_log("Checking current driver processes", "INFO")
    try:
        check_driver_resource_usage()
    except:
        debug_log("Could not check resource usage", "WARNING")
    
    # REPLACE WITH YOUR ACTUAL EXCEL FILE PATH
    excel_file = "20250923_134059_pearson_etext_for_society_17e_Image_report.xlsx"  # <-- Change this to your file
    
    # First verify what's currently in the file
    debug_log("Verifying current image status", "INFO")
    verify_images_in_excel(excel_file)
    
    # Add images to the Excel file
    debug_log("Starting image addition process", "INFO")
    added, total, failed = add_images_to_existing_excel(excel_file)
    
    # Final verification
    debug_log("Verifying final image status", "INFO")
    verify_images_in_excel(excel_file)
    
    debug_log("Process completed!", "SUCCESS")
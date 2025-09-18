import json
import os
import re
import time
import io
import base64
import requests
import openpyxl
import gc
#import psutil  # ADD THIS IMPORT

from datetime import datetime
from PIL import Image as PILImage
from bs4 import BeautifulSoup
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.reader.excel import load_workbook
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver import ActionChains
from selenium.common import TimeoutException, NoSuchElementException, ElementClickInterceptedException
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from openpyxl.drawing.image import Image
from io import BytesIO

from image_update import add_images
from setupDriver import setup_driver
from nav import get_all_urls
from process_iframes import process_images_in_page_enhanced, process_videos_in_page, is_driver_session_healthy
from gen_report import gen_image_report,gen_video_report
from config import *
from workbook_helper import create_workbook, format_cells

# UTILITY FUNCTIONS
# def debug_log(message, level="INFO"):
#     return  
#     """Simple logging with timestamps"""
#     timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
#     try:
#         memory_mb = psutil.Process().memory_info().rss / 1024 / 1024
#         print(f"[{timestamp}] [{level}] [MEM: {memory_mb:.1f}MB] {message}")
#     except:
#         print(f"[{timestamp}] [{level}] {message}")

def debug_log(message, level="INFO"):
    
    """Simple logging with timestamps"""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")

def get_process_memory():
    """Get current process memory usage in MB"""
    return 0
    try:
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / 1024 / 1024
    except:
        return 0

def should_reset_session(page_count, images_processed, initial_memory):
    """Determine if session reset is needed"""
    current_memory = get_process_memory()
    memory_growth = current_memory - initial_memory
    
    # Reset conditions - conservative for testing
    # reset_needed = (
    #     page_count >= 80 or  # Every 8 pages
    #     memory_growth > 500 or  # 500MB memory growth
    #     images_processed >= 100  # After 100 images
    # )

    reset_needed = False
    
    if reset_needed:
        debug_log(f"Reset needed - Page: {page_count}, Memory growth: {memory_growth:.1f}MB, Images: {images_processed}", "WARNING")
    
    return reset_needed

def cleanup_resources():
    """Force cleanup"""
    debug_log("Cleaning up resources", "INFO")
    gc.collect()
    time.sleep(1)

def configure_driver_timeouts(driver, page_load_timeout=25, implicit_timeout=8):
    """
    Configure driver timeouts for better reliability
    """
    try:
        driver.set_page_load_timeout(page_load_timeout)
        #driver.implicitly_wait(implicit_timeout)
        debug_log(f"Driver timeouts configured: page_load={page_load_timeout}s", "INFO")
    except Exception as e:
        debug_log(f"Error configuring driver timeouts: {e}", "WARNING")

def recreate_driver_enhanced():
    """Enhanced driver recreation with timeout configuration"""
    debug_log("Recreating driver with timeout configuration", "INFO")
    driver = setup_driver(run_url)
    configure_driver_timeouts(driver)
    return driver

def get_paragraph_from_url(driver, url):
    driver.execute_script("window.open(arguments[0], '_blank');", url)
    driver.switch_to.window(driver.window_handles[-1])
    time.sleep(2)

    try:
        p_text = driver.find_element(By.TAG_NAME, "body").text
        driver.close()
        driver.switch_to.window(driver.window_handles[0])
        return driver, p_text
    except Exception as e:
        print("❌ Error extracting paragraph:", e)
        driver.close()
        driver.switch_to.window(driver.window_handles[0])
        return driver, ""

def image_url_to_base64(url):
    response = requests.get(url)
    return base64.b64encode(response.content).decode('utf-8')

def get_page_number(driver):
    try:
        time.sleep(1)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(2)
        page_number = "-"
        try:
            page_input_element = driver.find_element(By.XPATH, page_form_xpath)
            page_number = str(page_input_element.get_attribute("value"))
        except:
            try:
                page_form_xpath_bkp = r"/html/body/div[1]/div[2]/div[4]/div[2]/span/div[1]/span/div/div/input"
                page_input_element = driver.find_element(By.XPATH, page_form_xpath_bkp)
                page_number = str(page_input_element.get_attribute("value"))
            except:
                pass
        if page_number == "-":
            page_number_div = driver.find_element(By.XPATH, page_number_xpath)
            page_number = str(page_number_div.text)
    except Exception as e:
        page_number = "-"
    return page_number

# ENHANCED MAIN PROCESSING LOOP
debug_log("Starting main processing with session management", "INFO")

# Setup driver for page traversal with timeout configuration
driver = setup_driver(run_url)
configure_driver_timeouts(driver)
debug_log("Initial driver setup completed with timeout configuration", "INFO")

all_urls, course_name = get_all_urls(driver)
debug_log(f"Found {len(all_urls)} URLs for course: {course_name}", "INFO")

# Initialize tracking variables
initial_memory = get_process_memory()
images_data, video_data = [], []
sno = 0
total_images_processed = 0
pages_since_reset = 0

wb, output_file = None, None

if run_images_flow:
    wb, output_file = create_workbook(course_name)
    workbook = wb

if run_videos_flow:
    wb, output_file = create_workbook(course_name, True)
    workbook = wb

image_names = ['print_page_illustration.png']

for i, url in enumerate(all_urls):    # page iteration

    pages_since_reset += 1
    debug_log(f"Processing page {i+1}/{len(all_urls)} (pages since reset: {pages_since_reset})", "INFO")
    
    # Reset image_names every 5 pages (your existing logic)
    if i%5==0:
        image_names = ['print_page_illustration.png']

    # SESSION RESET LOGIC
    try:
        if should_reset_session(pages_since_reset, total_images_processed, initial_memory):
            debug_log(f"Resetting driver session after {pages_since_reset} pages", "WARNING")
            
            # Close current driver
            try:
                driver.quit()
                debug_log("Old driver closed", "DEBUG")
            except Exception as e:
                debug_log(f"Error closing old driver: {e}", "ERROR")
            
            # Create new driver
            driver = recreate_driver_enhanced()
            
            # Reset counters
            pages_since_reset = 0
            total_images_processed = 0
            initial_memory = get_process_memory()
            debug_log("Driver session reset completed", "INFO")

        # Navigate to URL
        try:
            driver.get(url)
            debug_log(f"Successfully navigated to URL", "DEBUG")
        except Exception as nav_error:
            debug_log(f"Navigation error: {nav_error}", "ERROR")
            print("Error in Navigation URL not reachable")
            continue  # Skip this page, continue with next

        # Scroll to end - YOUR EXISTING CODE
        try:
            print("scrolling down")
            time.sleep(2)
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        except Exception as e:
            print("Error in scroll to end")
            print(e)

        time.sleep(page_loop_delay)

        # Press Down Arrow 5 times - YOUR EXISTING CODE
        body = driver.find_element(By.TAG_NAME, "body")
        driver.execute_script("arguments[0].focus();", body)
        for _ in range(20):
            print("pressed down")
            ActionChains(driver).move_to_element(body).click().send_keys(Keys.PAGE_DOWN).perform()
            time.sleep(0.2)

        # ENHANCED IMAGE PROCESSING
        if run_images_flow:
            try:
                debug_log("Starting image processing", "INFO")
                
                # Use enhanced iframe processing
                images_data, updated_image_names = process_images_in_page_enhanced(driver, image_names)
                total_images_processed += len(images_data)
                debug_log(f"Processed {len(images_data)} images successfully", "INFO")
                
                # Update image_names for next iteration
                image_names = updated_image_names
                
            except Exception as e:
                error_message = str(e).lower()
                debug_log(f"Exception in image processing: {e}", "ERROR")
                
                # Check for session corruption indicators
                session_corruption_indicators = [
                    "session corrupted", "renderer", "timeout", "connection refused",
                    "disconnected", "invalid session", "crashed", "no such window",
                    "unable to connect", "chrome not reachable"
                ]
                
                if any(indicator in error_message for indicator in session_corruption_indicators):
                    debug_log("Session corruption detected - forcing driver reset", "CRITICAL")
                    
                    # Force immediate driver reset
                    try:
                        driver.quit()
                        debug_log("Corrupted driver closed", "DEBUG")
                    except:
                        pass
                    
                    driver = recreate_driver_enhanced()
                    pages_since_reset = 0
                    total_images_processed = 0
                    initial_memory = get_process_memory()
                    debug_log("Emergency driver reset completed", "INFO")
                    
                    # Skip this page and continue
                    continue
                else:
                    debug_log(f"Non-corruption error, continuing with next page: {e}", "ERROR")
                    images_data = {}

        # ENHANCED VIDEO PROCESSING
        if run_videos_flow:
            try:
                debug_log("Starting video processing", "INFO")
                video_data = process_videos_in_page(driver)
                debug_log(f"Processed {len(video_data)} videos", "INFO")
            except Exception as e:
                error_message = str(e).lower()
                debug_log(f"Exception in video processing: {e}", "ERROR")
                
                # Check if this is a session corruption error
                if any(indicator in error_message for indicator in [
                    "session corrupted", "renderer", "timeout", "connection refused",
                    "disconnected", "invalid session", "crashed"
                ]):
                    debug_log("Session corruption detected in video processing", "CRITICAL")
                    debug_log("Forcing immediate driver reset", "WARNING")
                    
                    # Force driver reset
                    try:
                        driver.quit()
                    except:
                        pass
                    driver = recreate_driver_enhanced()
                    pages_since_reset = 0
                    initial_memory = get_process_memory()
                    debug_log("Emergency driver reset completed", "INFO")
                    
                    # Skip this page and continue
                    continue
                else:
                    debug_log(f"Non-corruption error in video processing: {e}", "ERROR")
                    video_data = {}

        page_number = get_page_number(driver)

        # Generate reports - YOUR EXISTING CODE
        if run_images_flow:
            try:
                sno, image_report = gen_image_report(wb, output_file, images_data, sno, url, page_number)
                debug_log(f"Generated image report for page {i+1}", "INFO")
            except Exception as e:
                debug_log(f"Error generating image report: {e}", "ERROR")

        if run_videos_flow:
            try:
                sno, video_report = gen_video_report(wb, output_file, video_data, sno, url, page_number)
                debug_log(f"Generated video report for page {i+1}", "INFO")
            except Exception as e:
                debug_log(f"Error generating video report: {e}", "ERROR")

        # Periodic cleanup
        if pages_since_reset % 3 == 0:
            cleanup_resources()

        # Check driver health after processing
        if not is_driver_session_healthy(driver):
            debug_log("Driver session unhealthy after page processing", "WARNING")
            
            # Force driver reset
            try:
                driver.quit()
            except:
                pass
            driver = recreate_driver_enhanced()
            pages_since_reset = 0
            total_images_processed = 0
            initial_memory = get_process_memory()
            debug_log("Preventive driver reset completed", "INFO")

    except Exception as page_error:
        debug_log(f"Error on page {i+1}: {page_error}", "ERROR")
        
        # Check if it's a session corruption error
        if "session" in str(page_error).lower() or "renderer" in str(page_error).lower():
            debug_log("Session corruption detected at page level", "CRITICAL")
            
            try:
                driver.quit()
            except:
                pass
            driver = recreate_driver_enhanced()
            pages_since_reset = 0
            total_images_processed = 0
            initial_memory = get_process_memory()
            debug_log("Page-level driver reset completed", "INFO")
        
        # Continue with next page instead of crashing
        continue

# Final processing - YOUR EXISTING CODE
try:
    if run_images_flow:
        format_cells(wb, image_report)
        add_images(image_report, driver)
        debug_log("Image processing and formatting completed", "INFO")

    if run_videos_flow:
        format_cells(wb, video_report)
        debug_log("Video processing and formatting completed", "INFO")
        
    print("="*10,"Finished Execution","="*10)
    debug_log("Processing completed successfully", "INFO")
    
except Exception as final_error:
    debug_log(f"Error in final processing: {final_error}", "ERROR")
    
finally:
    # Ensure driver cleanup
    try:
        driver.quit()
        debug_log("Final driver cleanup completed", "INFO")
    except:
        pass
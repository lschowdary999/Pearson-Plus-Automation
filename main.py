import json
import os 
import re
import time
import io
import base64
import requests
import openpyxl
import gc
import threading
import pyautogui
import random
import ctypes

pyautogui.FAILSAFE = False  # Prevent FailSafeException if cursor hits screen corner
pyautogui.PAUSE = 1         # 1-second pause between pyautogui calls for stability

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
from process_iframes import process_images_in_page_fixed, process_videos_in_page, is_driver_session_healthy
from gen_report import gen_image_report, gen_video_report
from config import *
from workbook_helper import create_workbook, format_cells
from skip_logger import initialize_skip_logger, get_skip_logger

# UTILITY FUNCTIONS
def debug_log(message, level="INFO"):
    """Simple logging with timestamps"""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")

def get_process_memory():
    """Get current process memory usage in MB"""
    return 0

def should_reset_session(page_count, images_processed, initial_memory):
    """Determine if session reset is needed"""
    current_memory = get_process_memory()
    memory_growth = current_memory - initial_memory
    
    reset_needed = False
    
    if reset_needed:
        debug_log(f"Reset needed - Page: {page_count}, Memory growth: {memory_growth:.1f}MB, Images: {images_processed}", "WARNING")
    
    return reset_needed

def cleanup_resources():
    """Force cleanup"""
    debug_log("Cleaning up resources", "INFO")
    gc.collect()
    time.sleep(1)


# ============================================================
# FIX 1 — ADDED ES_AWAYMODE_REQUIRED FLAG
# ============================================================
def prevent_windows_idle():
    """
    Prevent Windows/AVD from entering idle, sleep,
    or display-off state during long-running automation.
    Uses SetThreadExecutionState Win32 API via ctypes.
    NOTE: This must run INSIDE the RDC session to affect the remote machine.
    """
    try:
        ES_CONTINUOUS        = 0x80000000
        ES_SYSTEM_REQUIRED   = 0x00000001
        ES_DISPLAY_REQUIRED  = 0x00000002
        ES_AWAYMODE_REQUIRED = 0x00000040  # ✅ FIX 1 — ADDED: Prevents Away Mode disconnect

        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS |
            ES_SYSTEM_REQUIRED |
            ES_DISPLAY_REQUIRED |
            ES_AWAYMODE_REQUIRED  # ✅ FIX 1 — ADDED
        )

        debug_log("Windows execution-state prevention enabled", "INFO")

    except Exception as e:
        debug_log(f"Execution-state prevention error: {e}", "WARNING")


# ============================================================
# FIX 2 — REMOVED MOUSE MOVEMENTS, REDUCED SLEEP 240 → 60s
# FIX 3 — ADDED SCROLLLOCK KEYBOARD BACKUP
# ============================================================
def avd_keepalive_worker():
    """
    Keeps Azure Virtual Desktop session active.
    - Uses SetThreadExecutionState (focus-independent) ✅
    - Uses ScrollLock keyboard toggle as backup (focus-independent) ✅
    - Removed pyautogui mouse movements (focus-dependent, unreliable) ✅
    - Interval reduced from 240s to 60s to prevent idle detection ✅
    Runs as a daemon thread so it exits automatically when the main script ends.
    """
    debug_log("AVD keep-alive thread started", "INFO")

    while True:
        try:
            # ✅ FIX 2 — ONLY SetThreadExecutionState, no mouse movements
            prevent_windows_idle()
            debug_log("AVD keep-alive refreshed", "DEBUG")

            # ✅ FIX 3 — ScrollLock keyboard toggle as backup (focus-independent)
            try:
                pyautogui.press('scrolllock')
                pyautogui.press('scrolllock')
                debug_log("ScrollLock keyboard keep-alive triggered", "DEBUG")
            except Exception as kb_error:
                debug_log(f"Keyboard keep-alive error (non-critical): {kb_error}", "WARNING")

        except Exception as e:
            debug_log(f"AVD keep-alive error: {e}", "WARNING")

        # ✅ FIX 2 — Reduced from 240s to 60s (AVD detects idle before 240s)
        time.sleep(60)

def configure_driver_timeouts(driver, page_load_timeout=25, implicit_timeout=8):
    """Configure driver timeouts for better reliability"""
    try:
        driver.set_page_load_timeout(page_load_timeout)
        debug_log(f"Driver timeouts configured: page_load={page_load_timeout}s", "INFO")
    except Exception as e:
        debug_log(f"Error configuring driver timeouts: {e}", "WARNING")

def recreate_driver_enhanced():
    """Enhanced driver recreation with timeout configuration"""
    debug_log("Recreating driver with timeout configuration", "INFO")
    driver = setup_driver(run_url)
    configure_driver_timeouts(driver)
    return driver

def save_images_immediately(wb, output_file, images_data, current_sno, url, page_number, driver):
    """
    NEW FUNCTION: Save images immediately after each page
    Uses your existing gen_image_report function
    """
    try:
        if not images_data:
            debug_log("No images to save immediately", "DEBUG")
            return current_sno
            
        debug_log(f"Saving {len(images_data)} images immediately", "INFO")
        
        # Generate report for current page using your existing function
        sno, image_report = gen_image_report(wb, output_file, images_data, current_sno, url, page_number)
        
        # Save workbook with data immediately
        wb.save(output_file)
        debug_log("Workbook saved with image data", "INFO")
        
        # Add images using your existing add_images function with the current workbook
        try:
            # Use your original add_images function on the saved file
            add_images(output_file, driver)
            debug_log("Images added immediately using original function", "SUCCESS")
        except Exception as img_error:
            debug_log(f"Error adding images immediately: {img_error}", "ERROR")
            
        return sno
        
    except Exception as e:
        debug_log(f"Error in immediate save: {e}", "ERROR")
        return current_sno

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

# ENHANCED MAIN PROCESSING LOOP WITH IMMEDIATE IMAGE SAVING
debug_log("Starting main processing with immediate image saving", "INFO")

# Setup driver - use your existing setupDriver
driver = setup_driver(run_url)  # This handles Pearson login AND navigates to ebook
configure_driver_timeouts(driver)
debug_log("Initial driver setup completed", "INFO")

# Start AVD keep-alive daemon thread
keepalive_thread = threading.Thread(
    target=avd_keepalive_worker,
    daemon=True,
    name="AVD-KeepAlive"
)
keepalive_thread.start()
debug_log("AVD keep-alive daemon thread started", "INFO")

# Prevent Windows/AVD from sleeping or turning off the display
prevent_windows_idle()

all_urls, course_name = get_all_urls(driver)
debug_log(f"Found {len(all_urls)} URLs for course: {course_name}", "INFO")

# Initialize skip logger with course name
skip_logger = initialize_skip_logger(course_name)
debug_log("Skip logger initialized", "INFO")

# Initialize tracking variables
initial_memory = get_process_memory()
images_data, video_data = [], []
sno = 0
total_images_processed = 0
pages_since_reset = 0

# Keep track of all processed reports for final formatting
all_image_reports = []
all_video_reports = []

wb, output_file = None, None

if run_images_flow:
    wb, output_file = create_workbook(course_name)
    workbook = wb

if run_videos_flow:
    wb, output_file = create_workbook(course_name, True)
    workbook = wb

image_names = ['print_page_illustration.png']

# RESUME FUNCTIONALITY
start_index = 0
if enable_resume:
    if resume_from_url:
        # Find the index of the specific URL
        try:
            start_index = all_urls.index(resume_from_url)
            debug_log(f"Resume: Found URL at index {start_index}", "INFO")
        except ValueError:
            debug_log(f"Resume: URL not found in list: {resume_from_url}", "WARNING")
            debug_log("Available URLs:", "INFO")
            for idx, u in enumerate(all_urls[:10]):  # Show first 10 URLs
                debug_log(f"  {idx}: {u}", "INFO")
            start_index = 0

    elif resume_from_page_index >= 0:
        if resume_from_page_index < len(all_urls):
            start_index = resume_from_page_index
            debug_log(f"Resume: Starting from page index {start_index}", "INFO")
        else:
            debug_log(f"Resume: Page index {resume_from_page_index} out of range (max: {len(all_urls)-1})", "WARNING")
            start_index = 0

    elif resume_from_page_number:
        # We'll need to check page numbers dynamically since we don't have them upfront
        debug_log(f"Resume: Will search for page number '{resume_from_page_number}' during processing", "INFO")

    if start_index > 0:
        debug_log(f"Resume: Skipping first {start_index} pages", "INFO")
        debug_log(f"Resume: Starting from URL: {all_urls[start_index]}", "INFO")

for i, url in enumerate(all_urls):    # page iteration

    # Skip pages before resume point
    if enable_resume and skip_pages_before_resume and i < start_index:
        debug_log(f"Skipping page {i+1}/{len(all_urls)} (before resume point)", "DEBUG")
        continue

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
            
            # Log driver reset
            skip_logger.log_driver_reset(
                page_url=url,
                page_number="-",  # We'll update this when we get the actual page number
                reason="memory_threshold",
                pages_since_reset=pages_since_reset,
                total_images_processed=total_images_processed,
                session_health_check="threshold_triggered"
            )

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

        # Get page number first
        page_number = get_page_number(driver)

        # Check if we need to skip based on page number
        if enable_resume and resume_from_page_number and skip_pages_before_resume:
            if str(page_number) != str(resume_from_page_number):
                if not hasattr(process_images_in_page_fixed, '_found_target_page'):
                    debug_log(f"Skipping page {i+1} (page number: {page_number}) - searching for page {resume_from_page_number}", "DEBUG")
                    continue
            else:
                # Found target page, mark it and continue processing from here
                debug_log(f"Resume: Found target page number {resume_from_page_number} at index {i}", "INFO")
                process_images_in_page_fixed._found_target_page = True

        # ENHANCED IMAGE PROCESSING WITH IMMEDIATE ADDITION
        current_image_report = None
        if run_images_flow:
            try:
                debug_log("Starting image processing", "INFO")
                
                # Use enhanced iframe processing
                images_data, updated_image_names = process_images_in_page_fixed(driver, image_names)
                total_images_processed += len(images_data)
                debug_log(f"Processed {len(images_data)} images successfully", "INFO")
                
                # Update image_names for next iteration
                image_names = updated_image_names
                
                # IMMEDIATELY SAVE IMAGES AFTER EACH PAGE
                if images_data:
                    sno = save_images_immediately(wb, output_file, images_data, sno, url, page_number, driver)
                    debug_log(f"Page {i+1} images saved immediately!", "SUCCESS")
                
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

                    # Log the skipped page
                    skip_logger.log_skipped_page(
                        page_url=url,
                        page_number=page_number,
                        error_message=str(e),
                        reason="session_corruption_image_processing",
                        total_iframes_on_page=0  # We don't have this info here
                    )

                    # Log driver reset
                    skip_logger.log_driver_reset(
                        page_url=url,
                        page_number=page_number,
                        reason="session_corruption",
                        pages_since_reset=pages_since_reset,
                        total_images_processed=total_images_processed,
                        session_health_check="corruption_detected"
                    )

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

        # ENHANCED VIDEO PROCESSING WITH IMMEDIATE ADDITION
        current_video_report = None
        if run_videos_flow:
            try:
                debug_log("Starting video processing", "INFO")
                video_data = process_videos_in_page(driver)
                debug_log(f"Processed {len(video_data)} videos", "INFO")
                
                # Generate and save video report immediately
                if video_data:
                    sno, current_video_report = gen_video_report(wb, output_file, video_data, sno, url, page_number)
                    debug_log(f"Generated video report for page {i+1}", "INFO")
                    
                    # Store for final formatting
                    all_video_reports.append(current_video_report)
                    
                    # Save workbook immediately after video processing
                    wb.save(output_file)
                    debug_log(f"Video data saved immediately for page {i+1}", "SUCCESS")
                    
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

                    # Log the skipped page
                    skip_logger.log_skipped_page(
                        page_url=url,
                        page_number=page_number,
                        error_message=str(e),
                        reason="session_corruption_video_processing",
                        total_iframes_on_page=0
                    )

                    # Log driver reset
                    skip_logger.log_driver_reset(
                        page_url=url,
                        page_number=page_number,
                        reason="session_corruption_video",
                        pages_since_reset=pages_since_reset,
                        total_images_processed=total_images_processed,
                        session_health_check="corruption_detected"
                    )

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

        # Periodic cleanup
        if pages_since_reset % 3 == 0:
            cleanup_resources()

        # Check driver health after processing
        if not is_driver_session_healthy(driver):
            debug_log("Driver session unhealthy after page processing", "WARNING")

            # Log driver reset
            skip_logger.log_driver_reset(
                page_url=url,
                page_number=page_number,
                reason="unhealthy_session",
                pages_since_reset=pages_since_reset,
                total_images_processed=total_images_processed,
                session_health_check="failed"
            )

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

# Final processing - ONLY FORMATTING NOW (IMAGES ALREADY ADDED)
try:
    debug_log("Starting final formatting process", "INFO")
    
    if run_images_flow and output_file:
        # Final backup - run original add_images as safety net
        debug_log("Running final backup image addition", "INFO")
        add_images(output_file, driver)
        
        # Final formatting
        wb_final = load_workbook(output_file)
        format_cells(wb_final, None)
        wb_final.save(output_file)
        debug_log("Image formatting completed", "INFO")

    if run_videos_flow and all_video_reports:
        # Final formatting for videos
        for video_report in all_video_reports:
            format_cells(wb, video_report)
        debug_log("Video formatting completed", "INFO")
    
    # Final save
    if wb and output_file:
        wb.save(output_file)
        debug_log("Final workbook save completed", "INFO")
        
    # Update total pages processed and print summary
    skip_logger.update_pages_processed(len(all_urls))
    skip_logger.print_summary()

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
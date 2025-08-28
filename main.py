import json
import os
import re
import time
import io
import base64
import requests
import openpyxl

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
from process_iframes import process_images_in_page, process_videos_in_page
from gen_report import gen_image_report,gen_video_report
from config import *
from workbook_helper import create_workbook, format_cells


def get_paragraph_from_url(driver, url):
    """
        Opens a URL in a new browser tab using Selenium WebDriver and extracts all text from the page body.

        The function:
        - Opens the given URL in a new browser tab.
        - Waits briefly for the page to load (uses `time.sleep`, but `WebDriverWait` is recommended for robustness).
        - Extracts the visible text content from the <body> tag.
        - Closes the new tab and switches back to the original tab.

        Args:
            driver (selenium.webdriver): The active Selenium WebDriver instance.
            url (str): The URL of the page from which to extract the paragraph text.

        Returns:
            tuple: A tuple containing the WebDriver instance and the extracted text (str).
                   If an error occurs, returns the WebDriver instance and an empty string.
    """
    driver.execute_script("window.open(arguments[0], '_blank');", url)
    driver.switch_to.window(driver.window_handles[-1])
    time.sleep(2)  # Or use WebDriverWait for more robustness

    try:
        # Wait until the div with id=longdescid is present
        p_text = driver.find_element(By.TAG_NAME, "body").text
        # print("found ",p_text)
        driver.close()
        driver.switch_to.window(driver.window_handles[0])

        return driver, p_text

    except Exception as e:
        print("❌ Error extracting paragraph:", e)
        driver.close()
        driver.switch_to.window(driver.window_handles[0])
        return driver, ""


def image_url_to_base64(url):
    """
    image url -> base64 encoded string
    :param url:
    :return: base64 encoded image
    """
    #print(url)
    response = requests.get(url)
    # #print(response.close)
    # #print(response.status_code)
    return base64.b64encode(response.content).decode('utf-8')

def get_page_number(driver):
    """
        Extracts the current page number from a web page using Selenium WebDriver.

        This function attempts to:
        - Scroll to the bottom of the page to ensure all content is loaded.
        - Locate and extract the value from a known input field (using `page_form_xpath`).
        - If that fails, tries a backup XPath.
        - If both fail, attempts to retrieve the page number from a different element (using `page_number_xpath`).

        Args:
            driver (selenium.webdriver): The active Selenium WebDriver instance used to interact with the page.

        Returns:
            str: The extracted page number as a string. If the page number cannot be found, returns "-".
    """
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
        # print(f"An error occurred in {e}")
        page_number = "-"

    return page_number



# setup driver for page traversal
driver = setup_driver(run_url)
print("done setting up driver")
all_urls, course_name = get_all_urls(driver)

# print(all_urls)
# course_name = "Test"
# all_urls = ['https://plus.pearson.com/products/37f028e5-f44d-4a61-9c94-cc1025bc4b7b/pages/urn:pearson:entity:8e44f26e-4197-4eb1-861e-e3646569233b?userPreferredType=read']

# print("done getting all urls")
# print(all_urls)
images_data, video_data = [], []
sno = 0

wb, output_file = None, None

if run_images_flow:
    wb, output_file = create_workbook(course_name)
    workbook = wb

if run_videos_flow:
    wb, output_file = create_workbook(course_name, True)
    workbook = wb
image_names = ['print_page_illustration.png']
i=0
for url in all_urls:    #page iteration
    if i%5==0:
        image_names = ['print_page_illustration.png']
    i+=1

    try:
        driver.get(url)
    except:
        print("Error in Navigation URL not reachable")
        break

    # scroll to end
    
    try:
        print("scrolling down")
        time.sleep(2)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        # body = driver.find_element(By.TAG_NAME, 'body')
        # for i in range(20):
        #     driver.send_keys(Keys.DOWN)
        #     time.sleep(0.05)
    except Exception as e:

        print("Error in scroll to end")
        print(e)

    time.sleep(page_loop_delay)
    # actions = ActionChains(driver)

    # Press Down Arrow 5 times
    body = driver.find_element(By.TAG_NAME, "body")
    driver.execute_script("arguments[0].focus();", body)
    for _ in range(20):
        print("pressed down")
        # actions.send_keys(Keys.DOWN).perform()
        # driver.execute_script("window.scrollBy(0, 100);")
        
        ActionChains(driver).move_to_element(body).click().send_keys(Keys.PAGE_DOWN).perform()
        
        # body.send_keys(Keys.PAGE_DOWN)
        # force_scroll(driver, 800)
        time.sleep(0.2)

    if run_images_flow:
        images_data, updated_image_names = process_images_in_page(driver, image_names)
        # image_names+=updated_image_names
    if run_videos_flow:
        video_data = process_videos_in_page(driver)

    page_number = get_page_number(driver)

    if run_images_flow:
        sno, image_report = gen_image_report(wb, output_file, images_data, sno, url, page_number)

    if run_videos_flow:
        sno, video_report = gen_video_report(wb, output_file, video_data, sno, url, page_number)


if run_images_flow:
    format_cells(wb, image_report)

    #add images
    add_images(image_report, driver)

if run_videos_flow:
    format_cells(wb, video_report)


print("="*10,"Finshed Execution","="*10)
import requests
from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from io import BytesIO
import  io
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
# import pdb
import base64
import requests

from config import *


def setup_driver(url=False):
    # Setup Edge
    # edge_install = EdgeChromiumDriverManager().install()
    # folder = os.path.dirname(edge_install)
    # edgedriver_path = os.path.join(folder, "msedgedriver.exe")
    edgedriver_path = "msedgedriver.exe"
    service = Service(edgedriver_path)
    driver = webdriver.Edge(service=service)
    driver.maximize_window()

    # Navigate to the Pearson Hub
    driver.get(pearson_hub_apps_dashboard)
    time.sleep(15)

    # Perform login process
    login_xpath = ("/html/body/div/app-root/main/div/unily-spa/dynamic-content-viewer/section/"
                   "upgrade-component-wrapper/div/div/div[4]/div/div[2]/div/reusable-widget/div/"
                   "ufs-app-list-rollup/ufs-responsive-list-rollup/section/ul/li[4]/ufs-app-list-rollup-item/"
                   "div/div[2]/div[1]/button")
    # login_xpath = r"/html/body/div/app-root/main/div/unily-spa/dynamic-content-viewer/section/upgrade-component-wrapper/div/div/div[4]/div/div[2]/div/reusable-widget/div/ufs-app-list-rollup/ufs-responsive-list-rollup/section/ul/li[5]/ufs-app-list-rollup-item/div/div[2]/div[1]/button"
    #
    # driver.find_element(By.XPATH, login_xpath).click()
    button = driver.find_element(By.XPATH, pearson_plus_nav_button)
    button.click()
    time.sleep(40)
    return driver
    # Go to ebook url
    # driver.get(url)
    # time.sleep(20)
    #
    # print("Current URL:", driver.current_url)
    # return driver

def  download_image(url, driver):

    cookies = driver.get_cookies()
    cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }

    response = requests.get(url, headers=headers, cookies=cookies_dict)

    if response.status_code == 200:
        with open('video_image.jpg', 'wb') as file:
            file.write(response.content)
            img_screenshot = response.content
            return img_screenshot
    else:
        hi=5


#Load workbook
def add_images(xlsx, driver):
    """
    Add images to excel after report is generated
    :param xlsx:
    :param driver:
    :return: Updated xlsx with images added.
    """
    wb = load_workbook(xlsx)
    #wb = load.workbook(xlsx)
    ws = wb.active  # Use wb['SheetName'] if needed

    # driver = setup_driver()
    # print("Driver_called successfully")
    ws["U1"] = "Image"
    # Iterate through rows starting from the second row (assuming row 1 is header)
    for row in range(2, ws.max_row + 1):
        url = ws[f"F{row}"].value

        if url:
            # try:
            #     img_content =download_image(url, driver)
            #     # Download the image from the URL
            #     #response = requests.get(url, timeout=10)
            #     #response.raise_for_status()
            #     img_data = BytesIO(img_content)

            #     # Save the image in memory as a temporary PIL image
            #     img = Image(img_data)
            #     img.width = 200  # Resize if needed
            #     img.height = 150

            #     # Insert the image into column M
            #     cell_location = f"N{row}"
            #     ws.add_image(img, cell_location)
            #     print("success")
            #     #print(ss)
            # except Exception as e:
            #     print(f"❌ Failed to process row {row} - URL: {url} - Error: {e}")
            try:
                img_content = download_image(url, driver)

                # Use PIL to resize and compress
                pil_img = PILImage.open(BytesIO(img_content))
                max_width = 200
                aspect_ratio = pil_img.height / pil_img.width
                new_height = int(max_width * aspect_ratio)

                pil_img_resized = pil_img.resize((max_width, new_height), PILImage.LANCZOS)

                buffer = io.BytesIO()
                pil_img_resized.save(buffer, format='PNG', optimize=True)
                buffer.seek(0)

                img = Image(buffer)
                img.width = max_width
                img.height = new_height

                cell_location = f"U{row}"
                ws.add_image(img, cell_location)
                print("✅ Inserted image at", cell_location)

            except Exception as e:
                print(f"❌ Failed to process row {row} - URL: {url} - Error: {e}")

    # Save the modified Excel file
    wb.save(xlsx)
    print("Done adding images")
    return xlsx

    
# xlsx = "20250724_135359_marketing_real_people_real_choices_12e_Image_report.xlsx"
#
#
# add_images(xlsx)

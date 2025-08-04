import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from config import *

def setup_driver(url):

    edgedriver_path = "msedgedriver.exe"
    service = Service(edgedriver_path)
    driver = webdriver.Edge(service=service)
    driver.maximize_window()

    # Navigate to the Pearson Hub
    driver.get(pearson_hub_apps_dashboard)
    time.sleep(15)


    button = driver.find_element(By.XPATH, pearson_plus_nav_button)
    button.click()
    time.sleep(40)

    # Go to ebook url
    driver.get(url)
    time.sleep(20)

    return driver
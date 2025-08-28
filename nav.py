from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
import time
from config import *

def get_item_type(element):
    """
    Determines the type of a TOC item based on its class attributes.

    Args:
        element (bs4.element.Tag): A BeautifulSoup element representing a TOC item link.

    Returns:
        str: The item type, which can be "page", "container", "assessment", or "unknown".
    """
    classes = element.get("class", [])
    if "page" in classes:
        return "page"
    elif "container" in classes:
        return "container"
    elif "learnosity-assessment" in classes:
        return "assessment"
    else:
        return "unknown"

def extract_nested_structure_recursive(html_content):
    """
    Parses the HTML content of the Table of Contents and extracts its hierarchical structure.

    Args:
        html_content (str): The HTML content as a string.

    Returns:
        list: A list of dictionaries representing the nested TOC structure, each with keys:
              'id', 'page', 'label', 'expanded', 'type', and optionally 'children'.
    """
    soup = BeautifulSoup(html_content, 'html.parser')

    def process_item(element):
        link = element.find('a', attrs={"aria-controls": True, "aria-label": True})
        if not link:
            return None

        item_data = {
            "id": link.get("aria-controls"),
            "page": link.get("TOCPrintPage"),
            "label": link.get("aria-label"),
            "expanded": "expandedTitle" in link.get("class", []),
            "type": get_item_type(link),
            "children": []
        }

        child_ul = element.find('ul', class_="child-list-group")
        if child_ul:
            for child_li in child_ul.find_all('li', recursive=False):
                child_data = process_item(child_li)
                if child_data:
                    item_data["children"].append(child_data)

        return item_data

    # Start with top-level items
    top_level_items = soup.select('.toc-parent')
    structure = []

    for item in top_level_items:
        item_data = process_item(item)
        if item_data:
            structure.append(item_data)

    return structure

def extract_ids(items):
    """
    Recursively extracts all 'id' values from a nested TOC structure.

    Args:
        items (list): A list of TOC item dictionaries (from `extract_nested_structure_recursive`).

    Returns:
        list: A flat list of all item 'id' values in the hierarchy.
    """
    ids = []
    for item in items:
        ids.append(item['id'])
        if item.get('children'):
            ids.extend(extract_ids(item['children']))
    return ids

def expand_toc_box(driver):
    """
    Expands the TOC (Table of Contents) panel in the UI using known selectors.

    Args:
        driver (selenium.webdriver): The active Selenium WebDriver instance.

    Returns:
        selenium.webdriver: The WebDriver after attempting to expand the TOC.
    """
    try:
        toc_button = driver.find_element(By.CSS_SELECTOR, toc_button_class)
        toc_button.click()
        time.sleep(2)

    except:
        try:
            driver.find_element(By.XPATH, toc_xpath).click()
            time.sleep(2)
        except:
            print("Error finding TOC button")

    return driver

def expand_toc_content(driver):
    """
    Executes JavaScript in the browser to expand all collapsible TOC content items.

    Args:
        driver (selenium.webdriver): The active Selenium WebDriver instance.

    Returns:
        selenium.webdriver: The WebDriver after expanding all TOC dropdowns.
    """
    try:
        script = """
        // Function to expand all dropdown containers
        function expandAllDropdowns() {
          console.log("Starting to expand all dropdowns...");

          const expandElements = document.querySelectorAll('.expandContainer .expand');
          console.log(`Found ${expandElements.length} expandable elements`);

          let expandedCount = 0;

          expandElements.forEach((element, index) => {
            const parentContent = element.closest('.content');

            if (parentContent && parentContent.classList.contains('collapsedTitle') && 
                !parentContent.classList.contains('expandedTitle')) {
              console.log(`Clicking element #${index} to expand it`);
              element.click();
              expandedCount++;
              setTimeout(() => {}, 10);
            }
          });

          console.log(`Expanded ${expandedCount} dropdowns`);
          return `Successfully expanded ${expandedCount} dropdowns`;
        }

        // Execute the function
        return expandAllDropdowns();
        """

        driver.execute_script(script)
        driver.execute_script(script)
        driver.execute_script(script)
        time.sleep(1)
        return driver
    except:
        print("Error expanding TOC content")
        return driver

def convert_to_template(url):
    """
    Converts a specific page URL into a template URL with a placeholder for dynamic insertion.

    Args:
        url (str): A full URL pointing to a TOC page (e.g., ending with /pages/{id}?params).

    Returns:
        str: A formatted template URL where the page ID can be inserted dynamically.
    """
    parts = url.split('/pages/')
    if len(parts) > 1:
        return f"{parts[0]}/pages/{{}}?{parts[1].split('?')[1]}"
    return url



def get_all_urls(driver):
    """
    Extracts all page URLs from the expanded Table of Contents of the course page.

    Steps:
    - Expands the TOC panel and content dropdowns.
    - Extracts and parses the TOC HTML content into a nested structure.
    - Gathers all page IDs and constructs corresponding URLs from a base template.
    - Optionally extracts the course title from the page.

    Args:
        driver (selenium.webdriver): The active Selenium WebDriver instance.

    Returns:
        tuple:
            - list: List of constructed URLs for each page in the TOC.
            - str: Course title (if found), otherwise an underscore "_".
    """
    driver = expand_toc_box(driver)

    course_title_text = "_"
    try:
        course_title = driver.find_element(By.CLASS_NAME, 'drawer-book-title')
        course_title_text = course_title.text
    except:
        pass

    driver = expand_toc_content(driver)
    toc_element = driver.find_element(By.CSS_SELECTOR, toc_div_class)

    html_content = toc_element.get_attribute("outerHTML")
    structure = extract_nested_structure_recursive(html_content)

    ids = extract_ids(structure)

    base_url = convert_to_template(run_url)
    print(base_url)

    urls_list = [base_url.format(id) for id in ids]


    return urls_list, course_title_text
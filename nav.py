from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
import time
from config import *

def get_item_type(element):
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
    ids = []
    for item in items:
        ids.append(item['id'])
        if item.get('children'):
            ids.extend(extract_ids(item['children']))
    return ids

def expand_toc_box(driver):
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
        time.sleep(1)
        return driver
    except:
        print("Error expanding TOC content")
        return driver

def convert_to_template(url):
    parts = url.split('/pages/')
    if len(parts) > 1:
        return f"{parts[0]}/pages/{{}}?{parts[1].split('?')[1]}"
    return url



def get_all_urls(driver):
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
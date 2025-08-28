import re, os
import time, requests, base64
from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
from llava_helper import llava_34b_API
from config import *
from video_helper import extract_videos_from_iframes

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
        # print("❌ Error extracting paragraph:", e)
        driver.close()
        driver.switch_to.window(driver.window_handles[0])
        return driver, ""


# def get_long_description_from_siblings_bs4(figure_element, driver):
#     """
#     Extract long description text from sibling elements of the figure using BeautifulSoup
#
#     Args:
#         figure_element: A Selenium WebElement representing a figure
#
#     Returns:
#         str: The extracted long description text, or empty string if not found
#     """
#     try:
#         # Get the parent element's HTML
#         parent_html = figure_element.get_attribute('outerHTML')
#         # Parse with BeautifulSoup
#         soup = BeautifulSoup(parent_html, 'html.parser')
#         # #print(soup)
#         # Find the figure element in the soup
#         figure_soup = soup.find('figure')
#         found_aria = False
#
#         image = figure_soup.find("img")
#
#         # print("sowjnaya searching for img", "************* Figure Imagee ***************", figure_soup, "------>", image)
#         if image:
#             try:
#                 desc_id = image.get("aria-describedby").replace("longdesc_", "")  # .replace("_","-")
#             except:
#                 return None
#             if desc_id:
#
#                 found_aria = desc_id
#                 # print("✅ 'aria-describedby' is present:", desc_id)
#                 baseurl = f"https://plus.pearson.com/eps/pearson-reader/api/item/36e981a4-08d1-4866-a63b-d465277130f2/1/file/young-upwmp-15e-etext_eText_v5/OPS/longalt/{desc_id}.xhtml#longdescid"
#                 # baseurl = images_baseurl.format(desc_id,desc_id)
#                 previous_url = driver.current_url
#
#                 driver, found_aria = get_paragraph_from_url(driver, baseurl)
#                 # driver.get(previous_url)
#                 # next_element = driver.find_element(By.XPATH,"/html/body/div[1]/div[2]/div[1]/div/div/div[1]/div/div[1]/div/ul/div[2]/div/svg")
#             else:
#                 print("❌ 'aria-describedby' is missing.")
#
#         # Look for the longdesccontent div that is a sibling to the figure's parent div
#         if figure_soup:
#             # Navigate to the parent's parent (the container of both the figure and longdesccontent)
#             parent_div = figure_soup.parent
#
#             # Look for the longdesccontent div among the siblings or children of parent
#             longdesc_div = parent_div.find_next_sibling('div')
#             if longdesc_div:
#                 longdesc_content = longdesc_div.find('div', class_='longdesccontent')
#                 if longdesc_content:
#                     # Extract and join all paragraph texts
#                     paragraphs = longdesc_content.find_all('p')
#                     if paragraphs:
#                         return '\n\n'.join(p.get_text(strip=True) for p in paragraphs)
#
#                     # If no paragraphs, try to get list items
#                     list_items = longdesc_content.find_all('li')
#                     if list_items:
#                         list_text = '\n• '.join(li.get_text(strip=True) for li in list_items)
#                         # Add any standalone paragraphs
#                         standalone_text = longdesc_content.get_text(strip=True)
#                         for li_text in [li.get_text(strip=True) for li in list_items]:
#                             standalone_text = standalone_text.replace(li_text, '')
#                         standalone_text = standalone_text.strip()
#
#                         if standalone_text:
#                             return standalone_text + '\n\n• ' + list_text
#                         return '• ' + list_text
#
#                     # If no structured elements found, get all text
#                     return longdesc_content.get_text(strip=True)
#     except Exception as e:
#         print(f"BS4 extraction error: {str(e)}")
#
#     return None
def get_long_description_from_siblings_bs4(figure_element, driver):
    """
    Extract long description text from sibling elements of the figure using BeautifulSoup.

    Args:
        figure_element: A Selenium WebElement representing a figure
        driver: The Selenium WebDriver instance to navigate

    Returns:
        str: The extracted long description text, or empty string if not found
    """
    try:
        # Get the parent element's HTML
        # parent_html = figure_element.get_attribute('outerHTML')
        parent_html = figure_element.find_element(By.XPATH, '../..').get_attribute('outerHTML')
        # Parse with BeautifulSoup
        soup = BeautifulSoup(parent_html, 'html.parser')

        # Find the figure element in the soup
        figure_soup = soup.find('figure',id=figure_element.get_attribute('id'))
        # print("----",figure_soup)

        # Find the image inside the figure and get its aria-describedby attribute
        image = figure_soup.find('img')
        if image:
            try:
                # Extract aria-describedby ID value
                desc_id = image.get("aria-describedby")
                # print("+++",desc_id)
                if not desc_id:
                    return None
                print(parent_html)
            except AttributeError:
                return None  # No aria-describedby found

            # If aria-describedby is found, construct the base URL to fetch the description
            if desc_id:
                # Find the corresponding longdesc div by aria-describedby ID
                longdesc_div = soup.find('div', id=desc_id)
                print(longdesc_div)
                if longdesc_div:
                    # Find the <a> tag within the longdesc div to get the full description link
                    link = longdesc_div.find('a')
                    print(link)
                    if link:
                        full_text_url = link.get('href')  # Get the URL to the full text
                        if full_text_url:
                            # Dynamically construct the full base URL based on parts of the href attribute
                            baseurl = construct_dynamic_baseurl(driver, full_text_url)
                            driver, longdesc_text = get_paragraph_from_url(driver, baseurl)
                            return longdesc_text

        return None  # No description found
    except Exception as e:
        print(f"BS4 extraction error: {str(e)}")

    return None


def construct_dynamic_baseurl(driver, full_text_url):
    """
    Constructs a dynamic base URL from a relative or absolute href in the longdesc link.

    Args:
        driver: The Selenium WebDriver instance to access page properties
        full_text_url: The relative or full URL of the long description

    Returns:
        str: The complete base URL
    """
    try:
        # If the URL is relative, we need to prepend the domain or base URL
        if full_text_url.startswith('/'):
            # Assuming the URL is relative, get the domain or base URL from the current page
            domain = driver.current_url.split("/")[2]  # Extract domain from current page URL
            baseurl = f"https://{domain}{full_text_url}"
        else:
            # If the URL is absolute, return it directly
            baseurl = full_text_url

        return baseurl
    except Exception as e:
        print(f"Error constructing dynamic base URL from {full_text_url}: {str(e)}")
        return full_text_url  # Fallback to the original URL


def get_longdesc_ele(driver, selectors):
    """
    Attempts to locate a <div> element containing one of the specified class name substrings using CSS selectors.

    Iterates through a list of class name fragments and tries to find a matching <div> element on the page.
    Returns the first successfully found element.

    Args:
        driver (selenium.webdriver): The active Selenium WebDriver instance.
        selectors (list of str): A list of class name substrings to search for in <div> elements.

    Returns:
        WebElement or None: The first matching WebElement if found, otherwise None.

    """
    longdesc_element = None
    for class_name in selectors:
        try:
            longdesc_element = driver.find_element(By.CSS_SELECTOR, f"div[class='{class_name}']")
            if longdesc_element:
                break
        except Exception as e:
            # print("error ",class_name,e)

            continue

    if longdesc_element:
        print("Element found!")
        return longdesc_element
    else:
        print("Element not found.")

def get_long_description_from_siblings(driver, figure_element):
    """
    Extract long description text from sibling elements of the figure

    Args:
        driver: WebDriver instance
        figure_element: A Selenium WebElement representing a figure

    Returns:
        str: The extracted long description text, or empty string if not found
    """
    try:
        img = figure_element.find_element(By.TAG_NAME, "img")
        aria_desc = img.get_attribute("aria-describedby")
        print("aria desc:",aria_desc)

    except:
        print("aria desc error not found in fugure")


    try:
        # Try to find the parent of the figure
        parent = figure_element.find_element(By.XPATH, "./..")

        # Look for longdesccontent as a direct child of the parent
        # longdesc_element = parent.find_element(By.XPATH, "./div/div[@class='pearson-component longdesccontent']")
        # longdesc_element = parent.find_element_by_css_selector("div[class*='Long-desc-content']")
        longdesc_element = get_longdesc_ele(parent, long_desc_class)
        longdesc_element = longdesc_element.get_attribute('outerHTML')
        print("found_long")
        soup = BeautifulSoup(longdesc_element, 'html.parser')
        longdesc_element = soup.get_text(separator='\n')
        if longdesc_element:
            return longdesc_element
        # Get the text content
        # if longdesc_element:
        #     return longdesc_element.text.strip()
    except:
        print("failed try 1")
        try:
            parent = figure_element.find_element(By.XPATH, "./../..")
            # print(parent.get_attribute('outerHTML'))
            

            # Look for longdesccontent as a direct child of the parent
            # longdesc_element = parent.find_element(By.XPATH, "./div/div[@class='pearson-component longdesccontent']")
            # longdesc_element = parent.find_element_by_css_selector("div[class*='Long-desc-content']")
            longdesc_element = get_longdesc_ele(parent, long_desc_class)
            longdesc_element = longdesc_element.get_attribute('outerHTML')
            print("found_long")
            soup = BeautifulSoup(longdesc_element, 'html.parser')
            longdesc_element = soup.get_text(separator='\n')
            if longdesc_element:
                return longdesc_element
        except:
            print("failed try 2")
        pass

    try:
        # Alternative approach: look for any longdesccontent div that follows the figure
        longdesc_element = figure_element.find_element(By.XPATH,
                                                       "following::div[contains(@class, 'longdesccontent')][1]")
        if longdesc_element:
            return longdesc_element.text.strip()
    except:
        print("failed try 2")
        pass

    return None


def get_long_description(figure_element):
    """
    Extract only the long description text from a Selenium figure element

    Args:
        figure_element: A Selenium WebElement representing a figure

    Returns:
        str: The extracted long description text, or empty string if not found
    """
    # Get the HTML content of the figure element
    figure_html = figure_element.get_attribute('outerHTML')

    # Parse it with BeautifulSoup
    soup = BeautifulSoup(figure_html, 'html.parser')

    # Try multiple strategies to find the long description element
    long_desc_div = None

    # Strategy 1: Look for div with Long-desc-content class
    long_desc_div = soup.find('div', class_='Long-desc-content')

    # Strategy 2: If not found, look for div with StyleLongDescription in class
    if not long_desc_div:
        long_desc_div = soup.find('div', class_=lambda c: c and 'StyleLongDescription' in c)

    # If we found the long description element
    if long_desc_div:
        # Get all paragraphs
        paragraphs = long_desc_div.find_all('p')
        if paragraphs:
            # Join the text of all paragraphs with newlines
            return '\n\n'.join(p.get_text(strip=True) for p in paragraphs)
        else:
            # If no paragraphs, get the text directly
            return long_desc_div.get_text(strip=True)

    # Return empty string if no long description found
    return ""


def find_long_description(figure):
    """Find the long description element using multiple strategies"""
    # List of potential selectors to try
    selectors = [
        "div.Long-desc-content",  # Class name is exactly Long-desc-content
        "div[class*='Long-desc-content']",  # Class name contains Long-desc-content
        "div[class*='StyleLongDescription']",  # Class contains StyleLongDescription
        "div[class*='longdesc']",  # Class contains longdesc (case insensitive)
        "div[class*='long'][class*='desc']",  # Class contains both 'long' and 'desc'
        # Add more selectors as you discover different patterns
    ]

    # Try each selector
    for selector in selectors:
        try:
            element = figure.find_element(By.CSS_SELECTOR, selector)
            if element:
                return element
        except:
            continue

    # If nothing found, look for an element that might have descriptive content
    # based on its content and position
    try:
        # Look for any divs that are direct children of the figure
        divs = figure.find_elements(By.XPATH, "./div")
        for div in divs:
            # Check if this div has substantial text content
            text = div.text.strip()
            if len(text) > 50:  # Arbitrary threshold - adjust as needed
                return div
    except:
        pass

    return None


def image_url_to_base64(url):
    #print(url)
    response = requests.get(url)
    # #print(response.close)
    # #print(response.status_code)
    return base64.b64encode(response.content).decode('utf-8')


def detect_named_colors(text):
    # Comprehensive list of colors (CSS colors, Crayola colors, etc.)
    color_names = [
        "red", "blue", "green", "yellow", "black", "white", "orange", "pink",
        "purple", "brown", "gray", "grey", "cyan", "magenta", "gold", "silver",
        "teal", "maroon", "violet", "indigo", "lime", "navy", "peach", "beige",
        "ivory", "lavender", "turquoise", "coral", "emerald", "crimson",
        "chocolate", "khaki", "plum", "salmon", "mustard", "amber", "charcoal",
        "jade", "aquamarine", "fuchsia", "olive", "tan", "sepia", "ruby",
        "sapphire", "amethyst", "copper", "bronze", "periwinkle", "ochre",
        "mint", "chartreuse", "raspberry", "apricot", "scarlet", "cerulean"
    ]

    # Modifiers that can appear before color names
    modifiers = ["light", "dark", "pale", "deep", "bright", "soft", "vivid", "dull"]

    # Generate patterns for colors with modifiers (e.g., "light blue")
    color_pattern = r"\b(?:{})?\s*({})\b".format("|".join(modifiers), "|".join(color_names))

    # Find all matches (case-insensitive)
    matches = re.findall(color_pattern, text, re.IGNORECASE)

    # Return unique matches, ignoring duplicates
    return list(set(matches))

def get_paragraph_from_url_with_context(driver, url, iframe_context=None):
    """
    Opens a URL in a new browser tab and extracts text, while preserving iframe context.
    
    Args:
        driver: Selenium WebDriver instance
        url: URL to fetch content from
        iframe_context: Tuple of (iframe_index, iframe_element) to restore context
    
    Returns:
        tuple: (driver, extracted_text)
    """
    # Store the current iframe context before switching
    current_window = driver.current_window_handle
    
    # Open new tab
    driver.execute_script("window.open(arguments[0], '_blank');", url)
    driver.switch_to.window(driver.window_handles[-1])
    time.sleep(2)

    try:
        p_text = driver.find_element(By.TAG_NAME, "body").text
        driver.close()
        
        # Switch back to original window
        driver.switch_to.window(current_window)
        
        # Restore iframe context if it was provided
        if iframe_context is not None:
            iframe_index, iframe_element = iframe_context
            try:
                # Re-find and switch to the iframe
                iframes = driver.find_elements(By.TAG_NAME, 'iframe')
                if iframe_index < len(iframes):
                    driver.switch_to.frame(iframes[iframe_index])
                else:
                    # Fallback: try to switch to the iframe element if still valid
                    driver.switch_to.frame(iframe_element)
            except:
                # If iframe switching fails, we'll handle this in the calling function
                pass
        
        return driver, p_text

    except Exception as e:
        driver.close()
        driver.switch_to.window(current_window)
        
        # Restore iframe context on error too
        if iframe_context is not None:
            iframe_index, iframe_element = iframe_context
            try:
                iframes = driver.find_elements(By.TAG_NAME, 'iframe')
                if iframe_index < len(iframes):
                    driver.switch_to.frame(iframes[iframe_index])
            except:
                pass
                
        return driver, ""


# def get_long_description_from_siblings_bs4_fixed(figure_element, driver, iframe_context=None):
#     """
#     Extract long description text with proper iframe context management.
#     """
#     try:
#         parent_html = figure_element.find_element(By.XPATH, '../..').get_attribute('outerHTML')
#         soup = BeautifulSoup(parent_html, 'html.parser')
#         figure_soup = soup.find('figure', id=figure_element.get_attribute('id'))

#         image = figure_soup.find('img')
#         if image:
#             try:
#                 desc_id = image.get("aria-describedby")
#                 if not desc_id:
#                     return None
#             except AttributeError:
#                 return None

#             if desc_id:
#                 longdesc_div = soup.find('div', id=desc_id)
#                 if longdesc_div:
#                     link = longdesc_div.find('a')
#                     if link:
#                         full_text_url = link.get('href')
#                         if full_text_url:
#                             baseurl = construct_dynamic_baseurl(driver, full_text_url)
#                             # Pass iframe context to preserve it
#                             driver, longdesc_text = get_paragraph_from_url_with_context(
#                                 driver, baseurl, iframe_context
#                             )
#                             return longdesc_text

#         return None
#     except Exception as e:
#         print(f"BS4 extraction error: {str(e)}")
#         return None

# def get_long_description_from_siblings_bs4_fixed(figure_element, driver, iframe_context=None):
#     """
#     Extract long description text with proper iframe context management.
#     Works even if the <div class="longdesc"> is outside <figure>.
#     """
#     try:
#         # Get the entire section HTML where the figure lives
#         section_html = figure_element.find_element(By.XPATH, 'ancestor::section').get_attribute('outerHTML')
#         soup = BeautifulSoup(section_html, 'html.parser')

#         # Try to identify the correct <figure> block
#         figure_id = figure_element.get_attribute('id')
#         if figure_id:
#             figure_soup = soup.find('figure', id=figure_id)
#         else:
#             # Fallback: locate img in this figure by src match
#             try:
#                 img_src = figure_element.find_element(By.TAG_NAME, 'img').get_attribute('src')
#                 figure_soup = soup.find('img', src=lambda s: s and img_src.split('/')[-1] in s)
#                 if figure_soup:
#                     figure_soup = figure_soup.find_parent('figure')
#             except:
#                 figure_soup = None

#         if not figure_soup:
#             return None

#         # Extract the aria-describedby from the img
#         image = figure_soup.find('img')
#         if not image:
#             return None

#         desc_id = image.get("aria-describedby")
#         if not desc_id:
#             return None

#         # Search for <div> with that ID anywhere in the section
#         longdesc_div = soup.find('div', id=desc_id)
#         if not longdesc_div:
#             return None

#         # Look for <a> inside the div and get href
#         link = longdesc_div.find('a')
#         if not link:
#             return None

#         full_text_url = link.get('href')
#         if not full_text_url:
#             return None

#         # Build complete URL and extract text from linked page
#         baseurl = construct_dynamic_baseurl(driver, full_text_url)
#         driver, longdesc_text = get_paragraph_from_url_with_context(
#             driver, baseurl, iframe_context
#         )
#         return longdesc_text

#     except Exception as e:
#         print(f"BS4 extraction error: {str(e)}")
#         return None

def get_long_description_from_siblings_bs4_fixed(figure_element, driver, iframe_context=None, debug=False):
    """
    Extract long description text with proper iframe context management.
    Works even if the <div class="longdesc"> is outside <figure> or in a higher-level container.
    """
    try:
        # 1️⃣ Try closest container that might hold both figure and longdesc
        container_elem = None
        try:
            container_elem = figure_element.find_element(By.XPATH, 'ancestor::*[contains(@class, "ls_figureset")]')
        except:
            try:
                container_elem = figure_element.find_element(By.XPATH, 'ancestor::section')
            except:
                pass

        # Fallback: whole page
        if container_elem:
            container_html = container_elem.get_attribute('outerHTML')
        else:
            container_html = driver.page_source
            if debug:
                print("[DEBUG] Using full page HTML for search.")

        soup = BeautifulSoup(container_html, 'html.parser')
        figure_soup = None

        # 2️⃣ Matching attempts
        # ID match
        figure_id = figure_element.get_attribute('id')
        if figure_id:
            figure_soup = soup.find('figure', id=figure_id)
            if debug:
                print(f"[DEBUG] ID match: {figure_id} -> {'Found' if figure_soup else 'Not found'}")

        # src match
        if not figure_soup:
            try:
                img_src = figure_element.find_element(By.TAG_NAME, 'img').get_attribute('src')
                img_filename = img_src.split('/')[-1]
                img_tag = soup.find('img', src=lambda s: s and img_filename in s)
                if img_tag:
                    figure_soup = img_tag.find_parent('figure')
                if debug:
                    print(f"[DEBUG] SRC match: {img_filename} -> {'Found' if figure_soup else 'Not found'}")
            except Exception as e:
                if debug:
                    print(f"[DEBUG] SRC match error: {e}")

        # alt match
        if not figure_soup:
            try:
                img_alt = figure_element.find_element(By.TAG_NAME, 'img').get_attribute('alt')
                img_tag = soup.find('img', alt=lambda a: a and a.strip() == img_alt.strip())
                if img_tag:
                    figure_soup = img_tag.find_parent('figure')
                if debug:
                    print(f"[DEBUG] ALT match: '{img_alt}' -> {'Found' if figure_soup else 'Not found'}")
            except Exception as e:
                if debug:
                    print(f"[DEBUG] ALT match error: {e}")

        # first <img> fallback
        if not figure_soup:
            img_tag = soup.find('img')
            if img_tag:
                figure_soup = img_tag.find_parent('figure') or img_tag
            if debug:
                print(f"[DEBUG] Fallback match: {'Found' if figure_soup else 'Not found'}")

        if not figure_soup:
            if debug:
                print("[DEBUG] No figure/image found. Returning None.")
            return None

        # 3️⃣ Get aria-describedby
        image = figure_soup.find('img')
        if not image:
            if debug:
                print("[DEBUG] No <img> in figure.")
            return None
        desc_id = image.get("aria-describedby")
        if not desc_id:
            if debug:
                print("[DEBUG] No aria-describedby.")
            return None
        if debug:
            print(f"[DEBUG] Found aria-describedby: {desc_id}")

        # 4️⃣ Find the <div> with that ID (search container first, then full page)
        longdesc_div = soup.find('div', id=desc_id)
        if not longdesc_div:
            if debug:
                print("[DEBUG] Not found in container, searching full page.")
            page_soup = BeautifulSoup(driver.page_source, 'html.parser')
            longdesc_div = page_soup.find('div', id=desc_id)

        if not longdesc_div:
            if debug:
                print(f"[DEBUG] No <div id='{desc_id}'> found.")
            return None

        # 5️⃣ Extract <a> and follow
        link = longdesc_div.find('a')
        if not link:
            if debug:
                print("[DEBUG] No link in longdesc div.")
            return None
        full_text_url = link.get('href')
        if not full_text_url:
            if debug:
                print("[DEBUG] Link has no href.")
            return None

        if debug:
            print(f"[DEBUG] Longdesc link: {full_text_url}")

        # 6️⃣ Fetch description text
        baseurl = construct_dynamic_baseurl(driver, full_text_url)
        driver, longdesc_text = get_paragraph_from_url_with_context(driver, baseurl, iframe_context)
        if debug:
            print("[DEBUG] Long description fetched." if longdesc_text else "[DEBUG] Long description empty.")
        return longdesc_text

    except Exception as e:
        print(f"BS4 extraction error: {str(e)}")
        return None





def process_iframe_recursively(driver, video_urls, image_names, section_heading, depth=0, max_depth=5):
    """
    Recursively process iframes to extract videos and images data

    Args:
        driver: WebDriver instance
        video_urls: Dictionary to store extracted URLs
        image_names: List to track processed image names
        section_heading: Current section heading
        depth: Current recursion depth
        max_depth: Maximum recursion depth to prevent infinite loops

    Returns:
        Updated video_urls dictionary
    """
    if depth > max_depth:
        # print(f"Maximum recursion depth {max_depth} reached, stopping further recursion")
        return video_urls

    # Get all iframes in current context
    iframes = driver.find_elements(By.TAG_NAME, 'iframe')
    # print(f"Found {len(iframes)} iframes at depth {depth}")

    for iframe_idx, iframe in enumerate(iframes):
        print("iframe src",iframe.get_attribute('src'))
        try:
            # Switch to the iframe
            driver.switch_to.frame(iframe)
            # print(f"Successfully switched to iframe {iframe_idx + 1}/{len(iframes)} at depth {depth}")

            # Extract the heading above the video if at top level
            try:
                if depth == 0:
                    heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
                    current_section_heading = heading_element.text.strip() if heading_element else section_heading
                else:
                    current_section_heading = section_heading
            except:
                current_section_heading = section_heading

            bare_imgs = driver.find_elements(By.TAG_NAME, 'img')
            print(f"Found {len(bare_imgs)} bare <img> tags at depth {depth}")

            # Process images within this iframe
            images_divs = driver.find_elements(By.TAG_NAME, 'figure')
            print(f"Found {len(images_divs)} images in iframe at depth {depth}")

            # Process each image/video
            for j in range(len(images_divs)):
                img_tags = images_divs[j].find_elements(By.TAG_NAME, 'img')
                if not img_tags:
                    print(f"[DEBUG] Skipping figure index {j} — no <img> found.")
                    continue  # go to next figure
                driver.execute_script("arguments[0].scrollIntoView();", images_divs[j])

                # Wait for a few seconds to let the page load completely
                time.sleep(1)
                try:
                    try:
                        img = images_divs[j].find_element(By.TAG_NAME, 'img')
                    except:
                        # print("img not found ",j)
                        element_html = images_divs[j].get_attribute('outerHTML')

                        # Parse the HTML with BeautifulSoup
                        soup = BeautifulSoup(element_html, 'html.parser')

                        # Now you can work with the element using BeautifulSoup
                        # print(soup.prettify())
                    video_url = img.get_attribute('src')

                    # Extract image using the same logic as before
                    cookies = driver.get_cookies()
                    cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}

                    headers = {
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
                    }

                    response = requests.get(video_url, headers=headers, cookies=cookies_dict)

                    if response.status_code == 200:
                        with open('video_image.jpg', 'wb') as file:
                            file.write(response.content)
                        img_screenshot = response.content
                    else:
                        continue

                    # Check for duplicate images
                    try:
                        image_name = os.path.basename(video_url)
                        if image_name in image_names:
                            continue
                        else:
                            image_names.append(image_name)
                    except:
                        pass

                    video_alt = img.get_attribute('alt')
                    # print(video_alt)
                    element_html = images_divs[j].get_attribute('outerHTML')

                    # Parse the HTML with BeautifulSoup
                    soup = BeautifulSoup(element_html, 'html.parser')

                    # Now you can work with the element using BeautifulSoup
                    # print(soup.prettify())

                    if True:  # video_url not in video_urls:
                        score = "-"
                        iframe_context = (iframe_idx, iframe)
                        # Process long description
                        try:
                            long_desc_found = None
                            link = None
                            if long_desc_found is None:
                                # print("Searching for long description")
                                # long_desc_found = get_long_description_from_siblings_bs4(images_divs[j], driver)
                                long_desc_found = get_long_description_from_siblings_bs4_fixed(
                                    images_divs[j], driver, iframe_context
                                )
                                # driver.switch_to.frame(iframe)
                                print("got sibling2", long_desc_found)
                            if long_desc_found is None:
                                try:
                                    print("entered fining sibling")
                                    long_desc_found = get_long_description_from_siblings(driver, images_divs[j])
                                    print("finding siblings ****", long_desc_found)
                                except Exception as e:
                                    print(f"Failed to find sibling long description: {str(e)}")
                                    pass
                            if long_desc_found is None: long_desc_found = get_long_description(images_divs[j])
                            # print("found *******", long_desc_found)
                            if long_desc_found is None:
                                try:
                                    # Look for the figure container first
                                    figure_container = images_divs[j]
                                    # Then find the long description div within that figure
                                    long_desc_div = find_long_description(figure_container)

                                    # Get the text content
                                    long_desc_found = long_desc_div.text

                                    # If that doesn't have content, try getting all paragraph elements within it
                                    if not long_desc_found or long_desc_found.strip() == "":
                                        p_elements = long_desc_div.find_elements(By.TAG_NAME, "p")
                                        long_desc_found = " ".join([p.text for p in p_elements if p.text.strip()])

                                except Exception as e:
                                    # Optionally log the exception
                                    # print(f"Failed to find style-based long description: {str(e)}")
                                    pass

                            # Try to find longdesc in sibling paragraph
                            if long_desc_found is None:
                                try:
                                    sibling_p = images_divs[j].find_element(By.XPATH, 'following-sibling::p[1]')
                                    a_tag = sibling_p.find_element(By.XPATH, './/a[contains(@class, "longdesc")]')
                                    link = a_tag.get_attribute('href')

                                    response = requests.get(link, cookies=cookies_dict)

                                    if response.status_code == 200:
                                        soup = BeautifulSoup(response.text, 'html.parser')
                                        body_text = soup.body.get_text(separator='\n', strip=True)
                                        long_desc_found = body_text
                                except:
                                    try:
                                        longdesc_content = images_divs[j].find_element(By.XPATH, "./../..")
                                        longdesc_content = longdesc_content.find_element(By.XPATH,
                                                                                         ".//div[@class='pearson-component longdesccontent']")
                                        ld = longdesc_content.get_attribute("outerHTML")
                                        soup = BeautifulSoup(ld, "html.parser")
                                        long_desc_found = soup.get_text(separator=" ")
                                    except:
                                        pass

                            score2 = "-"
                            if long_desc_found is None:
                                try:
                                    long_desc = images_divs[j].find_element(By.CLASS_NAME, "longdesccontent")
                                    long_desc = str(long_desc.get_attribute('innerHTML'))
                                except:
                                    long_desc = "-"
                            else:
                                print("----- ld found ------")
                                long_desc = long_desc_found
                                print(long_desc)

                            # Process the image with LLaVA API
                            if long_desc != "":
                                base64data = base64.b64encode(img_screenshot).decode('utf-8')
                                prompt = "You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{}' Is the alt text appropriate? If not, suggest a better version and explain why.".format(
                                    video_alt + long_desc)
                                score2 = llava_34b_API(base64data, prompt)

                                prompt = "Analyze the given image and determine whether it is decorative or study-related. Respond 'No' for images such as portraits, icons, logos, and landscapes that do not convey technical or instructional content. Respond 'Yes' for images like engineering drawings, graphs, tables, shapes, and flowcharts, which contain structured or technical information relevant for learning or analysis. Provide only 'Yes' or 'No' in your response, without any additional content."
                                score3 = llava_34b_API(base64data, prompt)
                            else:
                                base64data = base64.b64encode(img_screenshot).decode('utf-8')
                                prompt = "You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{}' Is the alt text appropriate? If not, suggest a better version and explain why.".format(
                                    video_alt)
                                score2 = llava_34b_API(base64data, prompt)

                                prompt = "Analyze the given image and determine whether it is decorative or study-related. Respond 'No' for images such as portraits, icons, logos, and landscapes that do not convey technical or instructional content. Respond 'Yes' for images like engineering drawings, graphs, tables, shapes, and flowcharts, which contain structured or technical information relevant for learning or analysis. Provide only 'Yes' or 'No' in your response, without any additional content."
                                score3 = llava_34b_API(base64data, prompt)

                        except Exception as e:
                            print("Got error ", e)
                            long_desc = "-"
                            score2 = "-"
                            score3 = "-"

                        # Additional checks for alt text only if we haven't already done them
                        if video_alt != "" and score2 == "-":
                            base64data = base64.b64encode(img_screenshot).decode('utf-8')
                            prompt = "You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{}' Is the alt text appropriate? If not, suggest a better version and explain why.".format(
                                video_alt)
                            score2 = llava_34b_API(base64data, prompt)

                        # Combine alt text and long desc if both exist
                        if video_alt != "" and long_desc != "":
                            combined_alt = video_alt + long_desc
                        elif video_alt != "":
                            combined_alt = video_alt
                        else:
                            combined_alt = ""

                        # Check for irrelevant text
                        irr_text_score = "-"
                        if combined_alt:
                            base64data = base64.b64encode(img_screenshot).decode('utf-8')
                            prompt = "'{}' Check if the alt text contains any extra or irrelevant descriptions that are not present in the image and evaluate its correctness based on the following: Start with 100%. For every instance of extra or irrelevant text, deduct 25% from the score. If no extra or irrelevant text is found, give a score of 100%.".format(
                                combined_alt)
                            irr_text_score = llava_34b_API(base64data, prompt)

                        # Check for irrelevant labels
                        irr_text_score2 = "-"
                        if combined_alt:
                            base64data = base64.b64encode(img_screenshot).decode('utf-8')
                            prompt = "'{}' Compare the alt text provided with the given image to ensure it correctly matches the labels, text, and dimensions shown in the image. Follow these steps: Identify all labels, text, and dimensions present in the image. Compare each label, text, and dimension in the alt text against those identified in the image. Highlight any text or dimensions in the alt text that are not present in the image as irrelevant or extra. Highlight any text or dimensions present in the image but missing from the alt text as missing information. If the alt text contains any irrelevant or extra information that is not visible in the image, mark it explicitly as incorrect. If the alt text omits key details visible in the image, mention them as missing details.".format(
                                combined_alt)
                            irr_text_score2 = llava_34b_API(base64data, prompt)

                        # Check for color references
                        irr_text_score3 = "-"
                        base64data = base64.b64encode(img_screenshot).decode('utf-8')
                        prompt = "Does this image contain colourful content. Give answer in Yes or No Only"
                        irr_text_score3 = llava_34b_API(base64data, prompt)

                        try:
                            if "yes" in irr_text_score3.lower():
                                colors = detect_named_colors(combined_alt)
                                if len(colors) > 0:
                                    irr_text_score3 = "Pass"
                                else:
                                    irr_text_score3 = "Fail"
                            elif "no" in irr_text_score3.lower():
                                colors = detect_named_colors(combined_alt)
                                if len(colors) > 0:
                                    irr_text_score3 = "Fail"
                                else:
                                    irr_text_score3 = "Pass"
                        except:
                            irr_text_score3 = "Pass"

                        # Store all extracted information
                        video_urls[video_url] = (current_section_heading, video_alt, score, long_desc, score2, score3,
                                                 irr_text_score, irr_text_score2, irr_text_score3)  # img_screenshot)

                except Exception as e:
                    # print(f"Error processing image at depth {depth}: {e}")
                    continue
            

            for img in bare_imgs:
                try:
                    parent_tag = img.find_element(By.XPATH, "./../..").tag_name.lower()
                    if parent_tag == "figure":
                        continue  # skip images already handled in <figure>
                except:
                    pass

                driver.execute_script("arguments[0].scrollIntoView();", img)
                time.sleep(1)

                video_url = img.get_attribute("src")
                if not video_url:
                    continue

                # Prevent duplicates
                image_name = os.path.basename(video_url)
                if image_name in image_names:
                    continue
                image_names.append(image_name)

                # Download image
                cookies = driver.get_cookies()
                cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}
                headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
                response = requests.get(video_url, headers=headers, cookies=cookies_dict)
                if response.status_code != 200:
                    continue
                img_screenshot = response.content

                # Extract alt text
                video_alt = img.get_attribute("alt") or ""

                # Extract long description if aria-describedby exists
                long_desc = "-"
                aria_desc_id = img.get_attribute("aria-describedby")
                if aria_desc_id:
                    try:
                        desc_element = driver.find_element(By.ID, aria_desc_id)
                        long_desc = desc_element.text.strip()
                    except:
                        pass

                # Combine alt + longdesc
                combined_alt = video_alt + " " + long_desc if long_desc != "-" else video_alt

                # (Optional: Reuse your llava checks here — minimal version below)
                score2, score3, irr_text_score, irr_text_score2, irr_text_score3 = "-", "-", "-", "-", "Pass"

                # Store results
                video_urls[video_url] = (
                    current_section_heading,
                    video_alt,
                    "-",  # score placeholder
                    long_desc,
                    score2,
                    score3,
                    irr_text_score,
                    irr_text_score2,
                    irr_text_score3,
                )
            # Now process nested iframes recursively before switching back
            video_urls = process_iframe_recursively(driver, video_urls, image_names, current_section_heading, depth + 1,
                                                    max_depth)

            # Switch back to parent frame/context
            if depth == 0:
                driver.switch_to.default_content()
            else:
                driver.switch_to.parent_frame()

        except Exception as e:
            # print(f"Error processing iframe at depth {depth}: {e}")
            # Return to default content if there's an error
            if depth == 0:
                driver.switch_to.default_content()
            else:
                try:
                    driver.switch_to.parent_frame()
                except:
                    driver.switch_to.default_content()

    return video_urls

def extract_images_from_iframes(driver, video_urls, image_names):
    """
    Entry point for extracting videos from iframes, now using recursive approach
    """
    try:
        # Try to extract section heading at top level first
        try:
            heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
            section_heading = heading_element.text.strip() if heading_element else "-"
        except:
            section_heading = "-"

        # Start recursive processing from the top level
        # iframes = driver.find_elements(By.TAG_NAME, 'iframe')
        video_urls = process_iframe_recursively(driver, video_urls, image_names, section_heading)
        return video_urls
    except Exception as e:
        print(f"Error in extract_videos_from_iframes: {e}")
        return video_urls
    
def extract_images_from_page(driver, video_urls=None, image_names=None):
    """
    Extract images from the main page (non-iframe content) and also inside iframes.
    Reuses the same processing logic as extract_images_from_iframes for consistency.

    Args:
        driver (selenium.webdriver): Active Selenium WebDriver instance.
        video_urls (dict): Existing dictionary to store image metadata.
        image_names (list): List to track processed image filenames.

    Returns:
        dict: Updated video_urls dictionary with extracted image data.
    """
    if video_urls is None:
        video_urls = {}
    if image_names is None:
        image_names = []
    current_section_heading = ""
    images_divs = driver.find_elements(By.TAG_NAME, 'figure')
    depth = "root"
    print(f"Found {len(images_divs)} images in iframe at depth {depth}")

    # Process each image/video
    for j in range(len(images_divs)):
        img_tags = images_divs[j].find_elements(By.TAG_NAME, 'img')
        if not img_tags:
            print(f"[DEBUG] Skipping figure index {j} — no <img> found.")
            continue  # go to next figure
        driver.execute_script("arguments[0].scrollIntoView();", images_divs[j])

        # Wait for a few seconds to let the page load completely
        time.sleep(1)
        try:
            try:
                img = images_divs[j].find_element(By.TAG_NAME, 'img')
            except:
                # print("img not found ",j)
                element_html = images_divs[j].get_attribute('outerHTML')

                # Parse the HTML with BeautifulSoup
                soup = BeautifulSoup(element_html, 'html.parser')

                # Now you can work with the element using BeautifulSoup
                # print(soup.prettify())
            video_url = img.get_attribute('src')

            # Extract image using the same logic as before
            cookies = driver.get_cookies()
            cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }

            response = requests.get(video_url, headers=headers, cookies=cookies_dict)

            if response.status_code == 200:
                with open('video_image.jpg', 'wb') as file:
                    file.write(response.content)
                img_screenshot = response.content
            else:
                continue

            # Check for duplicate images
            try:
                image_name = os.path.basename(video_url)
                if image_name in image_names:
                    continue
                else:
                    image_names.append(image_name)
            except:
                pass

            video_alt = img.get_attribute('alt')
            # print(video_alt)
            element_html = images_divs[j].get_attribute('outerHTML')

            # Parse the HTML with BeautifulSoup
            soup = BeautifulSoup(element_html, 'html.parser')

            # Now you can work with the element using BeautifulSoup
            # print(soup.prettify())

            if True:  # video_url not in video_urls:
                score = "-"
                iframe_context = None
                # Process long description
                try:
                    long_desc_found = None
                    link = None
                    if long_desc_found is None:
                        # print("Searching for long description")
                        # long_desc_found = get_long_description_from_siblings_bs4(images_divs[j], driver)
                        long_desc_found = get_long_description_from_siblings_bs4_fixed(
                            images_divs[j], driver, iframe_context
                        )
                        # driver.switch_to.frame(iframe)
                        print("got sibling2", long_desc_found)
                    if long_desc_found is None:
                        try:
                            print("entered fining sibling")
                            long_desc_found = get_long_description_from_siblings(driver, images_divs[j])
                            print("finding siblings ****", long_desc_found)
                        except Exception as e:
                            print(f"Failed to find sibling long description: {str(e)}")
                            pass
                    if long_desc_found is None: long_desc_found = get_long_description(images_divs[j])
                    # print("found *******", long_desc_found)
                    if long_desc_found is None:
                        try:
                            # Look for the figure container first
                            figure_container = images_divs[j]
                            # Then find the long description div within that figure
                            long_desc_div = find_long_description(figure_container)

                            # Get the text content
                            long_desc_found = long_desc_div.text

                            # If that doesn't have content, try getting all paragraph elements within it
                            if not long_desc_found or long_desc_found.strip() == "":
                                p_elements = long_desc_div.find_elements(By.TAG_NAME, "p")
                                long_desc_found = " ".join([p.text for p in p_elements if p.text.strip()])

                        except Exception as e:
                            # Optionally log the exception
                            # print(f"Failed to find style-based long description: {str(e)}")
                            pass

                    # Try to find longdesc in sibling paragraph
                    if long_desc_found is None:
                        try:
                            sibling_p = images_divs[j].find_element(By.XPATH, 'following-sibling::p[1]')
                            a_tag = sibling_p.find_element(By.XPATH, './/a[contains(@class, "longdesc")]')
                            link = a_tag.get_attribute('href')

                            response = requests.get(link, cookies=cookies_dict)

                            if response.status_code == 200:
                                soup = BeautifulSoup(response.text, 'html.parser')
                                body_text = soup.body.get_text(separator='\n', strip=True)
                                long_desc_found = body_text
                        except:
                            try:
                                longdesc_content = images_divs[j].find_element(By.XPATH, "./../..")
                                longdesc_content = longdesc_content.find_element(By.XPATH,
                                                                                    ".//div[@class='pearson-component longdesccontent']")
                                ld = longdesc_content.get_attribute("outerHTML")
                                soup = BeautifulSoup(ld, "html.parser")
                                long_desc_found = soup.get_text(separator=" ")
                            except:
                                pass

                    score2 = "-"
                    if long_desc_found is None:
                        try:
                            long_desc = images_divs[j].find_element(By.CLASS_NAME, "longdesccontent")
                            long_desc = str(long_desc.get_attribute('innerHTML'))
                        except:
                            long_desc = "-"
                    else:
                        print("----- ld found ------")
                        long_desc = long_desc_found
                        print(long_desc)

                    # Process the image with LLaVA API
                    if long_desc != "":
                        base64data = base64.b64encode(img_screenshot).decode('utf-8')
                        prompt = "You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{}' Is the alt text appropriate? If not, suggest a better version and explain why.".format(
                            video_alt + long_desc)
                        score2 = llava_34b_API(base64data, prompt)

                        prompt = "Analyze the given image and determine whether it is decorative or study-related. Respond 'No' for images such as portraits, icons, logos, and landscapes that do not convey technical or instructional content. Respond 'Yes' for images like engineering drawings, graphs, tables, shapes, and flowcharts, which contain structured or technical information relevant for learning or analysis. Provide only 'Yes' or 'No' in your response, without any additional content."
                        score3 = llava_34b_API(base64data, prompt)
                    else:
                        base64data = base64.b64encode(img_screenshot).decode('utf-8')
                        prompt = "You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{}' Is the alt text appropriate? If not, suggest a better version and explain why.".format(
                            video_alt)
                        score2 = llava_34b_API(base64data, prompt)

                        prompt = "Analyze the given image and determine whether it is decorative or study-related. Respond 'No' for images such as portraits, icons, logos, and landscapes that do not convey technical or instructional content. Respond 'Yes' for images like engineering drawings, graphs, tables, shapes, and flowcharts, which contain structured or technical information relevant for learning or analysis. Provide only 'Yes' or 'No' in your response, without any additional content."
                        score3 = llava_34b_API(base64data, prompt)

                except Exception as e:
                    print("Got error ", e)
                    long_desc = "-"
                    score2 = "-"
                    score3 = "-"

                # Additional checks for alt text only if we haven't already done them
                if video_alt != "" and score2 == "-":
                    base64data = base64.b64encode(img_screenshot).decode('utf-8')
                    prompt = "You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{}' Is the alt text appropriate? If not, suggest a better version and explain why.".format(
                        video_alt)
                    score2 = llava_34b_API(base64data, prompt)

                # Combine alt text and long desc if both exist
                if video_alt != "" and long_desc != "":
                    combined_alt = video_alt + long_desc
                elif video_alt != "":
                    combined_alt = video_alt
                else:
                    combined_alt = ""

                # Check for irrelevant text
                irr_text_score = "-"
                if combined_alt:
                    base64data = base64.b64encode(img_screenshot).decode('utf-8')
                    prompt = "'{}' Check if the alt text contains any extra or irrelevant descriptions that are not present in the image and evaluate its correctness based on the following: Start with 100%. For every instance of extra or irrelevant text, deduct 25% from the score. If no extra or irrelevant text is found, give a score of 100%.".format(
                        combined_alt)
                    irr_text_score = llava_34b_API(base64data, prompt)

                # Check for irrelevant labels
                irr_text_score2 = "-"
                if combined_alt:
                    base64data = base64.b64encode(img_screenshot).decode('utf-8')
                    prompt = "'{}' Compare the alt text provided with the given image to ensure it correctly matches the labels, text, and dimensions shown in the image. Follow these steps: Identify all labels, text, and dimensions present in the image. Compare each label, text, and dimension in the alt text against those identified in the image. Highlight any text or dimensions in the alt text that are not present in the image as irrelevant or extra. Highlight any text or dimensions present in the image but missing from the alt text as missing information. If the alt text contains any irrelevant or extra information that is not visible in the image, mark it explicitly as incorrect. If the alt text omits key details visible in the image, mention them as missing details.".format(
                        combined_alt)
                    irr_text_score2 = llava_34b_API(base64data, prompt)

                # Check for color references
                irr_text_score3 = "-"
                base64data = base64.b64encode(img_screenshot).decode('utf-8')
                prompt = "Does this image contain colourful content. Give answer in Yes or No Only"
                irr_text_score3 = llava_34b_API(base64data, prompt)

                try:
                    if "yes" in irr_text_score3.lower():
                        colors = detect_named_colors(combined_alt)
                        if len(colors) > 0:
                            irr_text_score3 = "Pass"
                        else:
                            irr_text_score3 = "Fail"
                    elif "no" in irr_text_score3.lower():
                        colors = detect_named_colors(combined_alt)
                        if len(colors) > 0:
                            irr_text_score3 = "Fail"
                        else:
                            irr_text_score3 = "Pass"
                except:
                    irr_text_score3 = "Pass"

                # Store all extracted information
                video_urls[video_url] = (current_section_heading, video_alt, score, long_desc, score2, score3,
                                            irr_text_score, irr_text_score2, irr_text_score3)  # img_screenshot)

        except Exception as e:
            # print(f"Error processing image at depth {depth}: {e}")
            continue
    
    bare_imgs = driver.find_elements(By.TAG_NAME, 'img')
    print(f"Found {len(bare_imgs)} bare <img> tags at depth {depth}")

    for img in bare_imgs:
        try:
            parent_tag = img.find_element(By.XPATH, "./../..").tag_name.lower()
            if parent_tag == "figure":
                continue  # skip images already handled in <figure>
        except:
            pass

        driver.execute_script("arguments[0].scrollIntoView();", img)
        time.sleep(1)

        video_url = img.get_attribute("src")
        if not video_url:
            continue

        # Prevent duplicates
        image_name = os.path.basename(video_url)
        if image_name in image_names:
            continue
        image_names.append(image_name)

        # Download image
        cookies = driver.get_cookies()
        cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        response = requests.get(video_url, headers=headers, cookies=cookies_dict)
        if response.status_code != 200:
            continue
        img_screenshot = response.content

        # Extract alt text
        video_alt = img.get_attribute("alt") or ""

        # Extract long description if aria-describedby exists
        long_desc = "-"
        aria_desc_id = img.get_attribute("aria-describedby")
        if aria_desc_id:
            try:
                desc_element = driver.find_element(By.ID, aria_desc_id)
                long_desc = desc_element.text.strip()
            except:
                pass

        # Combine alt + longdesc
        combined_alt = video_alt + " " + long_desc if long_desc != "-" else video_alt

        # (Optional: Reuse your llava checks here — minimal version below)
        score2, score3, irr_text_score, irr_text_score2, irr_text_score3 = "-", "-", "-", "-", "Pass"

        # Store results
        video_urls[video_url] = (
            current_section_heading,
            video_alt,
            "-",  # score placeholder
            long_desc,
            score2,
            score3,
            irr_text_score,
            irr_text_score2,
            irr_text_score3,
        )



def process_images_in_page(driver, image_names = []):
    """
    Extracts image URLs from the current page, including those within iframes, using Selenium WebDriver.

    This function performs the following steps:
    - Waits briefly to allow the page to load.
    - Attempts to extract a section heading (if present).
    - Searches for heading elements (h1, h2, or h3) on the main page.
    - If no heading is found, iterates through iframes to locate the first <h1> heading.
    - Calls `extract_images_from_iframes()` to gather all image URLs and their metadata.

    Args:
        driver (selenium.webdriver): The active Selenium WebDriver instance for the current page.

    Returns:
        dict: A dictionary mapping image names to their extracted URLs.
    """
    time.sleep(2)
    image_urls = {}
    fail_count = 0
    
    firstHeadingInPageFlag = False
    try:
        try:
            title_element = driver.find_element(By.CSS_SELECTOR, 'div.vega-reader-header')
            sectionHeadingTitle = title_element.find_element(By.CSS_SELECTOR, 'h6').text
        except:
            sectionHeadingTitle = ""
        try:
            firstHeadingInPage = driver.find_element(By.CSS_SELECTOR, 'h1.heading1NummerEins')
        except:
            try:
                firstHeadingInPage = driver.find_element(By.CSS_SELECTOR, 'h2.heading2NummerEins')
            except:
                try:
                    firstHeadingInPage = driver.find_element(By.CSS_SELECTOR, 'h3.heading3NummerEins')
                except:
                    firstHeadingInPage = None

        if firstHeadingInPage is None:
            # print("came into 1")
            iframes = driver.find_elements(By.TAG_NAME, 'iframe')

            # Loop through each iframe
            for iframe in iframes:
                # print("came into 2")
                driver.switch_to.frame(iframe)  # Switch to the iframe
                try:
                    # Try to find the first <h1> element
                    firstHeadingInPage = driver.find_element(By.TAG_NAME, "h1")
                    firstHeadingInPageText2 = firstHeadingInPage.text
                    firstHeadingInPageFlag = True
                    # print("found h1")
                    break  # Break the loop if found
                except:
                    pass  # If not found, continue to the next iframe
                finally:
                    driver.switch_to.default_content()  # Switch back to the main document

            # Switch back to default content after the loop
            # driver.switch_to.default_content()

            # Output the result

        # print("url", driver.current_url)
        image_urls = extract_images_from_iframes(driver, image_urls, image_names)
        image_urls += extract_images_from_page(driver, image_urls, image_names)
        # print(video_urls)

        time.sleep(0.25)


    except Exception as e:
        # print(f"An error occurred during scraping: {e}")
        fail_count += 1
        if fail_count == 5:
            print("Error in process_images_in_page")

    return image_urls, image_names



def process_videos_in_page(driver):
    """
        Extracts video URLs from the current page, including content inside iframes, using Selenium WebDriver.

        The function performs the following steps:
        - Waits for the page to load.
        - Attempts to determine the current page number from a known input field or div.
        - Tries to extract a section heading and the first heading element on the page (h1, h2, or h3).
        - If no heading is found on the main page, it searches inside iframes for a heading element.
        - Calls `extract_videos_from_iframes()` to gather all video URLs and their associated metadata.
        - Handles basic exceptions and prints debug logs for progress tracking.

        Args:
            driver (selenium.webdriver): The active Selenium WebDriver instance pointing to the page to process.

        Returns:
            dict: A dictionary containing the extracted video URLs keyed by descriptive names or IDs.
    """
    time.sleep(2)
    fail_count = 0
    image_names = []
    video_urls = {}
    firstHeadingInPageFlag = False
    try:
        try:
            
            page_number = "-"
            try:
                page_input_element = driver.find_element(By.XPATH, page_form_xpath)
                page_number = str(page_input_element.get_attribute("value"))
            except:
                try:
                    page_form_xpath = r"/html/body/div[1]/div[2]/div[4]/div[2]/span/div[1]/span/div/div/input"
                    page_input_element = driver.find_element(By.XPATH, page_form_xpath)
                    page_number = str(page_input_element.get_attribute("value"))
                except:
                    pass
            if page_number == "-":
                page_number_div = driver.find_element(By.XPATH, "//div[@class='pageNumberBlock container']")
                page_number = str(page_number_div.text)
        except Exception as e:
            print(f"An error occurred in {e}")
            page_number = "-"

        try:
            title_element = driver.find_element(By.CSS_SELECTOR, 'div.vega-reader-header')
            sectionHeadingTitle = title_element.find_element(By.CSS_SELECTOR, 'h6').text
        except:
            sectionHeadingTitle = ""
        try:
            firstHeadingInPage = driver.find_element(By.CSS_SELECTOR, 'h1.heading1NummerEins')
        except:
            try:
                firstHeadingInPage = driver.find_element(By.CSS_SELECTOR, 'h2.heading2NummerEins')
            except:
                try:
                    firstHeadingInPage = driver.find_element(By.CSS_SELECTOR, 'h3.heading3NummerEins')
                except:
                    firstHeadingInPage = None

        if firstHeadingInPage is None:
            print("came into 1")
            iframes = driver.find_elements(By.TAG_NAME, 'iframe')

            # Loop through each iframe
            for iframe in iframes:
                print("came into 2")
                driver.switch_to.frame(iframe)  # Switch to the iframe
                try:
                    # Try to find the first <h1> element
                    firstHeadingInPage = driver.find_element(By.TAG_NAME, "h1")
                    firstHeadingInPageText2 = firstHeadingInPage.text
                    firstHeadingInPageFlag = True
                    print("found h1")
                    break  # Break the loop if found
                except:
                    pass  # If not found, continue to the next iframe
                finally:
                    driver.switch_to.default_content()  # Switch back to the main document

        print("url", driver.current_url)
        current_url = str(driver.current_url)
        video_urls = extract_videos_from_iframes(driver, video_urls, image_names)
        print(video_urls)

        time.sleep(0.25)

    except Exception as e:
        # print(f"An error occurred during scraping: {e}")
        fail_count += 1
        if fail_count == 5:
            print("Error in process_videos_in_page")

    return video_urls

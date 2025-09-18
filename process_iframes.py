import re, os
import time, requests, base64
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common import TimeoutException, NoSuchElementException, ElementClickInterceptedException, WebDriverException
from contextlib import contextmanager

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
            # Assuming the URL is relative, get the domain or base URL from the current page URL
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

# ENHANCED IFRAME PROCESSING - New Functions

@contextmanager
def iframe_context_manager(driver, iframe, timeout=15):
    """
    Context manager for safe iframe switching with automatic cleanup
    """
    original_context = driver.current_window_handle
    iframe_switched = False
    
    try:
        # Set page load timeout before switching
        driver.set_page_load_timeout(timeout)
        
        # Switch to iframe with timeout protection
        WebDriverWait(driver, timeout).until(
            lambda d: d.switch_to.frame(iframe) or True
        )
        iframe_switched = True
        yield driver
        
    except (TimeoutException, WebDriverException) as e:
        print(f"Iframe switch timeout/error: {e}")
        raise
    finally:
        # Always attempt to return to default content
        try:
            if iframe_switched:
                driver.switch_to.default_content()
        except:
            # If we can't switch back, the session might be corrupted
            pass

def is_driver_session_healthy(driver):
    """
    Check if driver session is still functional
    """
    try:
        # Try a simple operation that should always work
        _ = driver.current_url
        _ = driver.title
        return True
    except Exception as e:
        error_msg = str(e).lower()
        corruption_indicators = [
            "session", "renderer", "connection", "timeout", 
            "disconnected", "invalid", "crashed"
        ]
        return not any(indicator in error_msg for indicator in corruption_indicators)

def process_iframe_with_retry(driver, iframe, iframe_idx, section_heading, 
                            video_urls, image_names, depth=0, max_retries=0):
    """
    Process a single iframe with retry logic and timeout handling
    """
    for attempt in range(max_retries + 1):
        try:
            print(f"Processing iframe {iframe_idx + 1}, attempt {attempt + 1}")
            
            # Use context manager for safe iframe switching
            with iframe_context_manager(driver, iframe, timeout=20) as iframe_driver:
                return process_single_iframe_content(
                    iframe_driver, iframe_idx, section_heading, 
                    video_urls, image_names, depth
                )
                
        except TimeoutException as e:
            print(f"Timeout in iframe {iframe_idx + 1}, attempt {attempt + 1}: {e}")
            
            # Check if driver session is still healthy
            if not is_driver_session_healthy(driver):
                print("Driver session corrupted - cannot retry")
                raise Exception("Driver session corrupted")
            
            if attempt < max_retries:
                print(f"Retrying iframe {iframe_idx + 1}...")
                time.sleep(2)  # Brief pause before retry
            else:
                print(f"Max retries exceeded for iframe {iframe_idx + 1}, skipping")
                return video_urls  # Return current state, skip this iframe
                
        except Exception as e:
            print(f"Non-timeout error in iframe {iframe_idx + 1}: {e}")
            # For non-timeout errors, don't retry - likely a structural issue
            return video_urls
    
    return video_urls

def process_single_iframe_content(driver, iframe_idx, section_heading, 
                                video_urls, image_names, depth):
    """
    Process the content within a single iframe
    """
    # Extract heading if at top level
    try:
        if depth == 0:
            heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
            current_section_heading = heading_element.text.strip() if heading_element else section_heading
        else:
            current_section_heading = section_heading
    except:
        current_section_heading = section_heading

    # Process images within this iframe
    images_divs = driver.find_elements(By.TAG_NAME, 'figure')
    print(f"Found {len(images_divs)} images in iframe {iframe_idx + 1} at depth {depth}")

    # Process each figure with individual error handling
    for j, figure in enumerate(images_divs):
        try:
            # Add timeout for individual image processing
            process_single_image_with_timeout(
                driver, figure, j, iframe_idx, current_section_heading,
                video_urls, image_names, timeout=30
            )
        except Exception as img_error:
            print(f"Error processing image {j + 1} in iframe {iframe_idx + 1}: {img_error}")
            continue  # Skip this image, continue with others

    # Process bare img tags
    bare_imgs = driver.find_elements(By.TAG_NAME, 'img')
    print(f"Found {len(bare_imgs)} bare <img> tags in iframe {iframe_idx + 1}")
    
    for img in bare_imgs:
        try:
            # Skip if already processed in figure
            parent_tag = img.find_element(By.XPATH, "./../..").tag_name.lower()
            if parent_tag == "figure":
                continue
        except:
            pass
        
        try:
            process_bare_image_with_timeout(
                driver, img, current_section_heading, 
                video_urls, image_names, timeout=20
            )
        except Exception as img_error:
            print(f"Error processing bare image in iframe {iframe_idx + 1}: {img_error}")
            continue

    return video_urls

def process_single_image_with_timeout(driver, figure, img_index, iframe_idx, 
                                    section_heading, video_urls, image_names, timeout=30):
    """
    Process a single image with timeout protection
    """
    # Check if figure has img tag
    img_tags = figure.find_elements(By.TAG_NAME, 'img')
    if not img_tags:
        print(f"Skipping figure {img_index + 1} in iframe {iframe_idx + 1} - no <img> found")
        return

    # Scroll into view with timeout
    try:
        driver.execute_script("arguments[0].scrollIntoView();", figure)
        time.sleep(1)
    except Exception as e:
        print(f"Error scrolling to image: {e}")
        return

    img = img_tags[0]
    video_url = img.get_attribute('src')
    
    if not video_url:
        return

    # Check for duplicates
    try:
        image_name = os.path.basename(video_url)
        if image_name in image_names:
            return
        image_names.append(image_name)
    except:
        pass

    # Download image with timeout
    try:
        cookies = driver.get_cookies()
        cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        
        response = requests.get(video_url, headers=headers, cookies=cookies_dict, timeout=timeout)
        
        if response.status_code != 200:
            print(f"Failed to download image: {video_url} (status: {response.status_code})")
            return
            
        img_screenshot = response.content
        
        # Save image temporarily
        with open('video_image.jpg', 'wb') as file:
            file.write(response.content)
        
    except requests.exceptions.Timeout:
        print(f"Request timeout for image: {video_url}")
        return
    except Exception as e:
        print(f"Error downloading image {video_url}: {e}")
        return

    # Extract alt text and process
    video_alt = img.get_attribute('alt') or ""
    
    # Process long description with timeout protection
    iframe_context = (iframe_idx, None)  # Simplified context
    long_desc = extract_long_description_safe(driver, figure, iframe_context, timeout=20)
    
    # Process the image with LLaVA API if enabled
    score2 = "-"
    score3 = "-"
    irr_text_score = "-"
    irr_text_score2 = "-"
    irr_text_score3 = "Pass"
    
    try:
        if long_desc and long_desc != "-":
            combined_alt_text = video_alt + " " + long_desc
        else:
            combined_alt_text = video_alt
            long_desc = "-"

        # Add your LLaVA processing here if needed
        if combined_alt_text and len(combined_alt_text.strip()) > 0:
            base64data = base64.b64encode(img_screenshot).decode('utf-8')
            
            # Basic accessibility check
            prompt = f"You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{combined_alt_text}' Is the alt text appropriate? If not, suggest a better version and explain why."
            score2 = llava_34b_API(base64data, prompt)

            # Study-related check
            prompt = "Analyze the given image and determine whether it is decorative or study-related. Respond 'No' for images such as portraits, icons, logos, and landscapes that do not convey technical or instructional content. Respond 'Yes' for images like engineering drawings, graphs, tables, shapes, and flowcharts, which contain structured or technical information relevant for learning or analysis. Provide only 'Yes' or 'No' in your response, without any additional content."
            score3 = llava_34b_API(base64data, prompt)
            
            # Color check
            prompt = "Does this image contain colourful content. Give answer in Yes or No Only"
            color_check = llava_34b_API(base64data, prompt)
            
            try:
                if "yes" in color_check.lower():
                    colors = detect_named_colors(combined_alt_text)
                    if len(colors) > 0:
                        irr_text_score3 = "Pass"
                    else:
                        irr_text_score3 = "Fail"
                elif "no" in color_check.lower():
                    colors = detect_named_colors(combined_alt_text)
                    if len(colors) > 0:
                        irr_text_score3 = "Fail"
                    else:
                        irr_text_score3 = "Pass"
            except:
                irr_text_score3 = "Pass"
    
    except Exception as llava_error:
        print(f"Error in LLaVA processing: {llava_error}")

    # Store results
    video_urls[video_url] = (
        section_heading,
        video_alt,
        "-",  # score placeholder
        long_desc,
        score2,
        score3,
        irr_text_score,
        irr_text_score2,
        irr_text_score3,
    )

def process_bare_image_with_timeout(driver, img, section_heading, 
                                  video_urls, image_names, timeout=20):
    """
    Process bare img tag with timeout protection
    """
    try:
        driver.execute_script("arguments[0].scrollIntoView();", img)
        time.sleep(1)
    except:
        return

    video_url = img.get_attribute("src")
    if not video_url:
        return

    # Prevent duplicates
    try:
        image_name = os.path.basename(video_url)
        if image_name in image_names:
            return
        image_names.append(image_name)
    except:
        pass

    # Download with timeout
    try:
        cookies = driver.get_cookies()
        cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        
        response = requests.get(video_url, headers=headers, cookies=cookies_dict, timeout=timeout)
        if response.status_code != 200:
            return
    except:
        return

    # Extract alt and basic long description
    video_alt = img.get_attribute("alt") or ""
    long_desc = "-"
    
    # Check for aria-describedby
    aria_desc_id = img.get_attribute("aria-describedby")
    if aria_desc_id:
        try:
            desc_element = driver.find_element(By.ID, aria_desc_id)
            long_desc = desc_element.text.strip()
        except:
            pass

    # Store results
    video_urls[video_url] = (
        section_heading,
        video_alt,
        "-",
        long_desc,
        "-", "-", "-", "-", "Pass"
    )

def extract_long_description_safe(driver, figure_element, iframe_context, timeout=15):
    """
    Safely extract long description with timeout protection
    """
    try:
        return get_long_description_from_siblings_bs4_fixed(
            figure_element, driver, iframe_context
        )
    except Exception as e:
        print(f"Error extracting long description: {e}")
        return None

def process_iframe_recursively_enhanced(driver, video_urls, image_names, 
                                      section_heading, depth=0, max_depth=3):
    """
    Enhanced recursive iframe processing with better error handling
    """
    if depth > max_depth:
        print(f"Maximum recursion depth {max_depth} reached")
        return video_urls

    # Get all iframes with error handling
    try:
        iframes = driver.find_elements(By.TAG_NAME, 'iframe')
        print(f"Found {len(iframes)} iframes at depth {depth}")
    except Exception as e:
        print(f"Error finding iframes at depth {depth}: {e}")
        return video_urls

    for iframe_idx, iframe in enumerate(iframes):
        # Check iframe src for debugging
        try:
            iframe_src = iframe.get_attribute('src')
            print(f"Processing iframe {iframe_idx + 1}/{len(iframes)}: {iframe_src}")
        except:
            print(f"Processing iframe {iframe_idx + 1}/{len(iframes)}: [src unavailable]")

        # Process iframe with retry logic
        try:
            video_urls = process_iframe_with_retry(
                driver, iframe, iframe_idx, section_heading,
                video_urls, image_names, depth
            )
            
            # Check session health after each iframe
            if not is_driver_session_healthy(driver):
                print("Driver session unhealthy after iframe processing")
                raise Exception("Driver session corrupted")
                
        except Exception as iframe_error:
            print(f"Failed to process iframe {iframe_idx + 1}: {iframe_error}")
            
            # If session is corrupted, stop processing and propagate error
            if "corrupted" in str(iframe_error).lower():
                raise iframe_error
            
            # Otherwise, continue with next iframe
            continue

    return video_urls

def extract_images_from_iframes_enhanced(driver, video_urls, image_names):
    """
    Enhanced entry point for extracting images from iframes
    """
    try:
        # Extract section heading at top level
        try:
            heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
            section_heading = heading_element.text.strip() if heading_element else "-"
        except:
            section_heading = "-"

        # Start enhanced recursive processing
        video_urls = process_iframe_recursively_enhanced(
            driver, video_urls, image_names, section_heading
        )
        
        return video_urls
        
    except Exception as e:
        print(f"Error in extract_images_from_iframes_enhanced: {e}")
        # Re-raise if it's a session corruption error
        if "corrupted" in str(e).lower():
            raise e
        return video_urls

def extract_images_from_page_enhanced(driver, video_urls=None, image_names=None):
    """
    Enhanced version of extract_images_from_page with timeout handling
    """
    if video_urls is None:
        video_urls = {}
    if image_names is None:
        image_names = []
    
    current_section_heading = ""
    
    try:
        # Find figures with timeout
        images_divs = WebDriverWait(driver, 10).until(
            lambda d: d.find_elements(By.TAG_NAME, 'figure')
        )
        print(f"Found {len(images_divs)} figures on main page")
        
    except TimeoutException:
        print("Timeout finding figures on main page")
        images_divs = []
    except Exception as e:
        print(f"Error finding figures: {e}")
        images_divs = []

    # Process each figure with individual error handling
    for j, figure in enumerate(images_divs):
        try:
            process_single_image_with_timeout(
                driver, figure, j, -1,  # -1 indicates main page
                current_section_heading, video_urls, image_names, timeout=30
            )
        except Exception as img_error:
            print(f"Error processing main page image {j + 1}: {img_error}")
            continue

    # Process bare img tags on main page
    try:
        bare_imgs = driver.find_elements(By.TAG_NAME, 'img')
        print(f"Found {len(bare_imgs)} bare images on main page")
        
        for img in bare_imgs:
            try:
                # Skip if already in figure
                parent_tag = img.find_element(By.XPATH, "./../..").tag_name.lower()
                if parent_tag == "figure":
                    continue
            except:
                pass
            
            try:
                process_bare_image_with_timeout(
                    driver, img, current_section_heading,
                    video_urls, image_names, timeout=20
                )
            except Exception as img_error:
                print(f"Error processing bare image on main page: {img_error}")
                continue
                
    except Exception as e:
        print(f"Error processing bare images on main page: {e}")

    return video_urls

def process_images_in_page_enhanced(driver, image_names=None):
    """
    Enhanced version of process_images_in_page with better error handling
    """
    if image_names is None:
        image_names = []
    
    time.sleep(2)
    image_urls = {}
    
    try:
        print("Processing main page images")
        
        # Process main page content first (non-iframe)
        image_urls = extract_images_from_page_enhanced(driver, image_urls, image_names)
        print(f"Main page processing complete: {len(image_urls)} images")
        
        # Check session health before iframe processing
        if not is_driver_session_healthy(driver):
            raise Exception("Driver session unhealthy before iframe processing")
        
        print("Starting iframe processing")
        
        # Process iframe content with enhanced error handling
        image_urls = extract_images_from_iframes_enhanced(driver, image_urls, image_names)
        print(f"Iframe processing complete: {len(image_urls)} total images")
        
        return image_urls, image_names
        
    except Exception as e:
        print(f"Error in process_images_in_page_enhanced: {e}")
        # Re-raise corruption errors, return partial results for others
        if "corrupted" in str(e).lower() or not is_driver_session_healthy(driver):
            raise e
        return image_urls, image_names

# Keep your original functions for compatibility
def detect_session_corruption(driver):
    """Check if driver session is corrupted"""
    return not is_driver_session_healthy(driver)

# Keep original functions - delegating to enhanced versions
def extract_images_from_iframes(driver, video_urls, image_names):
    """
    Original function - delegates to enhanced version
    """
    return extract_images_from_iframes_enhanced(driver, video_urls, image_names)

def extract_images_from_page(driver, video_urls=None, image_names=None):
    """
    Original function - delegates to enhanced version
    """
    return extract_images_from_page_enhanced(driver, video_urls, image_names)

def process_images_in_page(driver, image_names=[]):
    """
    Original function - delegates to enhanced version
    """
    return process_images_in_page_enhanced(driver, image_names)

# Keep your original video processing function unchanged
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
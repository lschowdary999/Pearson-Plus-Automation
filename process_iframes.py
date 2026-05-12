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
from skip_logger import get_skip_logger

def get_paragraph_from_url(driver, url):
    """
    Opens a URL in a new browser tab using Selenium WebDriver and extracts all text from the page body.
    """
    driver.execute_script("window.open(arguments[0], '_blank');", url)
    driver.switch_to.window(driver.window_handles[-1])
    time.sleep(2)

    try:
        p_text = driver.find_element(By.TAG_NAME, "body").text
        driver.close()
        driver.switch_to.window(driver.window_handles[0])
        return driver, p_text
    except Exception as e:
        driver.close()
        driver.switch_to.window(driver.window_handles[0])
        return driver, ""

def get_paragraph_from_url_with_context(driver, url, iframe_context=None):
    """
    Opens a URL in a new browser tab and extracts text, while preserving iframe context.
    """
    current_window = driver.current_window_handle
    
    # Store current iframe context info
    current_iframe_index = None
    current_iframe_element = None
    if iframe_context is not None:
        current_iframe_index, current_iframe_element = iframe_context
    
    driver.execute_script("window.open(arguments[0], '_blank');", url)
    driver.switch_to.window(driver.window_handles[-1])
    time.sleep(2)

    try:
        p_text = driver.find_element(By.TAG_NAME, "body").text
        driver.close()
        driver.switch_to.window(current_window)
        
        # Restore iframe context if it was provided
        if iframe_context is not None and current_iframe_element is not None:
            try:
                driver.switch_to.frame(current_iframe_element)
                print(f"[DEBUG] Successfully restored iframe context for index {current_iframe_index}")
            except Exception as e:
                print(f"[DEBUG] Failed to restore iframe context: {e}")
                # Try to find iframe by index as fallback
                try:
                    iframes = driver.find_elements(By.TAG_NAME, 'iframe')
                    if current_iframe_index < len(iframes):
                        driver.switch_to.frame(iframes[current_iframe_index])
                        print(f"[DEBUG] Restored iframe context using index fallback")
                except:
                    print(f"[DEBUG] All iframe restoration attempts failed")
        
        return driver, p_text

    except Exception as e:
        driver.close()
        driver.switch_to.window(current_window)
        
        # Restore iframe context on error too
        if iframe_context is not None and current_iframe_element is not None:
            try:
                driver.switch_to.frame(current_iframe_element)
            except:
                try:
                    iframes = driver.find_elements(By.TAG_NAME, 'iframe')
                    if current_iframe_index < len(iframes):
                        driver.switch_to.frame(iframes[current_iframe_index])
                except:
                    pass
                
        return driver, ""

def construct_dynamic_baseurl(driver, full_text_url):
    """
    Constructs a dynamic base URL from a relative or absolute href in the longdesc link.
    """
    try:
        print(f"[DEBUG] Constructing URL from: {full_text_url}")
        
        if full_text_url.startswith('/'):
            domain = driver.current_url.split("/")[2]
            baseurl = f"https://{domain}{full_text_url}"
        else:
            baseurl = full_text_url
        
        print(f"[DEBUG] Final constructed URL: {baseurl}")
        return baseurl
    except Exception as e:
        print(f"Error constructing dynamic base URL from {full_text_url}: {str(e)}")
        return full_text_url

def get_long_description_from_siblings_bs4(figure_element, driver):
    """
    Extract long description text from sibling elements of the figure using BeautifulSoup.
    """
    try:
        parent_html = figure_element.find_element(By.XPATH, '../..').get_attribute('outerHTML')
        soup = BeautifulSoup(parent_html, 'html.parser')

        figure_soup = soup.find('figure', id=figure_element.get_attribute('id'))

        image = figure_soup.find('img')
        if image:
            try:
                desc_id = image.get("aria-describedby")
                if not desc_id:
                    return None
                print(parent_html)
            except AttributeError:
                return None

            if desc_id:
                longdesc_div = soup.find('div', id=desc_id)
                print(longdesc_div)
                if longdesc_div:
                    link = longdesc_div.find('a')
                    print(link)
                    if link:
                        full_text_url = link.get('href')
                        if full_text_url:
                            baseurl = construct_dynamic_baseurl(driver, full_text_url)
                            driver, longdesc_text = get_paragraph_from_url(driver, baseurl)
                            return longdesc_text

        return None
    except Exception as e:
        print(f"BS4 extraction error: {str(e)}")

    return None

def get_long_description_from_siblings_bs4_fixed(figure_element, driver, iframe_context=None, debug=True):
    """
    Extract long description text with proper iframe context management.
    Enhanced version with better error handling and fallbacks.
    """
    try:
        print(f"[DEBUG] Starting long description extraction for figure: {figure_element.get_attribute('id')}")
        
        # Try to get a container that might hold both figure and longdesc
        container_elem = None
        try:
            container_elem = figure_element.find_element(By.XPATH, 'ancestor::*[contains(@class, "ls_figureset")]')
            if debug:
                print("[DEBUG] Found ls_figureset container")
        except:
            try:
                container_elem = figure_element.find_element(By.XPATH, 'ancestor::section')
                if debug:
                    print("[DEBUG] Found section container")
            except:
                if debug:
                    print("[DEBUG] No specific container found, using page source")

        # Get HTML to parse
        if container_elem:
            container_html = container_elem.get_attribute('outerHTML')
        else:
            container_html = driver.page_source

        soup = BeautifulSoup(container_html, 'html.parser')
        figure_soup = None

        # Try to identify the correct figure
        figure_id = figure_element.get_attribute('id')
        if figure_id:
            figure_soup = soup.find('figure', id=figure_id)
            if debug:
                print(f"[DEBUG] ID match: {figure_id} -> {'Found' if figure_soup else 'Not found'}")

        # Try matching by image src if ID didn't work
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

        # Try matching by alt text
        if not figure_soup:
            try:
                img_alt = figure_element.find_element(By.TAG_NAME, 'img').get_attribute('alt')
                if img_alt:
                    img_tag = soup.find('img', alt=lambda a: a and a.strip() == img_alt.strip())
                    if img_tag:
                        figure_soup = img_tag.find_parent('figure')
                    if debug:
                        print(f"[DEBUG] ALT match: '{img_alt}' -> {'Found' if figure_soup else 'Not found'}")
            except Exception as e:
                if debug:
                    print(f"[DEBUG] ALT match error: {e}")

        # Last resort: just find first img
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

        # Get aria-describedby
        image = figure_soup if figure_soup.name == 'img' else figure_soup.find('img')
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

        # Find the <div> with that ID
        longdesc_div = soup.find('div', id=desc_id)
        if not longdesc_div:
            if debug:
                print("[DEBUG] Not found in container, searching full page.")
            page_soup = BeautifulSoup(driver.page_source, 'html.parser')
            longdesc_div = page_soup.find('div', id=desc_id)

        if not longdesc_div:
            # Try Pearson-specific URL pattern as fallback
            if debug:
                print(f"[DEBUG] No <div id='{desc_id}'> found. Trying Pearson URL pattern.")
            try:
                desc_id_clean = desc_id.replace("longdesc_", "")
                baseurl = f"https://plus.pearson.com/eps/pearson-reader/api/item/36e981a4-08d1-4866-a63b-d465277130f2/1/file/young-upwmp-15e-etext_eText_v5/OPS/longalt/{desc_id_clean}.xhtml#longdescid"
                driver, longdesc_text = get_paragraph_from_url_with_context(driver, baseurl, iframe_context)
                if longdesc_text and longdesc_text.strip():
                    if debug:
                        print("[DEBUG] Pearson URL pattern successful")
                    return longdesc_text
            except Exception as e:
                if debug:
                    print(f"[DEBUG] Pearson URL pattern failed: {e}")
            return None

        # Extract <a> and follow
        link = longdesc_div.find('a')
        if not link:
            # Maybe the description is directly in the div
            div_text = longdesc_div.get_text(strip=True)
            if div_text and len(div_text) > 10:
                if debug:
                    print("[DEBUG] Found text directly in longdesc div.")
                return div_text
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

        # Fetch description text
        baseurl = construct_dynamic_baseurl(driver, full_text_url)
        driver, longdesc_text = get_paragraph_from_url_with_context(driver, baseurl, iframe_context)
        if debug:
            print("[DEBUG] Long description fetched:" if longdesc_text else "[DEBUG] Long description empty.")
            if longdesc_text:
                print(f"[DEBUG] First 100 chars: {longdesc_text[:100]}...")
        return longdesc_text

    except Exception as e:
        print(f"BS4 extraction error in fixed version: {str(e)}")
        return None

def get_longdesc_ele(driver, selectors):
    """
    Attempts to locate a <div> element containing one of the specified class name substrings using CSS selectors.
    """
    longdesc_element = None
    for class_name in selectors:
        try:
            longdesc_element = driver.find_element(By.CSS_SELECTOR, f"div[class='{class_name}']")
            if longdesc_element:
                break
        except Exception as e:
            continue

    if longdesc_element:
        print("Element found!")
        return longdesc_element
    else:
        print("Element not found.")

def get_long_description_from_siblings(driver, figure_element):
    """
    Extract long description text from sibling elements of the figure
    """
    try:
        img = figure_element.find_element(By.TAG_NAME, "img")
        aria_desc = img.get_attribute("aria-describedby")
        print("aria desc:",aria_desc)
    except:
        print("aria desc error not found in figure")

    try:
        parent = figure_element.find_element(By.XPATH, "./..")
        longdesc_element = get_longdesc_ele(parent, long_desc_class)
        longdesc_element = longdesc_element.get_attribute('outerHTML')
        print("found_long")
        soup = BeautifulSoup(longdesc_element, 'html.parser')
        longdesc_element = soup.get_text(separator='\n')
        if longdesc_element:
            return longdesc_element
    except:
        print("failed try 1")
        try:
            parent = figure_element.find_element(By.XPATH, "./../..")
            longdesc_element = get_longdesc_ele(parent, long_desc_class)
            longdesc_element = longdesc_element.get_attribute('outerHTML')
            print("found_long")
            soup = BeautifulSoup(longdesc_element, 'html.parser')
            longdesc_element = soup.get_text(separator='\n')
            if longdesc_element:
                return longdesc_element
        except:
            print("failed try 2")

    try:
        longdesc_element = figure_element.find_element(By.XPATH,
                                                       "following::div[contains(@class, 'longdesccontent')][1]")
        if longdesc_element:
            return longdesc_element.text.strip()
    except:
        print("failed try 3")

    return None

def get_long_description(figure_element):
    """
    Extract only the long description text from a Selenium figure element
    """
    figure_html = figure_element.get_attribute('outerHTML')
    soup = BeautifulSoup(figure_html, 'html.parser')

    long_desc_div = None
    long_desc_div = soup.find('div', class_='Long-desc-content')

    if not long_desc_div:
        long_desc_div = soup.find('div', class_=lambda c: c and 'StyleLongDescription' in c)

    if long_desc_div:
        paragraphs = long_desc_div.find_all('p')
        if paragraphs:
            return '\n\n'.join(p.get_text(strip=True) for p in paragraphs)
        else:
            return long_desc_div.get_text(strip=True)

    return ""

def find_long_description(figure):
    """Find the long description element using multiple strategies"""
    selectors = [
        "div.Long-desc-content",
        "div[class*='Long-desc-content']",
        "div[class*='StyleLongDescription']",
        "div[class*='longdesc']",
        "div[class*='long'][class*='desc']",
    ]

    for selector in selectors:
        try:
            element = figure.find_element(By.CSS_SELECTOR, selector)
            if element:
                return element
        except:
            continue

    try:
        divs = figure.find_elements(By.XPATH, "./div")
        for div in divs:
            text = div.text.strip()
            if len(text) > 50:
                return div
    except:
        pass

    return None

def image_url_to_base64(url):
    response = requests.get(url)
    return base64.b64encode(response.content).decode('utf-8')

def detect_named_colors(text):
    """
    Detect named colors in text for accessibility checks
    """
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

    modifiers = ["light", "dark", "pale", "deep", "bright", "soft", "vivid", "dull"]
    color_pattern = r"\b(?:{})?\s*({})\b".format("|".join(modifiers), "|".join(color_names))
    matches = re.findall(color_pattern, text, re.IGNORECASE)
    return list(set(matches))

def process_single_image_with_long_desc(driver, figure, img_index, iframe_idx, section_heading, 
                                       video_urls, image_names, iframe_context=None):
    """
    Process a single image with comprehensive long description extraction
    """
    try:
        # Check if figure has img tag
        img_tags = figure.find_elements(By.TAG_NAME, 'img')
        if not img_tags:
            print(f"Skipping figure {img_index + 1} in iframe {iframe_idx + 1} - no <img> found")
            return

        # Scroll into view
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

        # Download image
        try:
            cookies = driver.get_cookies()
            cookies_dict = {cookie['name']: cookie['value'] for cookie in cookies}
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            
            response = requests.get(video_url, headers=headers, cookies=cookies_dict, timeout=30)
            
            if response.status_code != 200:
                print(f"Failed to download image: {video_url} (status: {response.status_code})")
                return
                
            img_screenshot = response.content
            
            with open('video_image.jpg', 'wb') as file:
                file.write(response.content)
            
        except Exception as e:
            print(f"Error downloading image {video_url}: {e}")
            return

        # Extract alt text
        video_alt = img.get_attribute('alt') or ""
        
        # Process long description with multiple fallback methods
        long_desc = None
        
        print(f"[DEBUG] Starting long description extraction for image {img_index + 1}")
        
        # Method 1: Enhanced BS4 method with iframe context
        if long_desc is None:
            try:
                long_desc = get_long_description_from_siblings_bs4_fixed(figure, driver, iframe_context, debug=False)
                if long_desc:
                    print(f"[DEBUG] Method 1 (BS4 fixed) successful: {len(long_desc)} chars")
            except Exception as e:
                print(f"[DEBUG] Method 1 failed: {e}")
        
        # Method 2: Sibling-based extraction
        if long_desc is None:
            try:
                long_desc = get_long_description_from_siblings(driver, figure)
                if long_desc:
                    print(f"[DEBUG] Method 2 (siblings) successful: {len(long_desc)} chars")
            except Exception as e:
                print(f"[DEBUG] Method 2 failed: {e}")
        
        # Method 3: Direct figure extraction
        if long_desc is None:
            try:
                long_desc = get_long_description(figure)
                if long_desc:
                    print(f"[DEBUG] Method 3 (direct) successful: {len(long_desc)} chars")
            except Exception as e:
                print(f"[DEBUG] Method 3 failed: {e}")
        
        # Method 4: Style-based extraction
        if long_desc is None:
            try:
                long_desc_div = find_long_description(figure)
                if long_desc_div:
                    long_desc = long_desc_div.text
                    if not long_desc or long_desc.strip() == "":
                        p_elements = long_desc_div.find_elements(By.TAG_NAME, "p")
                        long_desc = " ".join([p.text for p in p_elements if p.text.strip()])
                    if long_desc:
                        print(f"[DEBUG] Method 4 (style-based) successful: {len(long_desc)} chars")
            except Exception as e:
                print(f"[DEBUG] Method 4 failed: {e}")
        
        # Method 5: Sibling paragraph with longdesc link
        if long_desc is None:
            try:
                sibling_p = figure.find_element(By.XPATH, 'following-sibling::p[1]')
                a_tag = sibling_p.find_element(By.XPATH, './/a[contains(@class, "longdesc")]')
                link = a_tag.get_attribute('href')
                
                response = requests.get(link, cookies=cookies_dict)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    long_desc = soup.body.get_text(separator='\n', strip=True)
                    if long_desc:
                        print(f"[DEBUG] Method 5 (sibling link) successful: {len(long_desc)} chars")
            except Exception as e:
                print(f"[DEBUG] Method 5 failed: {e}")
        
        # Method 6: Direct longdesccontent class
        if long_desc is None:
            try:
                longdesc_content = figure.find_element(By.XPATH, "./../..")
                longdesc_content = longdesc_content.find_element(By.XPATH, 
                                                               ".//div[@class='pearson-component longdesccontent']")
                ld = longdesc_content.get_attribute("outerHTML")
                soup = BeautifulSoup(ld, "html.parser")
                long_desc = soup.get_text(separator=" ")
                if long_desc:
                    print(f"[DEBUG] Method 6 (pearson longdesccontent) successful: {len(long_desc)} chars")
            except Exception as e:
                print(f"[DEBUG] Method 6 failed: {e}")
        
        # Final fallback
        if long_desc is None:
            try:
                long_desc_elem = figure.find_element(By.CLASS_NAME, "longdesccontent")
                long_desc = str(long_desc_elem.get_attribute('innerHTML'))
                if long_desc:
                    print(f"[DEBUG] Final fallback successful: {len(long_desc)} chars")
            except:
                long_desc = "-"
                print("[DEBUG] All long description methods failed")
        
        # Ensure long_desc is properly set
        if not long_desc or long_desc.strip() == "":
            long_desc = "-"
        
        print(f"[DEBUG] Final long description result: {long_desc[:100] if long_desc != '-' else 'None'}")
        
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

            # Add your LLaVA processing here if needed
            if combined_alt_text and len(combined_alt_text.strip()) > 0:
                base64data = base64.b64encode(img_screenshot).decode('utf-8')
                
                # Basic accessibility check
                prompt = f"You are an accessibility expert. Please review the following alt text for clarity, accuracy, and compliance with WCAG 2.1 guidelines. Alt Text: '{combined_alt_text}' Is the alt text appropriate? If not, suggest a better version and explain why."
                score2 = llava_34b_API(base64data, prompt)

                # Study-related check
                prompt = "Analyze the given image and determine whether it is decorative or study-related. Respond 'No' for images such as portraits, icons, logos, and landscapes that do not convey technical or instructional content. Respond 'Yes' for images like engineering drawings, graphs, tables, shapes, and flowcharts, which contain structured or technical information relevant for learning or analysis. Provide only 'Yes' or 'No' in your response, without any additional content."
                score3 = llava_34b_API(base64data, prompt)
                
                # Irrelevant text check
                prompt = f"'{combined_alt_text}' Check if the alt text contains any extra or irrelevant descriptions that are not present in the image and evaluate its correctness based on the following: Start with 100%. For every instance of extra or irrelevant text, deduct 25% from the score. If no extra or irrelevant text is found, give a score of 100%."
                irr_text_score = llava_34b_API(base64data, prompt)
                
                # Label accuracy check
                prompt = f"'{combined_alt_text}' Compare the alt text provided with the given image to ensure it correctly matches the labels, text, and dimensions shown in the image. Follow these steps: Identify all labels, text, and dimensions present in the image. Compare each label, text, and dimension in the alt text against those identified in the image. Highlight any text or dimensions in the alt text that are not present in the image as irrelevant or extra. Highlight any text or dimensions present in the image but missing from the alt text as missing information. If the alt text contains any irrelevant or extra information that is not visible in the image, mark it explicitly as incorrect. If the alt text omits key details visible in the image, mention them as missing details."
                irr_text_score2 = llava_34b_API(base64data, prompt)
                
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
        
        print(f"[DEBUG] Successfully processed image {img_index + 1}, long_desc length: {len(long_desc) if long_desc != '-' else 0}")

    except Exception as e:
        print(f"Error in process_single_image_with_long_desc: {e}")

# ENHANCED IFRAME PROCESSING - Context Managers and Session Health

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

def process_iframe_recursively_fixed(driver, video_urls, image_names, section_heading, depth=0, max_depth=3):
    """
    Recursively process iframes to extract videos and images data with fixed long description extraction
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

        try:
            # Switch to the iframe
            driver.switch_to.frame(iframe)
            print(f"Successfully switched to iframe {iframe_idx + 1}")

            # Extract the heading if at top level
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

            # Create iframe context for long description extraction
            iframe_context = (iframe_idx, iframe)

            # Process each figure
            for j, figure in enumerate(images_divs):
                try:
                    process_single_image_with_long_desc(
                        driver, figure, j, iframe_idx, current_section_heading,
                        video_urls, image_names, iframe_context
                    )
                    
                    # Re-switch to iframe after long description extraction
                    # (in case it was lost during URL fetching)
                    try:
                        driver.switch_to.frame(iframe)
                    except:
                        print(f"Warning: Could not re-enter iframe {iframe_idx + 1} after processing image {j + 1}")
                        
                except Exception as img_error:
                    print(f"Error processing image {j + 1} in iframe {iframe_idx + 1}: {img_error}")
                    # Try to re-enter iframe if we lost context
                    try:
                        driver.switch_to.frame(iframe)
                    except:
                        pass
                    continue

            # Process bare img tags
            bare_imgs = driver.find_elements(By.TAG_NAME, 'img')
            print(f"Found {len(bare_imgs)} bare images in iframe {iframe_idx + 1}")
            
            for img in bare_imgs:
                try:
                    # Skip if already processed in figure
                    parent_tag = img.find_element(By.XPATH, "./../..").tag_name.lower()
                    if parent_tag == "figure":
                        continue
                except:
                    pass
                
                try:
                    # Process bare image with basic extraction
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
                        current_section_heading,
                        video_alt,
                        "-",
                        long_desc,
                        "-", "-", "-", "-", "Pass"
                    )
                    
                except Exception as img_error:
                    print(f"Error processing bare image in iframe {iframe_idx + 1}: {img_error}")
                    continue

            # Process nested iframes recursively
            video_urls = process_iframe_recursively_fixed(
                driver, video_urls, image_names, current_section_heading, depth + 1, max_depth
            )

            # Switch back to parent frame/context
            if depth == 0:
                driver.switch_to.default_content()
            else:
                driver.switch_to.parent_frame()

        except Exception as e:
            print(f"Error processing iframe {iframe_idx + 1} at depth {depth}: {e}")

            # Log the skipped iframe
            skip_logger = get_skip_logger()
            if skip_logger:
                try:
                    # Get current page info for logging
                    current_url = driver.current_url
                    page_number = "-"  # We don't have page number in this context

                    skip_logger.log_skipped_iframe(
                        page_url=current_url,
                        page_number=page_number,
                        iframe_index=iframe_idx,
                        iframe_src=iframe_src,
                        error_message=str(e),
                        processing_depth=depth,
                        reason="processing_error"
                    )
                except Exception as log_error:
                    print(f"Error logging skipped iframe: {log_error}")

            # Return to default content if there's an error
            if depth == 0:
                driver.switch_to.default_content()
            else:
                try:
                    driver.switch_to.parent_frame()
                except:
                    driver.switch_to.default_content()

    return video_urls

def extract_images_from_iframes_fixed(driver, video_urls, image_names):
    """
    Fixed entry point for extracting images from iframes
    """
    try:
        # Extract section heading at top level
        try:
            heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
            section_heading = heading_element.text.strip() if heading_element else "-"
        except:
            section_heading = "-"

        # Start enhanced recursive processing
        video_urls = process_iframe_recursively_fixed(
            driver, video_urls, image_names, section_heading
        )
        
        return video_urls
        
    except Exception as e:
        print(f"Error in extract_images_from_iframes_fixed: {e}")
        return video_urls

def extract_images_from_page_fixed(driver, video_urls=None, image_names=None):
    """
    Fixed version of extract_images_from_page with proper long description handling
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
            process_single_image_with_long_desc(
                driver, figure, j, -1,  # -1 indicates main page
                current_section_heading, video_urls, image_names, iframe_context=None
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

                # Store results
                video_urls[video_url] = (
                    current_section_heading,
                    video_alt,
                    "-",
                    long_desc,
                    "-", "-", "-", "-", "Pass"
                )
                
            except Exception as img_error:
                print(f"Error processing bare image on main page: {img_error}")
                continue
                
    except Exception as e:
        print(f"Error processing bare images on main page: {e}")

    return video_urls

def process_images_in_page_fixed(driver, image_names=None):
    """
    Fixed version of process_images_in_page with comprehensive long description extraction
    """
    if image_names is None:
        image_names = []
    
    time.sleep(2)
    image_urls = {}
    
    try:
        print("Processing main page images")
        
        # Process main page content first (non-iframe)
        image_urls = extract_images_from_page_fixed(driver, image_urls, image_names)
        print(f"Main page processing complete: {len(image_urls)} images")
        
        print("Starting iframe processing")
        
        # Process iframe content with fixed long description extraction
        image_urls = extract_images_from_iframes_fixed(driver, image_urls, image_names)
        print(f"Iframe processing complete: {len(image_urls)} total images")
        
        return image_urls, image_names
        
    except Exception as e:
        print(f"Error in process_images_in_page_fixed: {e}")
        return image_urls, image_names

# Keep original function names for compatibility
def extract_images_from_iframes(driver, video_urls, image_names):
    return extract_images_from_iframes_fixed(driver, video_urls, image_names)

def extract_images_from_page(driver, video_urls=None, image_names=None):
    return extract_images_from_page_fixed(driver, video_urls, image_names)

def process_images_in_page(driver, image_names=[]):
    return process_images_in_page_fixed(driver, image_names)

# Keep your original video processing function unchanged
def process_videos_in_page(driver):
    """
    Extracts video URLs from the current page, including content inside iframes, using Selenium WebDriver.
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
        fail_count += 1
        if fail_count == 5:
            print("Error in process_videos_in_page")

    return video_urls
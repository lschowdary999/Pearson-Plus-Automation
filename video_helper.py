import json
import os
import re
import time
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.reader.excel import load_workbook
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.keys import Keys
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, ElementClickInterceptedException


# import pdb
from bs4 import BeautifulSoup

def check_and_close_mui_popup(driver):
    time.sleep(1)
    try:
        driver.execute_script("""

            // Find the OK button within the dialog
            const okButton = Array.from(document.querySelectorAll('button')).find(
                        button => button.textContent.includes('OK')
                    );
            if (okButton && okButton.textContent === 'OK') {
                // Click the button
                okButton.closest('button').click();
            }
        """)
    except:
        pass


def extract_video_info(driver):
    """
    Traverses a webpage to find all iframes (including nested ones) and extracts
    video tag information.

    Args:
        driver: Selenium WebDriver instance

    Returns:
        dict: Dictionary containing video information with the URL as key and a tuple of
        (section_heading, src_url, track_url, has_captions, has_audio_description, has_transcript) as value
    """
    video_urls = {}
    section_heading = "-"

    # Try to extract section heading at top level first
    try:
        heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
        section_heading = heading_element.text.strip() if heading_element else "-"
    except:
        try:
            title_element = driver.find_element(By.CSS_SELECTOR, 'div.vega-reader-header')
            section_heading = title_element.find_element(By.CSS_SELECTOR, 'h6').text
        except:
            section_heading = "-"
    frame_src = ""
    # Function to process a single iframe or document
    def process_frame(frame_driver, current_section_heading,frame_src, depth=0, max_depth=5):
        
        
            
        if depth > max_depth:
            print(f"Maximum recursion depth {max_depth} reached, stopping further recursion")
            return

        # Process video-js elements (first type in the example)
        video_js_elements = frame_driver.find_elements(By.CSS_SELECTOR, "video-js")
        for video_js in video_js_elements:
            try:
                # Extract video source from video-js element
                video_tag = video_js.find_element(By.TAG_NAME, "video") if video_js.find_elements(By.TAG_NAME,
                                                                                                  "video") else None

                if video_tag:
                    if video_tag.get_attribute("src"):
                        video_url = video_tag.get_attribute("src")
                    else:
                        source_elements = video_tag.find_elements(By.TAG_NAME, "source")
                        if source_elements:
                            for source in source_elements:
                                if source.get_attribute("src"):
                                    video_url = source.get_attribute("src")
                                    break
                        else:
                            continue  # Skip if no source found

                    # Skip if no video URL found or it's empty
                    if not video_url or video_url == "":
                        continue

                    # Extract track URLs and check if captions exist
                    has_captions = False
                    track_elements = video_tag.find_elements(By.TAG_NAME, "track")
                    if track_elements:
                        has_captions = True
                        track_url = track_elements[0].get_attribute("src") or "-"
                    else:
                        track_url = "-"

                    # ENHANCED: Also check for captions button in the video-js player controls
                    if not has_captions:
                        # Method 1: Check for vjs-subs-caps-button
                        captions_button = video_js.find_elements(
                            By.CSS_SELECTOR,
                            ".vjs-subs-caps-button"
                        )

                        # Method 2: Check for any button with "Captions" in title or aria-label
                        captions_button_by_title = video_js.find_elements(
                            By.CSS_SELECTOR,
                            "button[title='Captions'], button[aria-label*='caption'], button[aria-label*='Caption']"
                        )

                        if captions_button or captions_button_by_title:
                            has_captions = True
                            # If no track URL was found but captions button exists, use a placeholder
                            if track_url == "-":
                                # Try to find the track element within the player's menu
                                try:
                                    captions_menu_item = video_js.find_element(
                                        By.CSS_SELECTOR,
                                        ".vjs-captions-menu-item"
                                    )
                                    # If found, note that captions exist but URL is dynamic/generated
                                    track_url = "Dynamic captions detected"
                                except:
                                    track_url = "Captions button detected but no URL found"

                    # Check for audio description
                    has_audio_description = False
                    try:
                        # Method 1: Check for specific button
                        audio_desc_buttons = video_js.find_elements(
                            By.CSS_SELECTOR,
                            ".cloudflicks-audio-describe-button, .vjs-audio-description"
                        )

                        # Method 2: Check for specific attributes
                        audio_desc_attrs = video_js.find_elements(
                            By.CSS_SELECTOR,
                            "[aria-label*='audio description'], [title*='audio description'], [title*='Video Description']"
                        )

                        # Method 3: Check for specific classes
                        audio_desc_elements = video_js.find_elements(
                            By.CSS_SELECTOR,
                            ".vjs-icon-audio-description, .audio-description, [class*='audio-desc']"
                        )

                        if audio_desc_buttons or audio_desc_attrs or audio_desc_elements:
                            has_audio_description = True

                    except Exception as e:
                        print(f"Error checking for audio description in video-js: {e}")

                    # NEW: Check for transcript availability
                    has_transcript = False
                    try:
                        # Method 1: Check for transcript setting control
                        transcript_elements = frame_driver.find_elements(
                            By.CSS_SELECTOR,
                            ".transcript-setting-col, #cloudflicks-custom-transcript-select-box, [aria-labelledby='custom-setting-transcriptSelect-id']"
                        )

                        # Method 2: Check for transcript button or control
                        transcript_buttons = frame_driver.find_elements(
                            By.CSS_SELECTOR,
                            "[aria-label*='transcript'], [title*='transcript'], button[title*='Transcript'], .transcript-control"
                        )

                        # Method 3: Check for transcript select dropdown
                        transcript_selects = frame_driver.find_elements(
                            By.CSS_SELECTOR,
                            "select[id*='transcript'], div[id*='transcript']"
                        )

                        if transcript_elements or transcript_buttons or transcript_selects:
                            has_transcript = True

                        # If not found at the frame level, check within the video-js container
                        if not has_transcript:
                            transcript_elements_in_player = video_js.find_elements(
                                By.CSS_SELECTOR,
                                ".transcript-setting-col, #cloudflicks-custom-transcript-select-box, [aria-labelledby='custom-setting-transcriptSelect-id']"
                            )

                            transcript_buttons_in_player = video_js.find_elements(
                                By.CSS_SELECTOR,
                                "[aria-label*='transcript'], [title*='transcript'], button[title*='Transcript'], .transcript-control"
                            )

                            if transcript_elements_in_player or transcript_buttons_in_player:
                                has_transcript = True
                    except Exception as e:
                        print(f"Error checking for transcript: {e}")

                    # Create value tuple with all information
                    value = (
                        current_section_heading,
                        video_url,
                        frame_src,
                        track_url,
                        "Captions:True" if has_captions else "Captions:False",
                        "AD:True" if has_audio_description else "AD:False",
                        "Transcript:True" if has_transcript else "Transcript:False"
                    )

                    # Add to our result dictionary
                    if video_url not in video_urls:
                        video_urls[video_url] = value
                        print(f"Extracted video-js URL: {video_url} under section: {current_section_heading}")

            except Exception as e:
                print(f"Error processing video-js element: {e}")

        # Find all standard video elements in the current frame
        video_elements = frame_driver.find_elements(By.TAG_NAME, "video")
        print(f"Found {len(video_elements)} videos in iframe at depth {depth}")

        for video in video_elements:
            try:
                # Skip if inside a video-js (already processed above)
                parent_element = video.find_element(By.XPATH, "..")
                if parent_element.get_attribute("class") and "video-js" in parent_element.get_attribute("class"):
                    continue
            except:
                pass

            try:
                # Extract video source
                if video.get_attribute("src"):
                    video_url = video.get_attribute("src")
                else:
                    try:
                        video_source = video.find_element(By.TAG_NAME, "source")
                        video_url = video_source.get_attribute("src")
                    except:
                        # Try all source elements
                        source_elements = video.find_elements(By.TAG_NAME, "source")
                        if source_elements:
                            video_url = source_elements[0].get_attribute("src")
                        else:
                            continue  # Skip if no source found

                # Skip if no video URL found or it's empty
                if video_url is None or video_url == "":
                    continue

                # Check for captions
                has_captions = False
                track_elements = video.find_elements(By.TAG_NAME, "track")
                print("found track")
                if track_elements:
                    has_captions = True
                    track_url = track_elements[0].get_attribute("src") or "-"
                    print("track", track_url)
                else:
                    track_url = "-"

                # Check if this is part of a player with caption controls
                try:
                    # Look up the DOM tree for caption controls
                    parent = video.find_element(By.XPATH, "..")
                    captions_control = parent.find_elements(
                        By.CSS_SELECTOR,
                        "[aria-label*='caption'], [title*='caption'], button[title*='Caption'], .caption-control"
                    )

                    if captions_control:
                        has_captions = True
                        if track_url == "-":
                            track_url = "Captions control detected but no URL found"
                except:
                    pass

                # Check for audio description
                has_audio_description = False
                try:
                    # For standard HTML5 video, check parent elements for AD indicators
                    parent = video.find_element(By.XPATH, "..")

                    # Look for common audio description indicators
                    ad_indicators = parent.find_elements(
                        By.CSS_SELECTOR,
                        "[aria-label*='audio description'], [title*='audio description'], [class*='audio-desc'], .audio-description-control"
                    )

                    if ad_indicators:
                        has_audio_description = True

                except Exception as e:
                    print(f"Error checking for audio description: {e}")

                # Check for transcript availability in standard HTML5 video
                has_transcript = False
                try:
                    # Look for transcript controls in surrounding elements
                    parent = video.find_element(By.XPATH, "..")
                    transcript_controls = parent.find_elements(
                        By.CSS_SELECTOR,
                        "[aria-label*='transcript'], [title*='transcript'], .transcript-control, [id*='transcript']"
                    )

                    # Also check for transcript settings in the broader context
                    transcript_settings = frame_driver.find_elements(
                        By.CSS_SELECTOR,
                        ".transcript-setting-col, #cloudflicks-custom-transcript-select-box, [aria-labelledby='custom-setting-transcriptSelect-id']"
                    )

                    if transcript_controls or transcript_settings:
                        has_transcript = True

                except Exception as e:
                    print(f"Error checking for transcript in HTML5 video: {e}")

                # Create value tuple with all information
                value = (
                    current_section_heading,
                    video_url,
                    track_url,
                    frame_src,
                    "Captions:True" if has_captions else "Captions:False",
                    "AD:True" if has_audio_description else "AD:False",
                    "Transcript:True" if has_transcript else "Transcript:False"
                )

                # Add to video_urls dictionary if not already present
                if video_url not in video_urls:
                    video_urls[video_url] = value
                    print(f"Extracted URL at level {depth}: {video_url} under section: {current_section_heading}")

            except Exception as e:
                print(f"Error extracting video details: {e}")
                continue

        # Process all iframes inside the current frame
        iframes = frame_driver.find_elements(By.TAG_NAME, "iframe")
        print(f"Found {len(iframes)} iframes at depth {depth}")

        for iframe_idx, iframe in enumerate(iframes):
            try:
                frame_src = ""
                try:
                    html = iframe.get_attribute('outerHTML')

                    # Parse the HTML content with BeautifulSoup
                    soup = BeautifulSoup(html, "html.parser")

                    # Find the iframe tag and extract the src attribute
                    iframe_s = soup.find('iframe')  # Finds the first iframe element
                    frame_src = iframe_s.get('src')
                    print(frame_src)
                except Exception as e:
                    print("error",e)
                    print("========No src found ++++++++")
                    # html = iframe.page_source

                    # # Parse the HTML content with BeautifulSoup
                    # soup = BeautifulSoup(html, "html.parser")
                    # iframe_s = soup.find('iframe')
                    # print(iframe_s)
                # Switch to the iframe
                frame_driver.switch_to.frame(iframe)
                print(f"Successfully switched to iframe {iframe_idx + 1}/{len(iframes)} at depth {depth}")

                # Extract the heading for this iframe if needed
                iframe_section_heading = current_section_heading
                try:
                    if depth == 0:
                        heading_element = frame_driver.find_element(By.CSS_SELECTOR, 'span.component-title')
                        iframe_section_heading = heading_element.text.strip() if heading_element else current_section_heading
                except:
                    pass

                # Process this iframe recursively
                process_frame(frame_driver, iframe_section_heading,frame_src, depth + 1, max_depth)

                # Switch back to the parent frame
                if depth == 0:
                    frame_driver.switch_to.default_content()
                else:
                    frame_driver.switch_to.parent_frame()

            except Exception as e:
                print(f"Error processing iframe at depth {depth}: {e}")
                # Return to appropriate frame if there's an error
                if depth == 0:
                    frame_driver.switch_to.default_content()
                else:
                    try:
                        frame_driver.switch_to.parent_frame()
                    except:
                        frame_driver.switch_to.default_content()

    # Start processing with the main document
    try:
        # Wait for page to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )

        # Process the main document and all its iframes
        process_frame(driver, section_heading,"")

    except TimeoutException:
        print("Timeout waiting for page to load")
    except Exception as e:
        print(f"Error extracting video information: {e}")
    finally:
        # Make sure we're back at the top level before returning
        driver.switch_to.default_content()

    return video_urls


def extract_videos_from_iframes(driver, video_urls, image_names):
    """
    Entry point for extracting videos from iframes using the new implementation
    that handles nested iframes and extracts detailed video information.

    Args:
        driver: WebDriver instance
        video_urls: Dictionary to store extracted URLs
        image_names: List to track processed image names (maintained for compatibility)

    Returns:
        Updated video_urls dictionary
    """
    try:
        # Call the new implementation
        new_video_urls = extract_video_info(driver)

        # Convert new format to old format for compatibility
        for url, info in new_video_urls.items():
            section_heading, video_url, frame_src, track_url, captions_info, ad_info, transcript_info = info

            # Combine track_url with captions, AD, and transcript info
            combined_track_info = f"{track_url}|{captions_info}|{ad_info}|{transcript_info}"

            # Add to video_urls dictionary in the format expected by the rest of the code
            if url not in video_urls:
                video_urls[url] = (section_heading, video_url, frame_src, combined_track_info)

        return video_urls

    except Exception as e:
        print(f"Error in extract_videos_from_iframes: {e}")
        return video_urls


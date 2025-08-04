import json
import os
import re
import time
from datetime import datetime
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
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


# def extract_video_info(driver):
#     """
#     Traverses a webpage to find all iframes (including nested ones) and extracts
#     video tag information.
#
#     Args:
#         driver: Selenium WebDriver instance
#
#     Returns:
#         dict: Dictionary containing video information with the URL as key and a tuple of
#         (section_heading, src_url, track_url, has_captions, has_audio_description, has_transcript) as value
#     """
#     video_urls = {}
#     section_heading = "-"
#
#     # Try to extract section heading at top level first
#     try:
#         heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
#         section_heading = heading_element.text.strip() if heading_element else "-"
#     except:
#         try:
#             title_element = driver.find_element(By.CSS_SELECTOR, 'div.vega-reader-header')
#             section_heading = title_element.find_element(By.CSS_SELECTOR, 'h6').text
#         except:
#             section_heading = "-"
#     frame_src = ""
#     # Function to process a single iframe or document
#     def process_frame(frame_driver, current_section_heading,frame_src, depth=0, max_depth=5):
#
#         """
#         Recursively processes all video content and metadata within an iframe and its nested iframes.
#
#         This function handles both `video-js` players and standard HTML5 `<video>` elements, extracting:
#         - Video URL
#         - Captions (presence and URL or indicators)
#         - Audio descriptions (presence via known selectors)
#         - Transcript availability
#         - Associated section headings and iframe source URL
#
#         It also traverses nested iframes up to a defined maximum depth, processing each one recursively.
#
#         Args:
#             frame_driver (selenium.webdriver): WebDriver instance pointing to the current frame or document.
#             current_section_heading (str): The heading of the section being processed, used for context tagging.
#             frame_src (str): The source URL (`src` attribute) of the current iframe.
#             depth (int, optional): Current recursion depth for iframe processing. Defaults to 0.
#             max_depth (int, optional): Maximum allowed depth for nested iframe recursion. Defaults to 5.
#
#         """
#
#         if depth > max_depth:
#             print(f"Maximum recursion depth {max_depth} reached, stopping further recursion")
#             return
#
#         # Process video-js elements (first type in the example)
#         video_js_elements = frame_driver.find_elements(By.CSS_SELECTOR, "video-js")
#         for video_js in video_js_elements:
#             try:
#                 # Extract video source from video-js element
#                 video_tag = video_js.find_element(By.TAG_NAME, "video") if video_js.find_elements(By.TAG_NAME,
#                                                                                                   "video") else None
#
#                 if video_tag:
#                     if video_tag.get_attribute("src"):
#                         video_url = video_tag.get_attribute("src")
#                     else:
#                         source_elements = video_tag.find_elements(By.TAG_NAME, "source")
#                         if source_elements:
#                             for source in source_elements:
#                                 if source.get_attribute("src"):
#                                     video_url = source.get_attribute("src")
#                                     break
#                         else:
#                             continue  # Skip if no source found
#
#                     # Skip if no video URL found or it's empty
#                     if not video_url or video_url == "":
#                         continue
#
#                     # Extract track URLs and check if captions exist
#                     has_captions = False
#                     track_elements = video_tag.find_elements(By.TAG_NAME, "track")
#                     if track_elements:
#                         has_captions = True
#                         track_url = track_elements[0].get_attribute("src") or "-"
#                     else:
#                         track_url = "-"
#
#                     # ENHANCED: Also check for captions button in the video-js player controls
#                     if not has_captions:
#                         # Method 1: Check for vjs-subs-caps-button
#                         captions_button = video_js.find_elements(
#                             By.CSS_SELECTOR,
#                             ".vjs-subs-caps-button"
#                         )
#
#                         # Method 2: Check for any button with "Captions" in title or aria-label
#                         captions_button_by_title = video_js.find_elements(
#                             By.CSS_SELECTOR,
#                             "button[title='Captions'], button[aria-label*='caption'], button[aria-label*='Caption']"
#                         )
#
#                         if captions_button or captions_button_by_title:
#                             has_captions = True
#                             # If no track URL was found but captions button exists, use a placeholder
#                             if track_url == "-":
#                                 # Try to find the track element within the player's menu
#                                 try:
#                                     captions_menu_item = video_js.find_element(
#                                         By.CSS_SELECTOR,
#                                         ".vjs-captions-menu-item"
#                                     )
#                                     # If found, note that captions exist but URL is dynamic/generated
#                                     track_url = "Dynamic captions detected"
#                                 except:
#                                     track_url = "Captions button detected but no URL found"
#
#                     # Check for audio description
#                     has_audio_description = False
#                     try:
#                         # Method 1: Check for specific button
#                         audio_desc_buttons = video_js.find_elements(
#                             By.CSS_SELECTOR,
#                             ".cloudflicks-audio-describe-button, .vjs-audio-description"
#                         )
#
#                         # Method 2: Check for specific attributes
#                         audio_desc_attrs = video_js.find_elements(
#                             By.CSS_SELECTOR,
#                             "[aria-label*='audio description'], [title*='audio description'], [title*='Video Description']"
#                         )
#
#                         # Method 3: Check for specific classes
#                         audio_desc_elements = video_js.find_elements(
#                             By.CSS_SELECTOR,
#                             ".vjs-icon-audio-description, .audio-description, [class*='audio-desc']"
#                         )
#
#                         if audio_desc_buttons or audio_desc_attrs or audio_desc_elements:
#                             has_audio_description = True
#
#                     except Exception as e:
#                         print(f"Error checking for audio description in video-js: {e}")
#
#                     # NEW: Check for transcript availability
#                     has_transcript = False
#                     try:
#                         # Method 1: Check for transcript setting control
#                         transcript_elements = frame_driver.find_elements(
#                             By.CSS_SELECTOR,
#                             ".transcript-setting-col, #cloudflicks-custom-transcript-select-box, [aria-labelledby='custom-setting-transcriptSelect-id']"
#                         )
#
#                         # Method 2: Check for transcript button or control
#                         transcript_buttons = frame_driver.find_elements(
#                             By.CSS_SELECTOR,
#                             "[aria-label*='transcript'], [title*='transcript'], button[title*='Transcript'], .transcript-control"
#                         )
#
#                         # Method 3: Check for transcript select dropdown
#                         transcript_selects = frame_driver.find_elements(
#                             By.CSS_SELECTOR,
#                             "select[id*='transcript'], div[id*='transcript']"
#                         )
#
#                         if transcript_elements or transcript_buttons or transcript_selects:
#                             has_transcript = True
#
#                         # If not found at the frame level, check within the video-js container
#                         if not has_transcript:
#                             transcript_elements_in_player = video_js.find_elements(
#                                 By.CSS_SELECTOR,
#                                 ".transcript-setting-col, #cloudflicks-custom-transcript-select-box, [aria-labelledby='custom-setting-transcriptSelect-id']"
#                             )
#
#                             transcript_buttons_in_player = video_js.find_elements(
#                                 By.CSS_SELECTOR,
#                                 "[aria-label*='transcript'], [title*='transcript'], button[title*='Transcript'], .transcript-control"
#                             )
#
#                             if transcript_elements_in_player or transcript_buttons_in_player:
#                                 has_transcript = True
#                     except Exception as e:
#                         print(f"Error checking for transcript: {e}")
#
#                     # Create value tuple with all information
#                     value = (
#                         current_section_heading,
#                         video_url,
#                         frame_src,
#                         track_url,
#                         "Captions:True" if has_captions else "Captions:False",
#                         "AD:True" if has_audio_description else "AD:False",
#                         "Transcript:True" if has_transcript else "Transcript:False"
#                     )
#
#                     # Add to our result dictionary
#                     if video_url not in video_urls:
#                         video_urls[video_url] = value
#                         print(f"Extracted video-js URL: {video_url} under section: {current_section_heading}")
#
#             except Exception as e:
#                 print(f"Error processing video-js element: {e}")
#
#         # Find all standard video elements in the current frame
#         video_elements = frame_driver.find_elements(By.TAG_NAME, "video")
#         print(f"Found {len(video_elements)} videos in iframe at depth {depth}")
#
#         for video in video_elements:
#             try:
#                 # Skip if inside a video-js (already processed above)
#                 parent_element = video.find_element(By.XPATH, "..")
#                 if parent_element.get_attribute("class") and "video-js" in parent_element.get_attribute("class"):
#                     continue
#             except:
#                 pass
#
#             try:
#                 # Extract video source
#                 if video.get_attribute("src"):
#                     video_url = video.get_attribute("src")
#                 else:
#                     try:
#                         video_source = video.find_element(By.TAG_NAME, "source")
#                         video_url = video_source.get_attribute("src")
#                     except:
#                         # Try all source elements
#                         source_elements = video.find_elements(By.TAG_NAME, "source")
#                         if source_elements:
#                             video_url = source_elements[0].get_attribute("src")
#                         else:
#                             continue  # Skip if no source found
#
#                 # Skip if no video URL found or it's empty
#                 if video_url is None or video_url == "":
#                     continue
#
#                 # Check for captions
#                 has_captions = False
#                 track_elements = video.find_elements(By.TAG_NAME, "track")
#                 print("found track")
#                 if track_elements:
#                     has_captions = True
#                     track_url = track_elements[0].get_attribute("src") or "-"
#                     print("track", track_url)
#                 else:
#                     track_url = "-"
#
#                 # Check if this is part of a player with caption controls
#                 try:
#                     # Look up the DOM tree for caption controls
#                     parent = video.find_element(By.XPATH, "..")
#                     captions_control = parent.find_elements(
#                         By.CSS_SELECTOR,
#                         "[aria-label*='caption'], [title*='caption'], button[title*='Caption'], .caption-control"
#                     )
#
#                     if captions_control:
#                         has_captions = True
#                         if track_url == "-":
#                             track_url = "Captions control detected but no URL found"
#                 except:
#                     pass
#
#                 # Check for audio description
#                 has_audio_description = False
#                 try:
#                     # For standard HTML5 video, check parent elements for AD indicators
#                     parent = video.find_element(By.XPATH, "..")
#
#                     # Look for common audio description indicators
#                     ad_indicators = parent.find_elements(
#                         By.CSS_SELECTOR,
#                         "[aria-label*='audio description'], [title*='audio description'], [class*='audio-desc'], .audio-description-control"
#                     )
#
#                     if ad_indicators:
#                         has_audio_description = True
#
#                 except Exception as e:
#                     print(f"Error checking for audio description: {e}")
#
#                 # Check for transcript availability in standard HTML5 video
#                 has_transcript = False
#                 try:
#                     # Look for transcript controls in surrounding elements
#                     parent = video.find_element(By.XPATH, "..")
#                     transcript_controls = parent.find_elements(
#                         By.CSS_SELECTOR,
#                         "[aria-label*='transcript'], [title*='transcript'], .transcript-control, [id*='transcript']"
#                     )
#
#                     # Also check for transcript settings in the broader context
#                     transcript_settings = frame_driver.find_elements(
#                         By.CSS_SELECTOR,
#                         ".transcript-setting-col, #cloudflicks-custom-transcript-select-box, [aria-labelledby='custom-setting-transcriptSelect-id']"
#                     )
#
#                     if transcript_controls or transcript_settings:
#                         has_transcript = True
#
#                 except Exception as e:
#                     print(f"Error checking for transcript in HTML5 video: {e}")
#
#                 # Create value tuple with all information
#                 value = (
#                     current_section_heading,
#                     video_url,
#                     track_url,
#                     frame_src,
#                     "Captions:True" if has_captions else "Captions:False",
#                     "AD:True" if has_audio_description else "AD:False",
#                     "Transcript:True" if has_transcript else "Transcript:False"
#                 )
#
#                 # Add to video_urls dictionary if not already present
#                 if video_url not in video_urls:
#                     video_urls[video_url] = value
#                     print(f"Extracted URL at level {depth}: {video_url} under section: {current_section_heading}")
#
#             except Exception as e:
#                 print(f"Error extracting video details: {e}")
#                 continue
#
#         # Process all iframes inside the current frame
#         iframes = frame_driver.find_elements(By.TAG_NAME, "iframe")
#         print(f"Found {len(iframes)} iframes at depth {depth}")
#
#         for iframe_idx, iframe in enumerate(iframes):
#             try:
#                 frame_src = ""
#                 try:
#                     html = iframe.get_attribute('outerHTML')
#
#                     # Parse the HTML content with BeautifulSoup
#                     soup = BeautifulSoup(html, "html.parser")
#
#                     # Find the iframe tag and extract the src attribute
#                     iframe_s = soup.find('iframe')  # Finds the first iframe element
#                     frame_src = iframe_s.get('src')
#                     print(frame_src)
#                 except Exception as e:
#                     print("error",e)
#                     print("========No src found ++++++++")
#                     # html = iframe.page_source
#
#                     # # Parse the HTML content with BeautifulSoup
#                     # soup = BeautifulSoup(html, "html.parser")
#                     # iframe_s = soup.find('iframe')
#                     # print(iframe_s)
#                 # Switch to the iframe
#                 frame_driver.switch_to.frame(iframe)
#                 print(f"Successfully switched to iframe {iframe_idx + 1}/{len(iframes)} at depth {depth}")
#
#                 # Extract the heading for this iframe if needed
#                 iframe_section_heading = current_section_heading
#                 try:
#                     if depth == 0:
#                         heading_element = frame_driver.find_element(By.CSS_SELECTOR, 'span.component-title')
#                         iframe_section_heading = heading_element.text.strip() if heading_element else current_section_heading
#                 except:
#                     pass
#
#                 # Process this iframe recursively
#                 process_frame(frame_driver, iframe_section_heading,frame_src, depth + 1, max_depth)
#
#                 # Switch back to the parent frame
#                 if depth == 0:
#                     frame_driver.switch_to.default_content()
#                 else:
#                     frame_driver.switch_to.parent_frame()
#
#             except Exception as e:
#                 print(f"Error processing iframe at depth {depth}: {e}")
#                 # Return to appropriate frame if there's an error
#                 if depth == 0:
#                     frame_driver.switch_to.default_content()
#                 else:
#                     try:
#                         frame_driver.switch_to.parent_frame()
#                     except:
#                         frame_driver.switch_to.default_content()
#
#     # Start processing with the main document
#     try:
#         # Wait for page to load
#         WebDriverWait(driver, 10).until(
#             EC.presence_of_element_located((By.TAG_NAME, "body"))
#         )
#
#         # Process the main document and all its iframes
#         process_frame(driver, section_heading,"")
#
#     except TimeoutException:
#         print("Timeout waiting for page to load")
#     except Exception as e:
#         print(f"Error extracting video information: {e}")
#     finally:
#         # Make sure we're back at the top level before returning
#         driver.switch_to.default_content()
#
#     return video_urls

@dataclass
class VideoInfo:
    """Data class to hold video information"""
    section_heading: str
    video_url: str
    frame_src: str
    track_url: str
    has_captions: bool
    has_audio_description: bool
    has_transcript: bool

    def to_tuple(self) -> Tuple:
        """Convert to tuple format for backward compatibility"""
        return (
            self.section_heading,
            self.video_url,
            self.frame_src,
            self.track_url,
            f"Captions:{self.has_captions}",
            f"AD:{self.has_audio_description}",
            f"Transcript:{self.has_transcript}"
        )


class VideoInfoExtractor:
    """Extracts video information from web pages with nested iframes"""

    def __init__(self, max_depth: int = 5):
        self.max_depth = max_depth
        self.video_urls = {}

    def extract_video_info(self, driver) -> Dict[str, Tuple]:
        """
        Main entry point to extract video information from a webpage

        Args:
            driver: Selenium WebDriver instance

        Returns:
            dict: Dictionary with video URLs as keys and video info tuples as values
        """
        self.video_urls = {}

        try:
            # Wait for page to load
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            section_heading = self._extract_main_heading(driver)
            self._process_frame(driver, section_heading, "", depth=0)

        except TimeoutException:
            print("Timeout waiting for page to load")
        except Exception as e:
            print(f"Error extracting video information: {e}")
        finally:
            driver.switch_to.default_content()

        return self.video_urls

    def _extract_main_heading(self, driver) -> str:
        """Extract the main section heading from the page"""
        try:
            heading_element = driver.find_element(By.CSS_SELECTOR, 'span.component-title')
            return heading_element.text.strip() if heading_element else "-"
        except:
            try:
                title_element = driver.find_element(By.CSS_SELECTOR, 'div.vega-reader-header')
                return title_element.find_element(By.CSS_SELECTOR, 'h6').text
            except:
                return "-"

    def _process_frame(self, frame_driver, section_heading: str, frame_src: str, depth: int = 0):
        """Process a single frame for video content and nested iframes"""
        if depth > self.max_depth:
            print(f"Maximum recursion depth {self.max_depth} reached, stopping further recursion")
            return

        # Process video-js elements first
        self._process_videojs_elements(frame_driver, section_heading, frame_src, depth)

        # Process standard HTML5 video elements
        self._process_html5_videos(frame_driver, section_heading, frame_src, depth)

        # Process nested iframes
        self._process_nested_iframes(frame_driver, section_heading, depth)

    def _process_videojs_elements(self, frame_driver, section_heading: str, frame_src: str, depth: int):
        """Process video-js player elements"""
        video_js_elements = frame_driver.find_elements(By.CSS_SELECTOR, "video-js")

        for video_js in video_js_elements:
            try:
                video_tag = self._find_video_tag(video_js)
                if not video_tag:
                    continue

                video_url = self._extract_video_url(video_tag)
                if not video_url:
                    continue

                track_url, has_captions = self._extract_captions_info(video_tag, video_js)
                has_audio_description = self._check_audio_description(video_js)
                has_transcript = self._check_transcript_availability(frame_driver, video_js)

                video_info = VideoInfo(
                    section_heading=section_heading,
                    video_url=video_url,
                    frame_src=frame_src,
                    track_url=track_url,
                    has_captions=has_captions,
                    has_audio_description=has_audio_description,
                    has_transcript=has_transcript
                )

                self._add_video_info(video_url, video_info, section_heading)

            except Exception as e:
                print(f"Error processing video-js element: {e}")

    def _process_html5_videos(self, frame_driver, section_heading: str, frame_src: str, depth: int):
        """Process standard HTML5 video elements"""
        video_elements = frame_driver.find_elements(By.TAG_NAME, "video")
        print(f"Found {len(video_elements)} videos in iframe at depth {depth}")

        for video in video_elements:
            try:
                # Skip if inside a video-js (already processed)
                if self._is_inside_videojs(video):
                    continue

                video_url = self._extract_video_url(video)
                if not video_url:
                    continue

                track_url, has_captions = self._extract_captions_info(video)
                has_audio_description = self._check_audio_description_html5(video)
                has_transcript = self._check_transcript_availability(frame_driver)

                video_info = VideoInfo(
                    section_heading=section_heading,
                    video_url=video_url,
                    frame_src=frame_src,
                    track_url=track_url,
                    has_captions=has_captions,
                    has_audio_description=has_audio_description,
                    has_transcript=has_transcript
                )

                self._add_video_info(video_url, video_info, section_heading)

            except Exception as e:
                print(f"Error extracting video details: {e}")

    def _process_nested_iframes(self, frame_driver, section_heading: str, depth: int):
        """Process all nested iframes in the current frame"""
        iframes = frame_driver.find_elements(By.TAG_NAME, "iframe")
        print(f"Found {len(iframes)} iframes at depth {depth}")

        for iframe_idx, iframe in enumerate(iframes):
            try:
                frame_src = self._extract_iframe_src(iframe)

                # Switch to iframe
                frame_driver.switch_to.frame(iframe)
                print(f"Successfully switched to iframe {iframe_idx + 1}/{len(iframes)} at depth {depth}")

                # Extract heading for this iframe
                iframe_section_heading = self._extract_iframe_heading(frame_driver, section_heading, depth)

                # Process iframe recursively
                self._process_frame(frame_driver, iframe_section_heading, frame_src, depth + 1)

                # Switch back to parent
                self._switch_to_parent_frame(frame_driver, depth)

            except Exception as e:
                print(f"Error processing iframe at depth {depth}: {e}")
                self._handle_iframe_error(frame_driver, depth)

    def _find_video_tag(self, video_js_element):
        """Find video tag within video-js element"""
        video_tags = video_js_element.find_elements(By.TAG_NAME, "video")
        return video_tags[0] if video_tags else None

    def _extract_video_url(self, video_element) -> Optional[str]:
        """Extract video URL from video element"""
        # Check direct src attribute
        if video_element.get_attribute("src"):
            return video_element.get_attribute("src")

        # Check source elements
        source_elements = video_element.find_elements(By.TAG_NAME, "source")
        for source in source_elements:
            src = source.get_attribute("src")
            if src:
                return src

        return None

    def _extract_captions_info(self, video_element, player_element=None) -> Tuple[str, bool]:
        """Extract captions information from video element"""
        track_url = "-"
        has_captions = False

        # Check track elements
        track_elements = video_element.find_elements(By.TAG_NAME, "track")
        if track_elements:
            has_captions = True
            track_url = track_elements[0].get_attribute("src") or "-"

        # Check for captions button in player controls
        if not has_captions and player_element:
            has_captions = self._check_captions_button(player_element)
            if has_captions and track_url == "-":
                track_url = "Dynamic captions detected"

        return track_url, has_captions

    def _check_captions_button(self, element) -> bool:
        """Check if captions button exists in player"""
        selectors = [
            ".vjs-subs-caps-button",
            "button[title='Captions']",
            "button[aria-label*='caption']",
            "button[aria-label*='Caption']"
        ]

        for selector in selectors:
            if element.find_elements(By.CSS_SELECTOR, selector):
                return True
        return False

    def _check_audio_description(self, element) -> bool:
        """Check for audio description in video-js player"""
        selectors = [
            ".cloudflicks-audio-describe-button",
            ".vjs-audio-description",
            "[aria-label*='audio description']",
            "[title*='audio description']",
            "[title*='Video Description']",
            ".vjs-icon-audio-description",
            ".audio-description",
            "[class*='audio-desc']"
        ]

        return self._check_elements_exist(element, selectors)

    def _check_audio_description_html5(self, video_element) -> bool:
        """Check for audio description in HTML5 video"""
        try:
            parent = video_element.find_element(By.XPATH, "..")
            selectors = [
                "[aria-label*='audio description']",
                "[title*='audio description']",
                "[class*='audio-desc']",
                ".audio-description-control"
            ]
            return self._check_elements_exist(parent, selectors)
        except:
            return False

    def _check_transcript_availability(self, frame_driver, player_element=None) -> bool:
        """Check if transcript is available"""
        selectors = [
            ".transcript-setting-col",
            "#cloudflicks-custom-transcript-select-box",
            "[aria-labelledby='custom-setting-transcriptSelect-id']",
            "[aria-label*='transcript']",
            "[title*='transcript']",
            "button[title*='Transcript']",
            ".transcript-control",
            "select[id*='transcript']",
            "div[id*='transcript']"
        ]

        # Check at frame level
        if self._check_elements_exist(frame_driver, selectors):
            return True

        # Check within player if provided
        if player_element:
            return self._check_elements_exist(player_element, selectors)

        return False

    def _check_elements_exist(self, driver_or_element, selectors: list) -> bool:
        """Check if any element matching the selectors exists"""
        for selector in selectors:
            try:
                if driver_or_element.find_elements(By.CSS_SELECTOR, selector):
                    return True
            except:
                continue
        return False

    def _is_inside_videojs(self, video_element) -> bool:
        """Check if video element is inside a video-js player"""
        try:
            parent = video_element.find_element(By.XPATH, "..")
            parent_class = parent.get_attribute("class")
            return parent_class and "video-js" in parent_class
        except:
            return False

    def _extract_iframe_src(self, iframe) -> str:
        """Extract src attribute from iframe"""
        try:
            html = iframe.get_attribute('outerHTML')
            soup = BeautifulSoup(html, "html.parser")
            iframe_tag = soup.find('iframe')
            return iframe_tag.get('src') if iframe_tag else ""
        except Exception as e:
            print(f"Error extracting iframe src: {e}")
            return ""

    def _extract_iframe_heading(self, frame_driver, current_heading: str, depth: int) -> str:
        """Extract heading from iframe if available"""
        if depth == 0:
            try:
                heading_element = frame_driver.find_element(By.CSS_SELECTOR, 'span.component-title')
                return heading_element.text.strip() if heading_element else current_heading
            except:
                pass
        return current_heading

    def _switch_to_parent_frame(self, frame_driver, depth: int):
        """Switch back to parent frame"""
        if depth == 0:
            frame_driver.switch_to.default_content()
        else:
            frame_driver.switch_to.parent_frame()

    def _handle_iframe_error(self, frame_driver, depth: int):
        """Handle iframe processing errors by returning to appropriate frame"""
        if depth == 0:
            frame_driver.switch_to.default_content()
        else:
            try:
                frame_driver.switch_to.parent_frame()
            except:
                frame_driver.switch_to.default_content()

    def _add_video_info(self, video_url: str, video_info: VideoInfo, section_heading: str):
        """Add video info to results dictionary"""
        if video_url not in self.video_urls:
            self.video_urls[video_url] = video_info.to_tuple()
            print(f"Extracted video URL: {video_url} under section: {section_heading}")


# Main function for backward compatibility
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
    extractor = VideoInfoExtractor()
    return extractor.extract_video_info(driver)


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


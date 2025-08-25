# Pearson eText Accessibility Automation

Automates the extraction, analysis, and reporting of **accessibility metadata** (alt text, long descriptions, captions, etc.) for images and videos from Pearson eText products. Generates detailed Excel reports and can optionally embed images in the report.

## Features

- **Automated browser scraping** with Selenium.
- **Detects images and videos**, collects accessibility attributes.
- **Evaluates** alt-text and other metadata for accessibility compliance.
- **Exports Excel reports** with accessibility results.
- **Embeds images** directly into report files (optional).
- **Modular and configurable**, easy to adapt for future requirements.


## Architecture

### Main Workflow (`main.py`)

- Sets up browser automation and login.
- Extracts all page URLs via Table of Contents (TOC) scraping.
- Iterates through pages, processing images and/or videos.
- Generates and formats Excel report with findings per page.


### Key Modules

| Module | Responsibility |
| :-- | :-- |
| `process_iframes.py` | Finds images, extracts long descriptions, alt text, and parses DOM. |
| `nav.py` | Scrapes TOC, expands content, constructs navigable URLs. |
| `gen_report.py` | Assembles output worksheet rows for images/videos, applies accessibility rules. |
| `workbook_helper.py` | Workbook creation, formatting, and column management. |
| `image_update.py` | Downloads, resizes, and inserts images into Excel. |
| `setupDriver.py` | Initializes Selenium Edge driver, manages login and navigation. |
| `video_helper.py` | Recursively extracts video/caption/AD/transcript details from nested iframes. |
| `llava_helper.py` | (Optional) Integrates with LLaVA AI for automated image descriptions. |
| `config.py` | Centralized configuration for URLs, selectors, toggles, and AI endpoints. |

## Setup

1. **Install Dependencies**:
    - Python libraries: `selenium`, `openpyxl`, `bs4`, `requests`, `Pillow`, `webdriver-manager`
    - Edge WebDriver placed as `msedgedriver.exe` in project root.
2. **Edit Configuration (`config.py`)**:
    - Set `run_url` to the Pearson course start page.
    - Toggle `run_images_flow`, `run_videos_flow`, or `run_ai_calls` as needed.
    - Update selectors or test flags if pages change.
3. **(Optional) Set Up LLaVA Server**:
    - If automatic image descriptions are needed, point `llava_worker_address` to a running LLaVA inference endpoint.

## Running

```bash
python main.py
```

- The script logs into Pearson+, scrapes all course pages, and saves results as an Excel workbook named according to course and timestamp.


## Output

- **Excel file (Image Report/Video Report)** containing:
    - Page URL and number
    - Section headers
    - Image URL, alt text, long description and status
    - Accessibility compliance per field
    - Thumbnail image (optional)
    - Video metadata (URL, captions, audio description, transcript)


## Extending

- **New fields/rules:** Add logic to `gen_report.py` and update headers in `workbook_helper.py`.
- **AI integration:** Enable `run_ai_calls` in `config.py`, provide image and prompt to LLaVA for description generation.
- **Authentication or navigation changes:** Adjust selectors and timing in `setupDriver.py`/`image_update.py`.


## Notes

- Designed for **Pearson eText** but can be adapted for similar platforms.
- Handles pages robustly; errors and navigation failures are logged.



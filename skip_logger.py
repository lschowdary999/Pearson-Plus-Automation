import csv
import time
from datetime import datetime
from pathlib import Path

class SkipLogger:
    def __init__(self, course_name="", output_dir="logs"):
        """
        Initialize separate CSV loggers for different types of skips
        """
        self.course_name = course_name.replace(" ", "_").replace("/", "_") if course_name else "unknown_course"
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        # Generate timestamp for this run
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Separate CSV file paths
        self.skipped_iframes_csv = self.output_dir / f"{self.timestamp}_{self.course_name}_skipped_iframes.csv"
        self.skipped_pages_csv = self.output_dir / f"{self.timestamp}_{self.course_name}_skipped_pages.csv"
        self.driver_resets_csv = self.output_dir / f"{self.timestamp}_{self.course_name}_driver_resets.csv"

        # CSV headers for each file
        self.iframe_headers = [
            "timestamp", "page_url", "page_number", "iframe_index", "iframe_src",
            "error_message", "error_type", "processing_depth", "reason"
        ]

        self.page_headers = [
            "timestamp", "page_url", "page_number", "error_message", "error_type",
            "reason", "total_iframes_on_page"
        ]

        self.reset_headers = [
            "timestamp", "page_url", "page_number", "reason", "pages_since_reset",
            "total_images_processed", "session_health_check"
        ]

        # Counters for summary
        self.total_pages_processed = 0
        self.total_iframes_skipped = 0
        self.total_pages_skipped = 0
        self.total_driver_resets = 0

        # Initialize CSV files
        self._init_csv_files()

        print(f"[SKIP_LOGGER] Initialized separate CSV logging:")
        print(f"  Skipped Iframes: {self.skipped_iframes_csv}")
        print(f"  Skipped Pages:   {self.skipped_pages_csv}")
        print(f"  Driver Resets:   {self.driver_resets_csv}")

    def _init_csv_files(self):
        """Initialize all CSV files with headers"""
        try:
            # Skipped iframes CSV
            with open(self.skipped_iframes_csv, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(self.iframe_headers)

            # Skipped pages CSV
            with open(self.skipped_pages_csv, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(self.page_headers)

            # Driver resets CSV
            with open(self.driver_resets_csv, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(self.reset_headers)

        except Exception as e:
            print(f"[SKIP_LOGGER] Error initializing CSV files: {e}")

    def log_skipped_iframe(self, page_url, page_number, iframe_index, iframe_src,
                          error_message, processing_depth=0, reason="timeout", total_iframes_on_page=0):
        """
        Log a skipped iframe to CSV file
        """
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            error_type = self._classify_error(str(error_message))

            row = [
                timestamp,
                page_url,
                str(page_number),
                iframe_index,
                iframe_src or "unknown",
                str(error_message)[:500],  # Truncate long error messages
                error_type,
                processing_depth,
                reason
            ]

            # Write to CSV
            with open(self.skipped_iframes_csv, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(row)

            self.total_iframes_skipped += 1

            print(f"[SKIP_LOGGER] 🚫 Iframe skipped: Page {page_number}, Iframe {iframe_index + 1}, Reason: {reason}")
            print(f"  URL: {page_url}")
            print(f"  Iframe src: {iframe_src}")

        except Exception as e:
            print(f"[SKIP_LOGGER] Error logging skipped iframe: {e}")

    def log_skipped_page(self, page_url, page_number, error_message, reason="session_corruption", total_iframes_on_page=0):
        """
        Log a skipped page to CSV file
        """
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            error_type = self._classify_error(str(error_message))

            row = [
                timestamp,
                page_url,
                str(page_number),
                str(error_message)[:500],  # Truncate long error messages
                error_type,
                reason,
                total_iframes_on_page
            ]

            # Write to CSV
            with open(self.skipped_pages_csv, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(row)

            self.total_pages_skipped += 1

            print(f"[SKIP_LOGGER] 🚫 Page skipped: Page {page_number}, Reason: {reason}")
            print(f"  URL: {page_url}")
            print(f"  Total iframes on page: {total_iframes_on_page}")

        except Exception as e:
            print(f"[SKIP_LOGGER] Error logging skipped page: {e}")

    def log_driver_reset(self, page_url, page_number, reason, pages_since_reset,
                        total_images_processed, session_health_check="failed"):
        """
        Log driver reset event to CSV file
        """
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            row = [
                timestamp,
                page_url,
                str(page_number),
                reason,
                pages_since_reset,
                total_images_processed,
                session_health_check
            ]

            # Write to CSV
            with open(self.driver_resets_csv, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(row)

            self.total_driver_resets += 1

            print(f"[SKIP_LOGGER] 🔄 Driver reset: Page {page_number}, Reason: {reason}")
            print(f"  Pages since last reset: {pages_since_reset}")
            print(f"  Images processed: {total_images_processed}")

        except Exception as e:
            print(f"[SKIP_LOGGER] Error logging driver reset: {e}")

    def update_pages_processed(self, count):
        """Update total pages processed counter"""
        self.total_pages_processed = count

    def _classify_error(self, error_message):
        """
        Classify error types for better analysis
        """
        error_lower = error_message.lower()

        if "timeout" in error_lower:
            return "timeout"
        elif "session" in error_lower or "renderer" in error_lower:
            return "session_corruption"
        elif "connection" in error_lower or "refused" in error_lower:
            return "connection_error"
        elif "element" in error_lower or "xpath" in error_lower:
            return "element_not_found"
        elif "iframe" in error_lower:
            return "iframe_error"
        elif "navigation" in error_lower:
            return "navigation_error"
        elif "crashed" in error_lower or "disconnected" in error_lower:
            return "driver_crash"
        else:
            return "unknown"

    def print_summary(self):
        """
        Print final summary statistics
        """
        print("\n" + "="*60)
        print("[SKIP_LOGGER] PROCESSING SUMMARY")
        print("="*60)
        print(f"Course: {self.course_name}")
        print(f"Pages processed: {self.total_pages_processed}")
        print(f"Pages skipped: {self.total_pages_skipped}")
        print(f"Iframes skipped: {self.total_iframes_skipped}")
        print(f"Driver resets: {self.total_driver_resets}")

        # Calculate success rate
        if self.total_pages_processed > 0:
            success_rate = ((self.total_pages_processed - self.total_pages_skipped) / self.total_pages_processed) * 100
            print(f"Page success rate: {success_rate:.1f}%")

        print(f"\nCSV files generated:")
        print(f"  📊 Skipped Iframes: {self.skipped_iframes_csv}")
        print(f"  📊 Skipped Pages:   {self.skipped_pages_csv}")
        print(f"  📊 Driver Resets:   {self.driver_resets_csv}")
        print("="*60)

# Global logger instance
skip_logger = None

def initialize_skip_logger(course_name=""):
    """Initialize the global skip logger"""
    global skip_logger
    skip_logger = SkipLogger(course_name)
    return skip_logger

def get_skip_logger():
    """Get the current skip logger instance"""
    return skip_logger
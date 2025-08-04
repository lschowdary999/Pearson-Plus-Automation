from datetime import datetime
import time
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.reader.excel import load_workbook


def convert_to_filename(string, max_length=200):
    """Converts a string to a valid filename by removing special characters and adjusting length."""
    cleaned_string = ''.join(e for e in string if e.isalnum() or e.isspace())
    filename = cleaned_string.replace(' ', '_').lower()

    return filename[:max_length] if len(filename) > max_length else filename


def format_cells(wb,output_file):
    ws = wb.active
    for row_num in range(1, ws.max_row + 1):
        for col_num in range(1, ws.max_column + 1):
            cell = ws.cell(row=row_num, column=col_num)
            cell.alignment = Alignment(wrap_text=True)
    wb.save(output_file)


def create_workbook(course, video_flag=False):
    # Generate timestamp for the output file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Initialize Excel workbook and formatting
    wb = openpyxl.Workbook()
    ws = wb.active

    header_font = Font(bold=True)
    header_fill = PatternFill(start_color="D2B48C", end_color="D2B48C", fill_type="solid")
    header_alignment = Alignment(wrap_text=True)

    if video_flag:
        header = ["S.No.", "Page URL", "Page Number", "Section Name", "Page Heading", "Video URL", "Iframe URL","Track URL",
              "Has Captions", "Has Audio Description", "Has Transcript"]
        for col_num, header_title in enumerate(header, start=1):
            cell = ws.cell(row=1, column=col_num, value=header_title)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            if header_title not in ["S.No.", "Page Number", "Has Captions", "Has Audio Description", "Has Transcript"]:
                ws.column_dimensions[cell.column_letter].width = 50

        output_file = f"{timestamp}_{convert_to_filename(course)}_Video_report.xlsx"

    else:
        header = ["S.No.", "Page URL", "Page Number", "Section Name", "Page Heading", "Image URL", "Img AltText",
                "Img AltText Status", "Img AltText less than 255 char status", "Img AltText Length",
                "Long Description Required", "Long Description", "Long Description Status",
                "Alt Text Relevance Percentage", "Alt Text Relevance Reason", "Check for Irrelevant Text Result",
                "Check for Irrelevant Text Reason", "Check for Irrelevant Labels or Markings Result",
                "Check for Irrelevant Labels or Markings Reason", "Check for Incorrect Color References Result",
                "Image/Thumbnail"]
        for col_num, header_title in enumerate(header, start=1):
            cell = ws.cell(row=1, column=col_num, value=header_title)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            if header_title not in ["S.No.", "Page Number"]:
                ws.column_dimensions[cell.column_letter].width = 50

        output_file = f"{timestamp}_{convert_to_filename(course)}_Image_report.xlsx"

    
    
    # print("Saving outputfiles")
    wb.save(output_file)
    time.sleep(2)
    return wb, output_file
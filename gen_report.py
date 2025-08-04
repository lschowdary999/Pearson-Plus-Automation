import re
from openpyxl.styles import Font, PatternFill, Alignment
from workbook_helper import create_workbook



def evaluate_alt_text(text):
    # Define conditions for Pass or Fail
    if "all visible elements are described accurately" in text or "faithful representation of the image content" in text:
        return "Pass"
    elif "alt text correctly matches" in text or "alt text does not omit" in text or "alt text accurately describes " in text or "alt text provided matches the labels" in text:
        return "Pass"
    elif "omits some details" in text or "does not mention" in text:
        return "Fail"
    else:
        return "-"


def evaluate_color_references(text):
    # Define conditions for Pass or Fail
    if "correctly references the color" in text and "no other color references" in text:
        return "Pass"
    elif "references colors such as" in text and "not present in the image" in text:
        return "Fail"
    elif "are incorrect references" in text:
        return "Fail"
    elif "does not reference any colors" in text and "no incorrect color references" in text:
        return "Pass"
    elif "are no incorrect references" in text or "there is no discrepancy":
        return "Pass"
    else:
        return "-"

def gen_image_report(wb, output_file, video_urls, sno, current_url, page_number):
    """
    generates image report with scraped data
    :param wb: workbook object
    :param output_file: xlsx file name
    :param video_urls: dictionary of video urls
    :param sno: last updated s.no.
    :param current_url: current page url
    :param page_number: current page number
    :return: last s.no. and generated image report with scraped data
    """
    ws = wb.active
    data = []

    for j, url_string in enumerate(video_urls, start=1):
        sno += 1
        firstHeadingInPageText = "-"
        # try:
        #     firstHeadingInPageText = firstHeadingInPage.text
        # except:
        #     firstHeadingInPageText = "-"
        # if firstHeadingInPageFlag:
        #     firstHeadingInPageText = firstHeadingInPageText2

        altText = video_urls[url_string][1]
        get_score = video_urls[url_string][2]
        match = re.findall(r"(\d{1,3}%)", get_score)
        try:
            if match:
                score_match = match[-1]
            else:
                score_match = "-"
        except:
            score_match = "-"
        long_desc = video_urls[url_string][3]
        long_desc_score = video_urls[url_string][4]
        # match = re.findall(r"(\d{1,3}%)", long_desc_score)
        # try:
        #     if match:
        #         score_match2 = match[-1]
        #     else:
        #         score_match2 = "-"
        # except:
        #     score_match = "-"
        match = re.findall(r"(\d{1,3}% complete)", long_desc_score)
        if match:
            score_match2 = match[0].replace("complete", "")
        else:
            match = re.findall(r"(\d{1,3}%)", long_desc_score)
            try:
                if match:
                    score_match2 = match[0]
                else:
                    score_match2 = "-"
            except:
                score_match2 = "-"
            # #print(score_match2)
        long_desc_req = video_urls[url_string][5]
        if get_score == "":
            get_score = "-"

        row = [sno, current_url, page_number, video_urls[url_string][0], firstHeadingInPageText, url_string,
               altText,
               "Pass" if len(altText) > 0 else "Fail",
               "Pass" if len(altText) > 0 and len(altText) < 255 else "Fail",
               len(altText), long_desc_req, long_desc, "Fail" if long_desc == "-" else "Pass",
               score_match2, long_desc_score, "Pass" if "100%" in video_urls[url_string][6] else "Fail",
               video_urls[url_string][6], evaluate_alt_text(video_urls[url_string][7]),
               video_urls[url_string][7], video_urls[url_string][8]]

        ws.append(row)
        wb.save(output_file)

    return sno, output_file


def gen_video_report(wb, output_file, video_urls, sno, current_url, page_number):
    """
    generates video report with scraped data
    :param wb: workbook object
    :param output_file: xlsx file name
    :param video_urls: dictionary of video urls
    :param sno: last updated s.no.
    :param current_url: current page url
    :param page_number: current page number
    :return: last s.no. and generated video report with scraped data
    """
    ws = wb.active
    data = []

    for j, url_string in enumerate(video_urls, start=1):
        sno += 1
        firstHeadingInPageText = "-"
        # try:
        #     firstHeadingInPageText = firstHeadingInPage.text
        # except:
        #     firstHeadingInPageText = "-"
        # if firstHeadingInPageFlag:
        #     firstHeadingInPageText = firstHeadingInPageText2
        video_src = video_urls[url_string][1]
        frame_src = video_urls[url_string][2]
        track_info = video_urls[url_string][3]

        # Split the track info to extract captions, audio description, and transcript info
        track_parts = track_info.split('|')
        track_src = track_parts[0]

        has_captions = "No"
        has_audio_description = "No"
        has_transcript = "No"

        if len(track_parts) > 1:
            for part in track_parts[1:]:
                if part.startswith("Captions:"):
                    has_captions = "Yes" if part.endswith("True") else "No"
                elif part.startswith("AD:"):
                    has_audio_description = "Yes" if part.endswith("True") else "No"
                elif part.startswith("Transcript:"):
                    has_transcript = "Yes" if part.endswith("True") else "No"

        row = [sno, current_url, page_number, video_urls[url_string][0], firstHeadingInPageText,
                url_string,frame_src, track_src, has_captions, has_audio_description, has_captions]
        ws.append(row)
        wb.save(output_file)

    return sno, output_file
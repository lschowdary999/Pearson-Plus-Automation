llava_worker_address = 'http://216.48.176.240:40002'
llava_model_name = 'llava-v1.6-34b'

#xpaths
toc_xpath = r"/html/body/div[1]/div[2]/div[1]/div/div/div[1]/div/div[1]/div/ul/div[2]"
page_form_xpath = r"//input[@aria-label='Enter Page Number']"
page_number_xpath = "//div[@class='pageNumberBlock container']"
toc_button_class = "div[title='Table of contents']"


long_desc_class =  ['Long-desc-content','pearson-component longdesccontent', 'longdesccontent']
toc_div_class = "div.toc-container"


page_loop_delay = 4
pearson_plus_nav_button = "//button[.//span[text()='Pearson+']]"
pearson_hub_apps_dashboard = "https://hub.pearson.com/sites/my-stuff/SitePageModern/49152/applications-and-tools"

run_images_flow = True
run_videos_flow = False
run_ai_calls = False

run_url = "https://plus.pearson.com/products/0f53be33-1651-4ec1-96a5-40e51e09c124/pages/urn:pearson:entity:01b6d2dc-99b4-4c5a-8c54-2a2ee7119068?userPreferredType=read"

# RESUME FUNCTIONALITY
# Set to True to enable resume from specific URL/page
enable_resume = False

# Option 1: Resume from specific URL
resume_from_url = ""

# Option 2: Resume from page index (0-based, so page 14 = index 13)
resume_from_page_index = 0

# Option 3: Resume from page number (as displayed in the book)
resume_from_page_number = ""

# Skip pages before resume point (useful if you want to process only specific ranges)
skip_pages_before_resume = True

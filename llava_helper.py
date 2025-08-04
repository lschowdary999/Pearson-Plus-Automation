import json, requests

from config import llava_worker_address, llava_model_name, run_ai_calls

def llava_34b_API(image_base64, prompt_text):
    if not run_ai_calls:
        return ""

    model_name = llava_model_name
    worker_addr = llava_worker_address
    headers = {"User-Agent": "LLaVA Client"}
    # prompt = f'system\nAnswer the questions.user\n<image>\n{prompt_text}assistant'
    prompt = '<|im_start|>system\nAnswer the questions.<|im_end|><|im_start|>user\n<image>\n{}<|im_end|><|im_start|>assistant'.format(
        prompt_text)

    payload = {
        "model": model_name,
        "prompt": prompt,
        "temperature": float(0.1),
        "top_p": 0.5,
        "max_new_tokens": int(1024),
        "stop": '<|im_end|>',
        "num_beams": 7,
        "images": [image_base64]
    }
    # #print ([image_base64])
    response = requests.post(worker_addr + "/worker_generate_stream",
                             headers=headers, json=payload, stream=True, timeout=400)

    running_output = ""  # Initialize an empty string to hold the running output
    last_processed = ""  # Keep track of the last processed text to identify new content
    text = ""
    for chunk in response.iter_lines(decode_unicode=False, delimiter=b"\0"):
        if chunk:
            # #print (data["error_code"])
            data = json.loads(chunk.decode())
            # #print (data)
            # #print (data["error_code"])
            if data["error_code"] == 0:
                text = data["text"]
                # #print (text)

                # Remove the dialogue prompts
                text = text.replace(prompt, "")

                # Identify the new descriptive text
                if last_processed in text:
                    new_text = text.replace(last_processed, '', 1)
                else:
                    new_text = text

                # Update the running output and #print the new text
                running_output += new_text
                # #print(new_text, end='')

                last_processed = text  # Update the last processed text
            else:
                error_message = data["text"] + f" (error_code: {data['error_code']})"
                #print(error_message)
    # #print(text)
    return text
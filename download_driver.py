"""
Utility: Download correct msedgedriver.exe for the installed Edge version.
Uses system proxy settings (same as browser) to bypass AVD network restrictions.
"""
import urllib.request
import urllib.error
import zipfile
import os
import sys
import subprocess
import shutil

EDGE_VERSION = "147.0.3912.98"
DRIVER_FILENAME = "msedgedriver.exe"
ZIP_NAME = "edgedriver.zip"

# All known download URLs for Edge WebDriver 147
URLS_TO_TRY = [
    # Primary CDN
    f"https://msedgedriver.azureedge.net/{EDGE_VERSION}/edgedriver_win64.zip",
    # Alternative blob storage (DNS resolves from AVD)
    f"https://msedgewebdriverstorage.blob.core.windows.net/edgewebdriver/{EDGE_VERSION}/edgedriver_win64.zip",
    # Windows 64-bit specific
    f"https://msedgedriver.azureedge.net/{EDGE_VERSION}/edgedriver_win64.zip",
]

def get_system_opener():
    proxy_handler = urllib.request.ProxyHandler(urllib.request.getproxies())
    auth_handler = urllib.request.HTTPBasicAuthHandler()
    opener = urllib.request.build_opener(proxy_handler, auth_handler)
    opener.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')]
    return opener

def try_download(url, dest):
    opener = get_system_opener()
    print("  Trying: " + url)
    try:
        with opener.open(url, timeout=30) as response:
            total = int(response.headers.get('Content-Length', 0))
            downloaded = 0
            with open(dest, 'wb') as f:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
            print("  [OK] Downloaded successfully (" + str(downloaded) + " bytes)")
        return True
    except Exception as e:
        print("  [FAIL] " + str(e))
        if os.path.exists(dest):
            os.remove(dest)
        return False

def extract_driver(zip_path, dest_exe):
    print("Extracting " + DRIVER_FILENAME + " from zip...")
    with zipfile.ZipFile(zip_path, 'r') as zf:
        matches = [n for n in zf.namelist() if n.endswith('msedgedriver.exe')]
        if not matches:
            raise FileNotFoundError("msedgedriver.exe not found inside zip!")
        zf.extract(matches[0], path='_driver_tmp')
        extracted_path = os.path.join('_driver_tmp', matches[0])
        os.replace(extracted_path, dest_exe)
    os.remove(zip_path)
    shutil.rmtree('_driver_tmp', ignore_errors=True)
    print("[OK] msedgedriver.exe replaced successfully!")

def verify_driver(exe_path):
    try:
        result = subprocess.run(
            ['powershell', '-Command', f'(Get-Item "{exe_path}").VersionInfo.FileVersion'],
            capture_output=True, text=True, timeout=5
        )
        version = result.stdout.strip()
        print("[OK] Driver version: " + version)
        return version.startswith("147")
    except Exception as e:
        print("[WARN] Could not verify: " + str(e))
        return False

if __name__ == "__main__":
    print("=" * 55)
    print("Edge WebDriver Downloader (target: " + EDGE_VERSION + ")")
    print("=" * 55)

    success = False
    for url in URLS_TO_TRY:
        if try_download(url, ZIP_NAME):
            success = True
            break

    if not success:
        print("\n[FAILED] All download URLs failed.")
        print("\nMANUAL STEPS:")
        print("1. Open Microsoft Edge browser on this AVD")
        print("2. Go to: https://developer.microsoft.com/en-us/microsoft-edge/tools/webdriver/")
        print("3. Download version " + EDGE_VERSION + " -> Windows x64")
        print("4. Extract zip, copy msedgedriver.exe to:")
        print("   " + os.path.abspath(DRIVER_FILENAME))
        sys.exit(1)

    extract_driver(ZIP_NAME, DRIVER_FILENAME)
    ok = verify_driver(DRIVER_FILENAME)
    if ok:
        print("\n[DONE] Driver is ready. Run main.py now.")
    else:
        print("\n[WARN] Driver replaced but version check inconclusive. Try running main.py.")

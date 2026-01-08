from utils.browser.browser_manager import SyncBrowserManager

with SyncBrowserManager() as bm:
    context = bm.create_context()
    page = context.new_page()
    page.goto("http://192.168.3.201:5088")
    page.wait_for_timeout(30000)
    context.storage_state(path="../resources/storage/admin.json")

    page.close()
    context.close()
    bm.stop()
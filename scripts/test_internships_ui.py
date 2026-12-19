"""Exercise real ACPs with synthetic content in a temporary calendar database."""

import os
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright, expect
from run_internships import stack


def check(page, base):
    page.on("pageerror", lambda e: print("Page error", e))
    page.on("response", lambda r: print(r.status, r.url) if r.status >= 400 else None)
    writes = []
    page.on("request", lambda r: writes.append(r.url) if r.method == "PUT" and "/contents/" in r.url else None)
    page.set_default_timeout(60000)
    expect.set_options(timeout=15000)
    page.goto(base, wait_until="domcontentloaded")
    for enabled in [True, False]:
        page.locator(".settings-entry").click()
        toggle = page.get_by_role("switch", name="实习抓手")
        expect(toggle).to_be_enabled()
        assert toggle.is_checked() == enabled
        toggle.click()
        page.locator(".settings-footer .btn-primary").click()
        expect(page.locator(".settings-overlay")).to_be_hidden()
        page.reload(wait_until="domcontentloaded")
        if enabled:
            page.locator(".chat-button img").click()
            expect(page.locator(".intern-start")).to_have_count(0)
            page.reload()
    print("PASS: default on, disabled and re-enabled across reloads")
    page.locator(".chat-button img").click()
    page.locator(".intern-start button").first.click()
    entry = page.locator(".text-input")
    entry.press("Enter")
    result = page.locator(".internship-result").first
    try:
        result.wait_for(timeout=75000)
        expect(result).to_contain_text("北京招大模型预训练实习生")
        expect(result).to_contain_text("近 14 天")
        expect(result).to_contain_text("演示数据")
        result.locator(".trace summary").click()
        expect(result).to_contain_text("ADP internship.collect")
        expect(result).to_contain_text("completed")
        result.locator(".trace summary").click()
        if os.getenv("FLOW_SCREENSHOT"):
            page.locator(".chat-panel").screenshot(path=os.environ["FLOW_SCREENSHOT"])
        result.locator(".actions button").click()
        expect(result).to_contain_text("已加入每日待办")
        result.locator(".save").click()
        expect(result.locator(".save")).to_have_text("打开文档")
        result.locator(".save").click()
        expect(page.locator(".tiptap").first).to_contain_text("北京招大模型预训练实习生")
        page.reload()
        expect(page.locator(".tiptap").first).to_contain_text("北京招大模型预训练实习生")
        assert not writes, "Loading a document triggered an unexpected write"
        page.locator('a[href="/TodoList"]').click()
        expect(page.locator("body")).to_contain_text("投递跟进")
        page.locator(".chat-button img").click()
        entry.fill("/实习精筛 北京 大模型预训练实习，优先发论文")
        entry.press("Enter")
        screened = page.locator(".internship-result").last
        expect(screened).to_contain_text("ADP internship.search", timeout=15000)
        expect(screened).to_contain_text("示例实验室 · 大模型预训练实习生")
        print("PASS: collect, trace, follow-up, save, open, reload, todo and search")
    except Exception:
        print(page.locator("body").inner_text()[-800:])
        raise


if __name__ == "__main__":
    with TemporaryDirectory() as data:
        os.environ["FLOWCALENDAR_DATA_DIR"] = data
        os.environ.update(FLOW_API_PORT="15000", FLOW_WEB_PORT="15173")
        with stack(live=False), sync_playwright() as pw:
            browser = pw.chromium.launch(channel=os.getenv("FLOW_BROWSER") or None)
            try:
                check(browser.new_page(viewport={"width": 1320, "height": 850}), "http://localhost:15173/")
            finally:
                browser.close()

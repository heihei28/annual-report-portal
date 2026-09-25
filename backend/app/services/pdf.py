from fastapi import HTTPException


def html_to_pdf(html: str) -> bytes:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            pdf = page.pdf(format="A4", print_background=True,
                           margin={"top": "16mm", "bottom": "16mm", "left": "14mm", "right": "14mm"})
            browser.close()
            return pdf
    except Exception as e:
        raise HTTPException(
            500,
            "PDF engine failed. Run `playwright install chromium` in the backend venv and restart. "
            f"Details: {str(e)[:200]}",
        )
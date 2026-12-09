from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path("./.browser_profile").resolve()
TARGETS = [
    "https://www.instagram.com/",
    "https://www.facebook.com/",
    "https://www.linkedin.com/login",
    "https://accounts.google.com/",
]

def main():
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--start-maximized",
        ]
        try:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR),
                channel="chrome",
                headless=False,
                args=launch_args,
                no_viewport=True,
            )
        except Exception:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR),
                headless=False,
                args=launch_args,
                no_viewport=True,
            )

        page = context.pages[0] if context.pages else context.new_page()
        page.goto(TARGETS[0])
        for url in TARGETS[1:]:
            tab = context.new_page()
            tab.goto(url)

        print("Silakan login manual di seluruh tab yang dibutuhkan.")
        input("Jika semua akun sudah berhasil login, tekan ENTER di terminal ini untuk menyimpan sesi...")
        context.close()
        print(f"Sesi tersimpan di: {PROFILE_DIR}")

if __name__ == "__main__":
    main()
"""
X (Twitter) Post Scheduler - With Checkpoint/Resume Support
"""
from playwright.sync_api import sync_playwright
import time
import os
import random
import json
from datetime import datetime, timedelta

# ─── CONFIG ──────────────────────────────────────────────────────────────────
IMAGE_PATH = r"C:\Users\tej\Downloads\allwebapp\4kvideo\4k.png"
SESSION_DIR = os.path.join(os.path.dirname(__file__), "x_session")
CHECKPOINT_FILE = os.path.join(os.path.dirname(__file__), "checkpoint.json")

def generate_posts(start_date: str, total_days: int):
    posts = []
    start = datetime.strptime(start_date, "%Y-%m-%d")
    for i in range(total_days):
        d = start + timedelta(days=i)
        posts.append({
            "id": i + 1,
            "text": f"Day {i+10}: converting videos to 4k\nShall i make it?\nhttps://chromewebstore.google.com/detail/video-upscaler-pro/lijbokomijjofiiikklobnbhfpaglehg?authuser=0&hl=en",
            "image_path": IMAGE_PATH,
            "schedule": {
                "month": str(d.month),
                "day": str(d.day),
                "year": str(d.year),
                "hour": "10",
                "minute": "0",
                "ampm": "am"
            }
        })
    return posts

POSTS = generate_posts("2026-05-27", 150)

def load_checkpoint() -> dict:
    """Load existing checkpoint or create a fresh one."""
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, "r") as f:
            cp = json.load(f)
        print(f"📂 Checkpoint found — resuming from post #{cp['next_index'] + 1}")
        print(f"   ✅ Already done : {cp['success']} post(s)")
        print(f"   ❌ Previously failed : {cp['failed']}")
        print(f"   🕒 Session started  : {cp['session_started']}")
        return cp
    else:
        cp = {
            "session_started": datetime.now().isoformat(timespec="seconds"),
            "next_index": 0,      # next post index to process (0-based)
            "success": 0,
            "failed": [],         # list of 1-based post IDs that failed
            "completed_ids": []   # 1-based post IDs that succeeded
        }
        _save_checkpoint(cp)
        print("🆕 No checkpoint found — starting fresh.")
        return cp

def _save_checkpoint(cp: dict):
    """Persist checkpoint to disk atomically."""
    tmp = CHECKPOINT_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cp, f, indent=2)
    os.replace(tmp, CHECKPOINT_FILE)

def mark_success(cp: dict, post_id: int, next_index: int):
    cp["success"] += 1
    cp["completed_ids"].append(post_id)
    cp["next_index"] = next_index
    cp["last_updated"] = datetime.now().isoformat(timespec="seconds")
    _save_checkpoint(cp)

def mark_failed(cp: dict, post_id: int, next_index: int):
    cp["failed"].append(post_id)
    cp["next_index"] = next_index
    cp["last_updated"] = datetime.now().isoformat(timespec="seconds")
    _save_checkpoint(cp)

def clear_checkpoint():
    """Delete checkpoint after a fully successful run."""
    if os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)
        print("🗑️  Checkpoint cleared (all posts done).")

def print_status(cp: dict, total: int):
    remaining = total - cp["next_index"]
    print("\n" + "─" * 50)
    print(f"📊 STATUS  |  Total: {total}  |  Done: {cp['success']}  |  Remaining: {remaining}  |  Failed: {len(cp['failed'])}")
    if cp["failed"]:
        print(f"   ⚠️  Failed post IDs: {cp['failed']}")
    print("─" * 50 + "\n")

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def human_delay(min_sec=1.5, max_sec=4.0):
    time.sleep(random.uniform(min_sec, max_sec))

def open_compose_box(page):
    page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=60000)
    human_delay(2, 4)

    compose_selectors = [
        '[data-testid="SideNav_NewTweet_Button"]',
        'a[href="/compose/post"]',
        '[aria-label="Post"]',
        '[data-testid="tweetButton"]'
    ]

    for sel in compose_selectors:
        try:
            btn = page.locator(sel).first
            btn.wait_for(state="visible", timeout=8000)
            btn.click()
            page.wait_for_selector('[data-testid="tweetTextarea_0"]', timeout=15000)
            print("✅ Compose box opened")
            human_delay()
            return True
        except:
            continue
    raise Exception("Could not open compose box")

def type_post_text(page, text: str):
    textarea = page.locator('[data-testid="tweetTextarea_0"]').first
    textarea.click()
    human_delay(0.5, 1)
    textarea.fill("")
    page.keyboard.type(text, delay=random.randint(20, 60))
    print("✅ Text typed")

def attach_image(page, image_path: str):
    if not os.path.exists(image_path):
        print("⚠️ Image not found")
        return

    page.evaluate("""
        const inputs = document.querySelectorAll('input[type="file"]');
        inputs.forEach(input => {
            input.style.display = 'block';
            input.style.opacity = '1';
            input.style.visibility = 'visible';
        });
    """)

    file_input = page.locator('input[type="file"]').last
    file_input.set_input_files(image_path)

    page.wait_for_selector('[data-testid="attachments"]', timeout=20000)
    print(f"✅ Image attached: {os.path.basename(image_path)}")
    human_delay(2, 3)

def set_schedule(page, s: dict):
    try:
        schedule_btn = page.locator(
            '[data-testid="scheduleOption"], button[aria-label*="Schedule"], [role="button"] svg path[d*="calendar"]'
        ).first
        schedule_btn.click()
        print("📅 Schedule modal opened")
    except:
        page.get_by_text("Schedule", exact=False).first.click()

    human_delay(1.5, 3)

    def select_dropdown(label_text, value):
        for _ in range(3):
            try:
                selects = page.locator("select")
                for i in range(selects.count()):
                    sel = selects.nth(i)
                    labelled = sel.get_attribute("aria-labelledby")
                    if labelled:
                        label = page.locator(f"#{labelled}").inner_text(timeout=2000)
                        if label_text.lower() in label.lower():
                            sel.select_option(value)
                            return
            except:
                pass
            human_delay(0.5)
        print(f"⚠️ Could not set {label_text} to {value}")

    select_dropdown("Month", s["month"])
    select_dropdown("Day", s["day"])
    select_dropdown("Year", s["year"])
    select_dropdown("Hour", s["hour"])
    select_dropdown("Minute", s["minute"])
    select_dropdown("AM/PM", s["ampm"])

    page.locator('[data-testid="scheduledConfirmationPrimaryAction"]').first.click()
    print(f"✅ Scheduled for {s['month']}/{s['day']}/{s['year']} {s['hour']}:{s['minute']} {s['ampm']}")
    human_delay()

def submit_post(page):
    post_btn = page.locator('[data-testid="tweetButtonInline"], [data-testid="tweetButton"]').first
    post_btn.wait_for(state="visible", timeout=10000)
    post_btn.click()
    print("🚀 Post submitted!")
    page.wait_for_selector('[data-testid="tweetTextarea_0"]', state="hidden", timeout=15000)

# ─── MAIN ────────────────────────────────────────────────────────────────────

def main():
    if not os.path.exists(SESSION_DIR):
        print("❌ No session found. Run login manager first.")
        return

    # ── Load or create checkpoint ──────────────────────────────────────────
    cp = load_checkpoint()
    start_from = cp["next_index"]

    if start_from >= len(POSTS):
        print("🎉 All posts already completed! Delete checkpoint.json to restart.")
        return

    remaining_posts = POSTS[start_from:]
    print_status(cp, len(POSTS))

    os.makedirs("errors", exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            SESSION_DIR,
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
            viewport={"width": 1280, "height": 900},
            ignore_https_errors=True,
        )

        page = context.pages[0] if context.pages else context.new_page()

        page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=60000)
        human_delay(3)
        if "login" in page.url or "i/flow" in page.url:
            print("❌ Session expired. Re-login.")
            context.close()
            return

        print(f"✅ Logged in. Processing {len(remaining_posts)} remaining post(s)...\n")

        for local_i, post in enumerate(remaining_posts):
            global_index = start_from + local_i          # 0-based absolute index
            post_number  = global_index + 1              # 1-based for display
            post_id      = post["id"]

            print(f"[{post_number}/{len(POSTS)}] Processing post ID {post_id}...")

            try:
                open_compose_box(page)
                type_post_text(page, post["text"])
                attach_image(page, post["image_path"])
                set_schedule(page, post["schedule"])
                submit_post(page)

                # ✅ Save success checkpoint IMMEDIATELY after each post
                mark_success(cp, post_id, next_index=global_index + 1)
                print(f"💾 Checkpoint saved — {cp['success']} done, {len(POSTS) - (global_index + 1)} remaining.")

                delay = random.uniform(8, 15)
                print(f"⏳ Waiting {delay:.1f}s before next...\n")
                time.sleep(delay)

            except Exception as e:
                print(f"❌ Failed post {post_number} (ID {post_id}): {e}")
                try:
                    page.screenshot(path=f"./errors/error_post_{post_number}.png")
                except:
                    pass
                try:
                    page.keyboard.press("Escape")
                    page.goto("https://x.com/home", wait_until="domcontentloaded")
                except:
                    pass

                # ❌ Save failure checkpoint and SKIP to next post
                mark_failed(cp, post_id, next_index=global_index + 1)
                time.sleep(5)

        context.close()

    # ── Final summary ──────────────────────────────────────────────────────
    print("\n" + "=" * 50)
    print(f"✅ Success  : {cp['success']}")
    print(f"❌ Failed   : {cp['failed'] or 'None'}")
    print(f"📅 Started  : {cp['session_started']}")
    print(f"🕒 Finished : {datetime.now().isoformat(timespec='seconds')}")
    print("=" * 50)

    if not cp["failed"] and cp["next_index"] >= len(POSTS):
        clear_checkpoint()
    else:
        print(f"\n⚠️  Run the script again to retry {len(cp['failed'])} failed post(s).")
        print(f"   Checkpoint saved at: {CHECKPOINT_FILE}")

if __name__ == "__main__":
    main()

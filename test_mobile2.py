import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://m.bilinovel.com/",
})

BASE = "https://m.bilinovel.com"

def test_rank_urls():
    print("=" * 50)
    print("排行榜URL测试")
    print("=" * 50)
    urls = [
        f"{BASE}/rank.html",
        f"{BASE}/top.html",
        f"{BASE}/rank/weekvisit.html",
        f"{BASE}/rank/weekvisit/1.html",
        f"{BASE}/top/weekvisit/1.html",
        f"{BASE}/ranking",
        f"{BASE}/ranking.html",
    ]
    for url in urls:
        try:
            r = s.get(url, timeout=10, allow_redirects=True)
            soup = BeautifulSoup(r.text, "html.parser")
            items = soup.select("li, .item, .book-li")
            has_content = len(items) > 5
            print(f"  [{r.status_code}] {url.replace(BASE, '')} - {len(items)}条 - {'有内容' if has_content else '无'}")
        except Exception as e:
            print(f"  [ERR] {url.replace(BASE, '')} - {e}")

def test_search_urls():
    print()
    print("=" * 50)
    print("搜索URL测试")
    print("=" * 50)
    urls = [
        (f"{BASE}/search?keyword=刀剑神域", "GET query"),
        (f"{BASE}/search.html?keyword=刀剑神域", "GET .html"),
        (f"{BASE}/search/刀剑神域", "GET path"),
        (f"{BASE}/s?q=刀剑神域", "GET /s?q="),
    ]
    for url, desc in urls:
        try:
            r = s.get(url, timeout=10, allow_redirects=True)
            soup = BeautifulSoup(r.text, "html.parser")
            items = soup.select("li, .item, .book-li")
            print(f"  [{r.status_code}] {desc} - {len(items)}条 - {r.url}")
        except Exception as e:
            print(f"  [ERR] {desc} - {e}")

    # 试试POST
    print()
    print("  POST搜索测试:")
    try:
        r = s.post(f"{BASE}/search.php", data={"searchkey": "刀剑神域"}, timeout=10)
        print(f"  [{r.status_code}] POST search.php")
    except Exception as e:
        print(f"  [ERR] POST search.php - {e}")

def test_categories():
    print()
    print("=" * 50)
    print("分类/标签页测试")
    print("=" * 50)
    # 试试文库分类
    urls = [
        f"{BASE}/fenlei/1.html",
        f"{BASE}/category/1.html",
        f"{BASE}/wenku/",
        f"{BASE}/list/1.html",
    ]
    for url in urls:
        try:
            r = s.get(url, timeout=10, allow_redirects=True)
            soup = BeautifulSoup(r.text, "html.parser")
            items = soup.select("li, .item, .book-li")
            print(f"  [{r.status_code}] {url.replace(BASE, '')} - {len(items)}条")
        except Exception as e:
            print(f"  [ERR] {url.replace(BASE, '')} - {e}")

def test_chapter_content_pagination():
    print()
    print("=" * 50)
    print("章节内容 - 多页测试")
    print("=" * 50)
    # 找一个有内容的章节（非插图）
    r = s.get(f"{BASE}/novel/3765/catalog", timeout=15)
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")
    chapters = soup.select(".jsChapter a")
    # 找一个长一点的章节（第三章之类）
    target_chapter = None
    for c in chapters:
        title = c.get_text(strip=True)
        if "章" in title and "第" in title:
            target_chapter = c
            break

    if target_chapter:
        href = target_chapter["href"]
        chapter_url = f"{BASE}{href}"
        print(f"测试章节: {target_chapter.get_text(strip=True)}")
        print(f"URL: {chapter_url}")

        r2 = s.get(chapter_url, timeout=15)
        r2.encoding = "utf-8"
        soup2 = BeautifulSoup(r2.text, "html.parser")

        content = soup2.select_one("#acontent")
        print(f"内容长度: {len(content.get_text(strip=True)) if content else 0}")

        # 检查是否有分页
        print()
        print("=== 分页按钮 ===")
        pages = soup2.select(".chapterpages a, .pagination a, .pages a")
        for p in pages:
            print(f"  {p.get_text(strip=True)} -> {p.get('href', '')}")

        # 检查JS中的分页信息
        import re
        for pattern in [r"pageCount\s*=\s*(\d+)", r"total_pages\s*=\s*(\d+)", r"max_page\s*=\s*(\d+)"]:
            m = re.search(pattern, r2.text)
            if m:
                print(f"  JS分页: {pattern} = {m.group(1)}")

if __name__ == "__main__":
    test_rank_urls()
    test_search_urls()
    test_categories()
    test_chapter_content_pagination()

import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Cookie": "night=0"
})

BASE = "https://m.bilinovel.com"

def test_novel_info():
    print("=" * 50)
    print("移动端 - 小说详情页")
    print("=" * 50)
    r = s.get(f"{BASE}/novel/3765.html", timeout=15)
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")

    title = soup.select_one(".book-title")
    print(f"标题: {title.get_text(strip=True) if title else 'N/A'}")

    author = soup.select_one(".book-rand-a span")
    print(f"作者: {author.get_text(strip=True) if author else 'N/A'}")

    cover = soup.select_one(".book-layout img")
    print(f"封面: {cover['src'] if cover else 'N/A'}")

    tags = soup.select(".book-cell .book-meta span em")
    print(f"标签: {[t.get_text(strip=True) for t in tags]}")

    publisher = soup.select_one(".tag-small.orange")
    print(f"文库: {publisher.get_text(strip=True) if publisher else 'N/A'}")

    status_el = soup.select(".book-cell .book-meta")
    if len(status_el) >= 2:
        print(f"状态: {status_el[1].get_text(strip=True)}")

    desc = soup.select_one("#bookSummary content")
    print(f"简介长度: {len(desc.get_text(strip=True)) if desc else 0}")

def test_catalog():
    print()
    print("=" * 50)
    print("移动端 - 目录页")
    print("=" * 50)
    r = s.get(f"{BASE}/novel/3765/catalog", timeout=15)
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")

    lis = soup.select(".volume-chapters>li")
    print(f"目录项数: {len(lis)}")

    volumes = []
    current_volume = None
    for li in lis[:30]:
        classes = li.get("class", [])
        if "chapter-bar" in classes:
            current_volume = li.get_text(strip=True)
            volumes.append((current_volume, []))
            print(f"\n[卷] {current_volume}")
        elif "volume-cover" in classes:
            img = li.select_one("img")
            if img and volumes:
                print(f"  封面: {img.get('src', 'N/A')}")
        elif "jsChapter" in classes:
            link = li.select_one("a")
            if link and volumes:
                title = link.get_text(strip=True)
                href = link.get("href", "")
                volumes[-1][1].append((title, href))
                if len(volumes[-1][1]) <= 3:
                    print(f"  - {title} -> {href}")

    print(f"\n总分卷数: {len(volumes)}")
    for i, (name, chs) in enumerate(volumes):
        print(f"  卷{i+1}: {name} ({len(chs)}章)")

def test_chapter():
    print()
    print("=" * 50)
    print("移动端 - 章节内容页")
    print("=" * 50)
    # 先从目录拿第一个章节
    r = s.get(f"{BASE}/novel/3765/catalog", timeout=15)
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")
    first_chapter = soup.select_one(".jsChapter a")
    if first_chapter:
        href = first_chapter["href"]
        chapter_url = f"{BASE}{href}"
        print(f"第一章URL: {chapter_url}")

        r2 = s.get(chapter_url, timeout=15)
        r2.encoding = "utf-8"
        soup2 = BeautifulSoup(r2.text, "html.parser")

        title = soup2.select_one("#atitle")
        print(f"章节标题: {title.get_text(strip=True) if title else 'N/A'}")

        content = soup2.select_one("#acontent, .bcontent")
        if content:
            text = content.get_text(strip=True, separator="\n")
            print(f"内容长度: {len(text)}")
            print(f"前200字: {text[:200]}")
        else:
            print("未找到内容元素")

        # 检查翻页
        print()
        print("=== 翻页信息 ===")
        import re
        match = re.search(r"url_previous:'(.*?)',url_next:'(.*?)'", r2.text)
        if match:
            print(f"上一页/章: {match.group(1)}")
            print(f"下一页/章: {match.group(2)}")

        footlinks = soup2.select("#footlink a")
        for a in footlinks:
            print(f"  {a.get_text(strip=True)}")

def test_search():
    print()
    print("=" * 50)
    print("移动端 - 搜索")
    print("=" * 50)
    r = s.get(f"{BASE}/search", params={"keyword": "刀剑神域"}, timeout=15)
    print(f"搜索状态: {r.status_code}")
    if r.status_code == 200:
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        items = soup.select(".book-li, .book-item, .search-item, .item")
        print(f"搜索结果: {len(items)}条")
        if items:
            for item in items[:5]:
                title = item.select_one(".book-name, .title, a")
                print(f"  {title.get_text(strip=True) if title else 'N/A'}")

def test_rank():
    print()
    print("=" * 50)
    print("移动端 - 排行榜")
    print("=" * 50)
    r = s.get(f"{BASE}/rank/weekvisit/1.html", timeout=15)
    print(f"排行榜状态: {r.status_code}")
    if r.status_code == 200:
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        items = soup.select(".rank-list li, .rank-item, .book-li")
        print(f"排行榜条目: {len(items)}条")
        if items:
            for item in items[:5]:
                title = item.select_one(".book-name, .title, a")
                print(f"  {title.get_text(strip=True) if title else 'N/A'}")

if __name__ == "__main__":
    test_novel_info()
    test_catalog()
    test_chapter()
    test_search()
    test_rank()

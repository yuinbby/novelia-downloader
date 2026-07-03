import requests
from bs4 import BeautifulSoup

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
})

def test_novel_info():
    r = s.get("https://www.linovelib.com/novel/3765.html", timeout=15)
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "html.parser")

    print("=" * 50)
    print("小说详情页结构")
    print("=" * 50)

    # 封面
    img = soup.select_one(".book-img img, .book-cover img, .cover img")
    print(f"封面: {img['src'] if img else 'N/A'}")

    # 标题
    title = soup.select_one("h1, .book-title, .title")
    print(f"标题: {title.get_text(strip=True) if title else 'N/A'}")

    # 作者
    author = soup.select_one(".author, .book-author")
    print(f"作者: {author.get_text(strip=True) if author else 'N/A'}")

    # 简介
    intro = soup.select_one(".book-info, .intro, .summary")
    print(f"简介长度: {len(intro.get_text(strip=True)) if intro else 0}")

    print()
    print("=== 目录结构 ===")
    # 查找所有章节链接
    links = soup.select('a[href*="/novel/3765/"]')
    print(f"章节链接数: {len(links)}")

    # 查找可能的分卷容器
    print()
    print("=== 可能的分卷容器 ===")
    for sel in [".book-html-box", ".catalog", ".book-list", ".volume-list",
                ".chapter-list", ".volume-box", ".book-catalog"]:
        e = soup.select_one(sel)
        if e:
            print(f"  {sel}: 存在, 子元素 {len(e.find_all())}")
            # 打印前200字符
            print(f"    内容预览: {e.get_text(strip=True)[:100]}")

    print()
    print("=== book-html-box 详细 ===")
    box = soup.select_one(".book-html-box")
    if box:
        for child in box.children:
            if hasattr(child, 'name') and child.name:
                classes = child.get('class', [])
                text = child.get_text(strip=True)[:30]
                print(f"  <{child.name} class='{classes}'> {text}")

def test_search():
    print()
    print("=" * 50)
    print("搜索测试")
    print("=" * 50)
    # 尝试搜索
    r = s.get("https://www.linovelib.com/search.html", params={"searchkey": "刀剑神域"}, timeout=15)
    r.encoding = "utf-8"
    print(f"搜索页状态: {r.status_code}")
    soup = BeautifulSoup(r.text, "html.parser")
    items = soup.select(".item, .book-item, .search-item, .rank_d_list")
    print(f"搜索结果数: {len(items)}")
    if items:
        for item in items[:3]:
            title = item.select_one("a")
            print(f"  {title.get_text(strip=True) if title else 'N/A'}")

def test_rank_types():
    print()
    print("=" * 50)
    print("排行榜类型测试")
    print("=" * 50)
    rank_types = ["weekvisit", "monthvisit", "allvisit", "weekvote", "allvote", "postdate", "size"]
    for rt in rank_types:
        try:
            url = f"https://www.linovelib.com/top/{rt}/1.html"
            r = s.get(url, timeout=10)
            soup = BeautifulSoup(r.text, "html.parser")
            items = soup.select("div.rank_d_list")
            print(f"  {rt}: {r.status_code}, {len(items)}条")
        except Exception as e:
            print(f"  {rt}: 错误 - {e}")

if __name__ == "__main__":
    test_novel_info()
    test_search()
    test_rank_types()

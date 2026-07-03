from novel_spider import NovelSpider


def test_parse_url():
    spider = NovelSpider()
    test_cases = [
        "https://n.novelia.cc/novel/syosetu/n2267be",
        "https://n.novelia.cc/novel/syosetu/n2267be/",
        "n.novelia.cc/novel/syosetu/n2267be?test=1",
    ]
    print("=== URL解析测试 ===")
    for url in test_cases:
        site, nid = spider.parse_novel_url(url)
        print(f"  {url} -> site={site}, id={nid}")
    print()


def test_download_url():
    spider = NovelSpider()
    from novel_spider import NovelInfo
    info = NovelInfo()
    info.novel_id = "n2267be"
    info.site = "syosetu"
    info.title_zh = "Re：从零开始的异世界生活"
    info.title_jp = "Ｒｅ：ゼロから始める異世界生活"

    print("=== 下载URL测试 ===")
    url_jp, fn_jp = spider.build_download_url(info, mode="jp")
    print(f"  原文下载URL: {url_jp}")
    print(f"  文件名: {fn_jp}")
    print()

    url_zh, fn_zh = spider.build_download_url(info, mode="zh-jp")
    print(f"  机翻下载URL: {url_zh}")
    print(f"  文件名: {fn_zh}")
    print()


def test_download_manager():
    print("=== 下载管理器测试 ===")
    spider = NovelSpider(download_dir="test_downloads")
    print(f"  下载目录: {spider.download_dir}")
    print(f"  记录文件: {spider.download_manager.record_file}")
    print(f"  记录数: {len(spider.download_manager.records)}")
    print()


if __name__ == "__main__":
    print("运行基本功能测试...")
    print()
    test_parse_url()
    test_download_url()
    test_download_manager()
    print("所有测试完成！")

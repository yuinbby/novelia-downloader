import sys
import os
from novel_spider import NovelSpider


def main():
    if len(sys.argv) < 2:
        print("用法:")
        print("  python main_cli.py <小说URL> [选项]")
        print()
        print("选项:")
        print("  --mode=jp          仅下载原文")
        print("  --mode=zh-jp       仅下载机翻双语版")
        print("  --mode=bilingual   双语版（默认）")
        print("  --format=epub      文件格式 epub/txt（默认epub）")
        print("  --dir=downloads    下载目录（默认downloads）")
        print("  --no-skip          不跳过已下载的文件")
        print()
        print("示例:")
        print("  python main_cli.py https://n.novelia.cc/novel/syosetu/n2267be")
        print("  python main_cli.py https://n.novelia.cc/novel/syosetu/n2267be --mode=bilingual")
        return

    url = sys.argv[1]
    mode = "bilingual"
    file_format = "epub"
    download_dir = "downloads"
    skip_existing = True

    for arg in sys.argv[2:]:
        if arg.startswith("--mode="):
            mode = arg.split("=", 1)[1]
        elif arg.startswith("--format="):
            file_format = arg.split("=", 1)[1]
        elif arg.startswith("--dir="):
            download_dir = arg.split("=", 1)[1]
        elif arg == "--no-skip":
            skip_existing = False

    spider = NovelSpider(download_dir=download_dir)

    try:
        print(f"正在加载小说信息: {url}")
        info = spider.get_novel_info(url)
        print(f"标题: {info.title_zh or info.title_jp}")
        print(f"作者: {', '.join(info.authors)}")
        print(f"总章节: {info.total_chapters}")
        print()

        def on_progress(percent, msg):
            sys.stdout.write(f"\r[{percent:3d}%] {msg}")
            sys.stdout.flush()
            if percent == 100:
                print()

        if mode == "bilingual":
            print("开始下载双语版...")
            results = spider.download_bilingual(
                info,
                file_type=file_format,
                skip_existing=skip_existing,
                progress_callback=on_progress
            )
            print()
            print("下载完成:")
            for m, r in results.items():
                name = {"jp": "原文", "zh-jp": "机翻双语"}.get(m, m)
                status = "已跳过" if r["skipped"] else "已下载"
                print(f"  {name}: {status} -> {r['path']}")
        else:
            mode_name = {"jp": "原文", "zh-jp": "机翻双语"}.get(mode, mode)
            print(f"开始下载{mode_name}...")
            filepath, skipped = spider.download_novel(
                info,
                mode=mode,
                file_type=file_format,
                skip_existing=skip_existing,
                progress_callback=on_progress
            )
            print()
            status = "已跳过" if skipped else "已下载"
            print(f"{mode_name}: {status} -> {filepath}")

    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        spider.close()


if __name__ == "__main__":
    main()

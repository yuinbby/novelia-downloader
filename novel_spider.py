import re
import os
import json
import hashlib
import time
from urllib.parse import urlencode
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup


BASE_URL = "https://n.novelia.cc"
AUTH_URL = "https://auth.novelia.cc"
API_NOVEL = "/api/novel/{site}/{novel_id}"
API_DOWNLOAD = "/api/novel/{site}/{novel_id}/file"
API_SEARCH = "/api/novel"
API_LOGIN = "/api/v1/auth/login"
API_REFRESH = "/api/v1/auth/refresh"

MAX_RETRIES = 3
RETRY_BACKOFF = 2


class SearchResultItem:
    def __init__(self):
        self.provider_id = ""
        self.novel_id = ""
        self.title_jp = ""
        self.title_zh = ""
        self.type = ""
        self.attentions = []
        self.keywords = []
        self.total = 0
        self.jp_count = 0
        self.youdao_count = 0
        self.gpt_count = 0
        self.sakura_count = 0
        self.update_at = 0

    def display_name(self):
        if self.title_zh:
            return f"{self.title_zh} ({self.title_jp})"
        return self.title_jp

    def novel_url(self):
        return f"{BASE_URL}/novel/{self.provider_id}/{self.novel_id}"


class NovelInfo:
    def __init__(self):
        self.novel_id = ""
        self.site = "syosetu"
        self.title_jp = ""
        self.title_zh = ""
        self.authors = []
        self.toc = []
        self.total_chapters = 0
        self.intro_jp = ""
        self.intro_zh = ""
        self.keywords = []
        self.raw_data = None


class ChapterItem:
    def __init__(self, index, title_jp="", title_zh="", chapter_id=""):
        self.index = index
        self.title_jp = title_jp
        self.title_zh = title_zh
        self.chapter_id = chapter_id

    def display_name(self):
        if self.title_zh:
            return f"{self.index + 1}. {self.title_zh}"
        return f"{self.index + 1}. {self.title_jp}"


class DownloadManager:
    def __init__(self, download_dir="downloads"):
        self.download_dir = download_dir
        self.record_file = os.path.join(download_dir, "download_record.json")
        self.records = {}
        self._load_records()

    def _load_records(self):
        if os.path.exists(self.record_file):
            try:
                with open(self.record_file, "r", encoding="utf-8") as f:
                    self.records = json.load(f)
            except Exception:
                self.records = {}

    def _save_records(self):
        os.makedirs(self.download_dir, exist_ok=True)
        with open(self.record_file, "w", encoding="utf-8") as f:
            json.dump(self.records, f, ensure_ascii=False, indent=2)

    def _make_key(self, novel_id, mode, file_type="epub", language_mode="zh-jp"):
        return f"{novel_id}_{mode}_{language_mode}_{file_type}"

    def is_downloaded(self, novel_id, mode, file_type="epub", language_mode="zh-jp"):
        key = self._make_key(novel_id, mode, file_type, language_mode)
        if key in self.records:
            filepath = self.records[key].get("filepath", "")
            if filepath and os.path.exists(filepath):
                return True
        return False

    def get_downloaded_filepath(self, novel_id, mode, file_type="epub", language_mode="zh-jp"):
        key = self._make_key(novel_id, mode, file_type, language_mode)
        if key in self.records:
            return self.records[key].get("filepath", "")
        return ""

    def mark_downloaded(self, novel_id, mode, filepath, file_type="epub",
                        language_mode="zh-jp", file_hash=""):
        key = self._make_key(novel_id, mode, file_type, language_mode)
        self.records[key] = {
            "novel_id": novel_id,
            "mode": mode,
            "file_type": file_type,
            "language_mode": language_mode,
            "filepath": filepath,
            "file_hash": file_hash,
            "download_time": self._current_time()
        }
        self._save_records()

    def _current_time(self):
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class AccountManager:
    def __init__(self, config_file="account.json"):
        self.config_file = config_file
        self.token = ""
        self.username = ""
        self._load_config()

    def _load_config(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.token = data.get("token", "")
                    self.username = data.get("username", "")
            except Exception:
                pass

    def save_config(self):
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump({
                "token": self.token,
                "username": self.username
            }, f, ensure_ascii=False, indent=2)

    def is_logged_in(self):
        return bool(self.token)

    def logout(self):
        self.token = ""
        self.username = ""
        if os.path.exists(self.config_file):
            os.remove(self.config_file)


class NovelSpider:
    def __init__(self, download_dir="downloads", config_file="account.json"):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": BASE_URL + "/"
        })

        retry_strategy = Retry(
            total=MAX_RETRIES,
            backoff_factor=RETRY_BACKOFF,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

        self.download_manager = DownloadManager(download_dir)
        self.account = AccountManager(config_file)
        self.download_dir = download_dir

        if self.account.token:
            self.session.headers["Authorization"] = f"Bearer {self.account.token}"

    def _request_with_retry(self, method, url, **kwargs):
        last_error = None
        for attempt in range(MAX_RETRIES):
            try:
                resp = self.session.request(method, url, **kwargs)
                return resp
            except (requests.exceptions.ConnectionError,
                    requests.exceptions.ChunkedEncodingError,
                    requests.exceptions.SSLError,
                    ConnectionResetError) as e:
                last_error = e
                if attempt < MAX_RETRIES - 1:
                    wait_time = RETRY_BACKOFF ** attempt
                    time.sleep(wait_time)
                else:
                    raise
            except Exception as e:
                raise
        raise last_error

    def login(self, username, password, app="n"):
        url = AUTH_URL + API_LOGIN
        payload = {
            "username": username,
            "password": password,
            "app": app
        }
        resp = self._request_with_retry("POST", url, json=payload, timeout=30)
        resp.raise_for_status()
        token = resp.text.strip()

        if token:
            self.account.token = token
            self.account.username = username
            self.account.save_config()
            self.session.headers["Authorization"] = f"Bearer {token}"
            return True
        return False

    def logout(self):
        self.account.logout()
        if "Authorization" in self.session.headers:
            del self.session.headers["Authorization"]

    def is_logged_in(self):
        return self.account.is_logged_in()

    def search_novels(self, query, page=0, page_size=20,
                       providers=None, sort=1, type_filter=0,
                       level=1, translate=0):
        if providers is None:
            providers = ["kakuyomu", "syosetu", "novelup", "hameln", "pixiv", "alphapolis"]

        params = {
            "page": page,
            "pageSize": page_size,
            "query": query,
            "provider": providers,
            "type": type_filter,
            "level": level,
            "translate": translate,
            "sort": sort
        }

        url = BASE_URL + API_SEARCH
        resp = self._request_with_retry("GET", url, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        results = []
        items = data.get("items", [])
        for item in items:
            sr = SearchResultItem()
            sr.provider_id = item.get("providerId", "")
            sr.novel_id = item.get("novelId", "")
            sr.title_jp = item.get("titleJp", "")
            sr.title_zh = item.get("titleZh", "")
            sr.type = item.get("type", "")
            sr.attentions = item.get("attentions", [])
            sr.keywords = item.get("keywords", [])
            sr.total = item.get("total", 0)
            sr.jp_count = item.get("jp", 0)
            sr.youdao_count = item.get("youdao", 0)
            sr.gpt_count = item.get("gpt", 0)
            sr.sakura_count = item.get("sakura", 0)
            sr.update_at = item.get("updateAt", 0)
            results.append(sr)

        total_pages = data.get("pageNumber", 0)
        has_more = len(items) >= page_size and (page + 1) < total_pages

        return results, page, total_pages, has_more

    def parse_novel_url(self, url):
        pattern = r"novelia\.cc/novel/([^/]+)/([^/?#]+)"
        m = re.search(pattern, url)
        if m:
            return m.group(1), m.group(2)
        pattern2 = r"novelia\.cc/([^/]+)/([^/?#]+)"
        m = re.search(pattern2, url)
        if m:
            return m.group(1), m.group(2)
        return None, None

    def get_novel_info(self, url_or_id, site="syosetu"):
        site_parsed, novel_id = self.parse_novel_url(url_or_id)
        if novel_id:
            site = site_parsed
        else:
            novel_id = url_or_id

        api_url = BASE_URL + API_NOVEL.format(site=site, novel_id=novel_id)
        resp = self._request_with_retry("GET", api_url, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        info = NovelInfo()
        info.novel_id = novel_id
        info.site = site
        info.title_jp = data.get("titleJp", "")
        info.title_zh = data.get("titleZh", "")
        info.authors = [a.get("name", "") for a in data.get("authors", [])]
        info.intro_jp = data.get("introductionJp", "")
        info.intro_zh = data.get("introductionZh", "")
        info.keywords = data.get("keywords", [])
        info.raw_data = data

        toc_data = data.get("toc", [])
        info.toc = []
        for i, chap in enumerate(toc_data):
            item = ChapterItem(
                index=i,
                title_jp=chap.get("titleJp", ""),
                title_zh=chap.get("titleZh", ""),
                chapter_id=chap.get("chapterId", str(i))
            )
            info.toc.append(item)
        info.total_chapters = len(info.toc)

        return info

    def build_download_url(self, novel_info, mode="zh-jp", file_type="epub",
                           translations=None, translations_mode="priority",
                           chinese_filename=True):
        if translations is None:
            translations = ["sakura", "gpt", "youdao"]

        base_filename = novel_info.title_zh if novel_info.title_zh else novel_info.title_jp
        mode_prefix = mode if mode != "jp" else "jp"
        filename = f"{mode_prefix}.{base_filename}.{file_type}"

        params = {
            "mode": mode,
            "translationsMode": translations_mode,
            "type": file_type,
            "filename": filename
        }

        if mode != "jp":
            params["translations"] = translations

        query_string = urlencode(params, doseq=True, safe=".:")
        url = BASE_URL + API_DOWNLOAD.format(site=novel_info.site, novel_id=novel_info.novel_id)
        return url + "?" + query_string, filename

    def download_novel(self, novel_info, mode="zh-jp", file_type="epub",
                       translations=None, translations_mode="priority",
                       chinese_filename=True, skip_existing=True,
                       progress_callback=None):
        language_mode = "zh-jp" if mode != "jp" else "jp"

        if skip_existing and self.download_manager.is_downloaded(
            novel_info.novel_id, mode, file_type, language_mode
        ):
            filepath = self.download_manager.get_downloaded_filepath(
                novel_info.novel_id, mode, file_type, language_mode
            )
            if progress_callback:
                progress_callback(100, f"已存在，跳过: {os.path.basename(filepath)}")
            return filepath, True

        url, filename = self.build_download_url(
            novel_info, mode, file_type, translations,
            translations_mode, chinese_filename
        )

        safe_filename = self._sanitize_filename(filename)
        os.makedirs(self.download_dir, exist_ok=True)
        filepath = os.path.join(self.download_dir, safe_filename)

        temp_path = filepath + ".tmp"

        with self.session.get(url, stream=True, timeout=120) as resp:
            resp.raise_for_status()
            total_size = int(resp.headers.get("content-length", 0))
            downloaded = 0

            with open(temp_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if progress_callback and total_size > 0:
                            percent = int(downloaded * 100 / total_size)
                            progress_callback(percent, f"下载中: {safe_filename}")

        if os.path.exists(filepath):
            os.remove(filepath)
        os.rename(temp_path, filepath)

        file_hash = self._md5_file(filepath)
        self.download_manager.mark_downloaded(
            novel_info.novel_id, mode, filepath, file_type,
            language_mode, file_hash
        )

        if progress_callback:
            progress_callback(100, f"下载完成: {safe_filename}")

        return filepath, False

    def download_bilingual(self, novel_info, file_type="epub",
                           translations=None, translations_mode="priority",
                           chinese_filename=True, skip_existing=True,
                           progress_callback=None):
        results = {}

        if progress_callback:
            progress_callback(0, "开始下载原文...")
        jp_path, jp_skipped = self.download_novel(
            novel_info, mode="jp", file_type=file_type,
            translations=translations, translations_mode=translations_mode,
            chinese_filename=chinese_filename, skip_existing=skip_existing,
            progress_callback=progress_callback
        )
        results["jp"] = {"path": jp_path, "skipped": jp_skipped}

        if progress_callback:
            progress_callback(0, "开始下载机翻双语版...")
        zh_path, zh_skipped = self.download_novel(
            novel_info, mode="zh-jp", file_type=file_type,
            translations=translations, translations_mode=translations_mode,
            chinese_filename=chinese_filename, skip_existing=skip_existing,
            progress_callback=progress_callback
        )
        results["zh-jp"] = {"path": zh_path, "skipped": zh_skipped}

        return results

    def _sanitize_filename(self, filename):
        invalid_chars = '<>:"/\\|?*'
        for c in invalid_chars:
            filename = filename.replace(c, "_")
        return filename

    def _md5_file(self, filepath):
        hash_md5 = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def close(self):
        self.session.close()


class LinovelibRankItem:
    def __init__(self):
        self.novel_id = ""
        self.title = ""
        self.author = ""
        self.cover = ""
        self.category = ""
        self.latest_chapter = ""
        self.status = ""
        self.word_count = ""
        self.intro = ""


class LinovelibVolume:
    def __init__(self):
        self.name = ""
        self.cover = ""
        self.chapters = []


class LinovelibChapter:
    def __init__(self):
        self.chapter_id = ""
        self.title = ""
        self.href = ""


class LinovelibNovelInfo:
    def __init__(self):
        self.novel_id = ""
        self.title = ""
        self.author = ""
        self.cover = ""
        self.intro = ""
        self.tags = []
        self.publisher = ""
        self.status = ""
        self.word_count = ""
        self.volumes = []
        self.total_chapters = 0


class LinovelibSpider:
    BASE_URL = "https://m.bilinovel.com"

    RANK_TYPES = {
        "周点击榜": "weekvisit",
        "月点击榜": "monthvisit",
        "总点击榜": "allvisit",
        "周推荐榜": "weekvote",
        "总推荐榜": "allvote",
        "最新更新": "postdate",
        "字数排行": "size",
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "Referer": "https://m.bilinovel.com/",
            "Cookie": "night=0"
        })

    def _get(self, url, **kwargs):
        kwargs.setdefault("timeout", 30)
        resp = self.session.get(url, **kwargs)
        resp.encoding = "utf-8"
        resp.raise_for_status()
        return resp

    def get_rank_list(self, rank_type="weekvisit", page=1):
        url = f"{self.BASE_URL}/top/{rank_type}/{page}.html"
        resp = self._get(url)
        soup = BeautifulSoup(resp.text, "html.parser")

        items = []
        for item in soup.select(".book-li"):
            rank_item = LinovelibRankItem()

            link = item.select_one("a.book-layout")
            if not link:
                link = item.select_one("a[href^='/novel/']")
            if not link:
                continue
            href = link.get("href", "")
            if not href.startswith("/novel/"):
                continue
            rank_item.novel_id = href.strip("/").replace("novel/", "").replace(".html", "")

            img = item.select_one("img.lazyload")
            if img:
                src = img.get("data-src", "") or img.get("src", "")
                rank_item.cover = src
            else:
                img = item.select_one("img")
                if img:
                    rank_item.cover = img.get("data-src", "") or img.get("src", "")

            title_elem = item.select_one("h4.book-title")
            if title_elem:
                rank_item.title = title_elem.get_text(strip=True)

            intro_elem = item.select_one("p.book-intro")
            if intro_elem:
                rank_item.intro = intro_elem.get_text(strip=True)

            if rank_item.title or rank_item.novel_id:
                items.append(rank_item)

        return items

    def get_novel_info(self, novel_id):
        info = LinovelibNovelInfo()
        novel_id = novel_id.strip("/")
        if novel_id.endswith(".html"):
            novel_id = novel_id[:-5]
        info.novel_id = novel_id

        url = f"{self.BASE_URL}/novel/{novel_id}.html"
        resp = self._get(url)
        soup = BeautifulSoup(resp.text, "html.parser")

        title_elem = soup.select_one(".book-title")
        info.title = title_elem.get_text(strip=True) if title_elem else ""

        author_elem = soup.select_one(".book-rand-a span")
        info.author = author_elem.get_text(strip=True) if author_elem else ""

        cover_elem = soup.select_one(".book-layout img")
        if cover_elem:
            src = cover_elem.get("src", "")
            if src.startswith("http"):
                info.cover = src
            elif src.startswith("/"):
                info.cover = self.BASE_URL + src

        desc_elem = soup.select_one("#bookSummary content")
        info.intro = desc_elem.get_text(strip=True) if desc_elem else ""

        for tag in soup.select(".book-cell .book-meta span em"):
            info.tags.append(tag.get_text(strip=True))

        pub_elem = soup.select_one(".tag-small.orange")
        info.publisher = pub_elem.get_text(strip=True) if pub_elem else ""

        metas = soup.select(".book-cell .book-meta")
        if len(metas) >= 2:
            status_text = metas[1].get_text(strip=True)
            info.status = status_text
            if "|" in status_text:
                parts = status_text.split("|")
                if len(parts) >= 1:
                    info.word_count = parts[0].strip()
                if len(parts) >= 2:
                    info.status = parts[1].strip()

        catalog_url = f"{self.BASE_URL}/novel/{novel_id}/catalog"
        resp2 = self._get(catalog_url)
        soup2 = BeautifulSoup(resp2.text, "html.parser")

        current_volume = None
        chapter_idx = 0
        for li in soup2.select(".volume-chapters > li"):
            classes = li.get("class", [])
            if "chapter-bar" in classes:
                vol = LinovelibVolume()
                vol.name = li.get_text(strip=True)
                info.volumes.append(vol)
                current_volume = vol
            elif "volume-cover" in classes and current_volume:
                img = li.select_one("img")
                if img:
                    src = img.get("src", "")
                    if src.startswith("http"):
                        current_volume.cover = src
                    elif src.startswith("/") and not src.startswith("/images"):
                        current_volume.cover = self.BASE_URL + src
            elif "jsChapter" in classes and current_volume:
                link = li.select_one("a")
                if link:
                    chap = LinovelibChapter()
                    chap.title = link.get_text(strip=True)
                    chap.href = link.get("href", "")
                    chap.chapter_id = chap.href.strip("/").split("/")[-1].replace(".html", "")
                    chap.index = chapter_idx
                    current_volume.chapters.append(chap)
                    chapter_idx += 1

        info.total_chapters = chapter_idx
        return info

    def get_chapter_content(self, novel_id, chapter_id):
        url = f"{self.BASE_URL}/novel/{novel_id}/{chapter_id}.html"
        resp = self._get(url)
        soup = BeautifulSoup(resp.text, "html.parser")

        title_elem = soup.select_one("#atitle")
        title = title_elem.get_text(strip=True) if title_elem else ""

        content_elem = soup.select_one("#acontent")
        content = ""
        images = []
        if content_elem:
            for bad in content_elem.select("script, ins, div.tp, div.bd, .ads"):
                bad.decompose()

            # 提取图片URL
            for img in content_elem.select("img"):
                img_url = img.get("data-src", "") or img.get("src", "")
                if img_url and img_url.startswith("http"):
                    images.append(img_url)

            paragraphs = []
            for p in content_elem.find_all(["p", "div"]):
                text = p.get_text(strip=True)
                if text:
                    paragraphs.append(text)
            if not paragraphs:
                content = content_elem.get_text(strip=True, separator="\n")
            else:
                content = "\n\n".join(paragraphs)

        return {"title": title, "content": content, "images": images}

    def get_chapter_content_with_images(self, novel_id, chapter_id):
        url = f"{self.BASE_URL}/novel/{novel_id}/{chapter_id}.html"
        resp = self._get(url)
        soup = BeautifulSoup(resp.text, "html.parser")

        title_elem = soup.select_one("#atitle")
        title = title_elem.get_text(strip=True) if title_elem else ""

        content_elem = soup.select_one("#acontent")
        html_content = ""
        if content_elem:
            for bad in content_elem.select("script, ins, div.tp, div.bd, .ads"):
                bad.decompose()

            for img in content_elem.select("img"):
                img_url = img.get("data-src", "") or img.get("src", "")
                if img_url and img_url.startswith("http"):
                    img["src"] = img_url
                    del img["data-src"]
                else:
                    img.decompose()

            html_content = str(content_elem)

        return {"title": title, "html": html_content}

    def download_txt(self, novel_info, output_path, volume=None, progress_callback=None):
        total = len(volume.chapters) if volume else novel_info.total_chapters
        done = 0
        lines = []
        lines.append(novel_info.title)
        lines.append(f"作者: {novel_info.author}")
        lines.append("")
        if novel_info.intro:
            lines.append("简介:")
            lines.append(novel_info.intro)
            lines.append("")
        lines.append("=" * 50)
        lines.append("")

        chapters_to_download = []
        if volume:
            for chap in volume.chapters:
                chapters_to_download.append(chap)
        else:
            for vol in novel_info.volumes:
                for chap in vol.chapters:
                    chapters_to_download.append(chap)

        for i, chap in enumerate(chapters_to_download):
            try:
                content_data = self.get_chapter_content(novel_info.novel_id, chap.chapter_id)
                lines.append(f"第{i+1}章 {chap.title}")
                lines.append("")
                lines.append(content_data.get("content", ""))
                lines.append("")
                lines.append("-" * 30)
                lines.append("")
            except Exception as e:
                lines.append(f"第{i+1}章 {chap.title} (下载失败: {e})")
                lines.append("")

            done += 1
            if progress_callback:
                progress_callback(int(done / total * 100), f"下载中: {chap.title}")

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        return output_path

    def download_epub(self, novel_info, output_path, volume=None, progress_callback=None):
        try:
            import ebooklib
            from ebooklib import epub
            from bs4 import BeautifulSoup
        except ImportError:
            return self.download_txt(novel_info, output_path.replace(".epub", ".txt"), volume, progress_callback)

        book = epub.EpubBook()
        book.set_identifier(novel_info.novel_id)
        book.set_title(novel_info.title)
        book.set_language("zh")
        book.add_author(novel_info.author)

        if novel_info.cover:
            try:
                cover_data = self._download_image(novel_info.cover)
                if cover_data:
                    book.set_cover("cover.jpg", cover_data)
            except Exception:
                pass

        if novel_info.intro:
            intro_html = f"<h1>简介</h1><p>{novel_info.intro}</p>"
            intro_ch = epub.EpubHtml(title="简介", file_name="intro.xhtml", lang="zh")
            intro_ch.content = intro_html
            book.add_item(intro_ch)
            book.toc.append(intro_ch)

        chapters_to_download = []
        if volume:
            for chap in volume.chapters:
                chapters_to_download.append((volume, chap))
        else:
            for vol in novel_info.volumes:
                for chap in vol.chapters:
                    chapters_to_download.append((vol, chap))

        total = len(chapters_to_download)
        done = 0
        spine_items = ["nav"]

        if novel_info.intro:
            spine_items.append(intro_ch)

        downloaded_images = {}

        for i, (vol, chap) in enumerate(chapters_to_download):
            try:
                content_data = self.get_chapter_content_with_images(novel_info.novel_id, chap.chapter_id)
                html_content = content_data.get("html", "")

                if html_content:
                    soup = BeautifulSoup(html_content, "html.parser")

                    for img in soup.find_all("img"):
                        img_url = img.get("src", "")
                        if img_url and img_url.startswith("http"):
                            if img_url not in downloaded_images:
                                try:
                                    img_data = self._download_image(img_url)
                                    if img_data:
                                        ext = self._get_image_ext(img_url)
                                        img_name = f"images/img_{len(downloaded_images)}.{ext}"
                                        img_item = epub.EpubImage()
                                        img_item.file_name = img_name
                                        img_item.media_type = self._get_image_media_type(ext)
                                        img_item.content = img_data
                                        book.add_item(img_item)
                                        downloaded_images[img_url] = img_name
                                except Exception:
                                    downloaded_images[img_url] = None
                            if downloaded_images.get(img_url):
                                img["src"] = downloaded_images[img_url]
                                img["style"] = "max-width: 100%; height: auto;"
                            else:
                                img.decompose()
                        else:
                            img.decompose()

                    html_content = str(soup)

                if not html_content or html_content.strip() == "<div></div>" or html_content.strip() == "":
                    text_data = self.get_chapter_content(novel_info.novel_id, chap.chapter_id)
                    content = text_data.get("content", "")
                    html_content = f"<h2>{chap.title}</h2><p>{content.replace(chr(10), '</p><p>')}</p>"
                else:
                    html_content = f"<h2>{chap.title}</h2>{html_content}"

                ch = epub.EpubHtml(title=chap.title, file_name=f"chap_{i+1}.xhtml", lang="zh")
                ch.content = html_content
                book.add_item(ch)
                book.toc.append(ch)
                spine_items.append(ch)
            except Exception as e:
                html = f"<h2>{chap.title}</h2><p>下载失败: {e}</p>"
                ch = epub.EpubHtml(title=chap.title, file_name=f"chap_{i+1}.xhtml", lang="zh")
                ch.content = html
                book.add_item(ch)
                book.toc.append(ch)
                spine_items.append(ch)

            done += 1
            if progress_callback:
                progress_callback(int(done / total * 100), f"下载中: {chap.title}")

        book.spine = spine_items
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        epub.write_epub(output_path, book)
        return output_path

    def _get_image_ext(self, url):
        if ".png" in url.lower():
            return "png"
        elif ".gif" in url.lower():
            return "gif"
        elif ".webp" in url.lower():
            return "webp"
        return "jpg"

    def _get_image_media_type(self, ext):
        types = {
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "gif": "image/gif",
            "webp": "image/webp"
        }
        return types.get(ext.lower(), "image/jpeg")

    def _download_image(self, url):
        headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 Chrome/124.0.0.0 Mobile Safari/537.36",
            "Referer": self.BASE_URL,
            "Accept": "image/webp,image/apng,image/*,*/*;q=0.8"
        }
        resp = self.session.get(url, headers=headers, timeout=30)
        if resp.status_code == 200:
            return resp.content
        return None

    def close(self):
        self.session.close()

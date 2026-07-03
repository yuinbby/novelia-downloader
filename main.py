import sys
import os

_pyqt_dir = os.path.dirname(os.path.dirname(os.path.abspath(__import__("PyQt5").__file__)))
_qt_plugin_path = os.path.join(_pyqt_dir, "PyQt5", "Qt5", "plugins")
if os.path.exists(_qt_plugin_path):
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = os.path.join(_qt_plugin_path, "platforms")

import traceback
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QProgressBar, QTextEdit, QMessageBox, QFileDialog, QCheckBox,
    QComboBox, QGroupBox, QSplitter, QAbstractItemView, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QDialogButtonBox,
    QFormLayout, QRadioButton, QButtonGroup, QTreeWidget, QTreeWidgetItem
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QUrl
from PyQt5.QtGui import QDesktopServices, QFont

from novel_spider import (
    NovelSpider, NovelInfo, LinovelibSpider, ChapterItem,
    LinovelibNovelInfo, LinovelibVolume, LinovelibChapter
)


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("登录")
        self.setMinimumWidth(300)

        layout = QVBoxLayout(self)

        form_layout = QFormLayout()
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("用户名/邮箱")
        form_layout.addRow("账号:", self.username_input)

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("密码")
        form_layout.addRow("密码:", self.password_input)

        layout.addLayout(form_layout)

        tip_label = QLabel("登录后可使用搜索功能和翻译下载")
        tip_label.setStyleSheet("color: #888; font-size: 12px;")
        layout.addWidget(tip_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("登录")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_credentials(self):
        return self.username_input.text().strip(), self.password_input.text().strip()


class SearchThread(QThread):
    finished_signal = pyqtSignal(list, int, int, bool)
    error_signal = pyqtSignal(str)

    def __init__(self, spider, query, page=0, sort=1, type_filter=0, providers=None):
        super().__init__()
        self.spider = spider
        self.query = query
        self.page = page
        self.sort = sort
        self.type_filter = type_filter
        self.providers = providers

    def run(self):
        try:
            results, current_page, total_pages, has_more = self.spider.search_novels(
                self.query, page=self.page, page_size=20,
                sort=self.sort, type_filter=self.type_filter,
                providers=self.providers
            )
            self.finished_signal.emit(results, current_page, total_pages, has_more)
        except Exception as e:
            self.error_signal.emit(f"搜索失败: {str(e)}\n{traceback.format_exc()}")


class LoginThread(QThread):
    finished_signal = pyqtSignal(bool)
    error_signal = pyqtSignal(str)

    def __init__(self, spider, username, password):
        super().__init__()
        self.spider = spider
        self.username = username
        self.password = password

    def run(self):
        try:
            result = self.spider.login(self.username, self.password)
            self.finished_signal.emit(result)
        except Exception as e:
            self.error_signal.emit(f"登录失败: {str(e)}")


class LoadNovelThread(QThread):
    finished_signal = pyqtSignal(object)
    error_signal = pyqtSignal(str)

    def __init__(self, spider, url):
        super().__init__()
        self.spider = spider
        self.url = url

    def run(self):
        try:
            info = self.spider.get_novel_info(self.url)
            self.finished_signal.emit(info)
        except Exception as e:
            self.error_signal.emit(f"加载失败: {str(e)}\n{traceback.format_exc()}")


class LinovelibRankThread(QThread):
    finished_signal = pyqtSignal(list)
    error_signal = pyqtSignal(str)

    def __init__(self, spider, rank_type="weekvisit", page=1):
        super().__init__()
        self.spider = spider
        self.rank_type = rank_type
        self.page = page

    def run(self):
        try:
            items = self.spider.get_rank_list(self.rank_type, self.page)
            self.finished_signal.emit(items)
        except Exception as e:
            self.error_signal.emit(f"加载失败: {str(e)}\n{traceback.format_exc()}")


class LinovelibLoadThread(QThread):
    finished_signal = pyqtSignal(object)
    error_signal = pyqtSignal(str)

    def __init__(self, spider, url_or_id):
        super().__init__()
        self.spider = spider
        self.url_or_id = url_or_id

    def run(self):
        try:
            novel_id = self.url_or_id
            if "linovelib.com" in self.url_or_id or "bilinovel.com" in self.url_or_id:
                parts = self.url_or_id.strip("/").split("/")
                for i, p in enumerate(parts):
                    if p == "novel" and i + 1 < len(parts):
                        novel_id = parts[i + 1]
                        break

            if novel_id.endswith(".html"):
                novel_id = novel_id[:-5]

            info = self.spider.get_novel_info(novel_id)
            self.finished_signal.emit(info)
        except Exception as e:
            self.error_signal.emit(f"加载失败: {str(e)}\n{traceback.format_exc()}")


class LinovelibDownloadThread(QThread):
    progress_signal = pyqtSignal(int, str)
    finished_signal = pyqtSignal(str, str)
    error_signal = pyqtSignal(str)

    def __init__(self, spider, novel_info, file_type="epub", volume=None, output_dir="downloads"):
        super().__init__()
        self.spider = spider
        self.novel_info = novel_info
        self.file_type = file_type
        self.volume = volume
        self.output_dir = output_dir

    def run(self):
        try:
            safe_title = "".join(c for c in self.novel_info.title if c not in r'\/:*?"<>|').strip()
            vol_name = self.volume.name if self.volume else "全本"
            safe_vol = "".join(c for c in vol_name if c not in r'\/:*?"<>|').strip()
            filename = f"{safe_title}_{safe_vol}.{self.file_type}"
            output_path = os.path.join(self.output_dir, safe_title, filename)

            def on_progress(percent, msg):
                self.progress_signal.emit(percent, msg)

            if self.file_type == "epub":
                path = self.spider.download_epub(self.novel_info, output_path, self.volume, on_progress)
            else:
                path = self.spider.download_txt(self.novel_info, output_path, self.volume, on_progress)

            self.finished_signal.emit(path, self.file_type)
        except Exception as e:
            self.error_signal.emit(f"下载失败: {str(e)}\n{traceback.format_exc()}")


class DownloadThread(QThread):
    progress_signal = pyqtSignal(int, str)
    finished_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, spider, novel_info, mode, file_type, translations,
                 translations_mode, chinese_filename, skip_existing):
        super().__init__()
        self.spider = spider
        self.novel_info = novel_info
        self.mode = mode
        self.file_type = file_type
        self.translations = translations
        self.translations_mode = translations_mode
        self.chinese_filename = chinese_filename
        self.skip_existing = skip_existing

    def run(self):
        try:
            def on_progress(percent, msg):
                self.progress_signal.emit(percent, msg)

            if self.mode == "bilingual":
                results = self.spider.download_bilingual(
                    self.novel_info,
                    file_type=self.file_type,
                    translations=self.translations,
                    translations_mode=self.translations_mode,
                    chinese_filename=self.chinese_filename,
                    skip_existing=self.skip_existing,
                    progress_callback=on_progress
                )
            else:
                filepath, skipped = self.spider.download_novel(
                    self.novel_info,
                    mode=self.mode,
                    file_type=self.file_type,
                    translations=self.translations,
                    translations_mode=self.translations_mode,
                    chinese_filename=self.chinese_filename,
                    skip_existing=self.skip_existing,
                    progress_callback=on_progress
                )
                results = {self.mode: {"path": filepath, "skipped": skipped}}

            self.finished_signal.emit(results)
        except Exception as e:
            self.error_signal.emit(f"下载失败: {str(e)}\n{traceback.format_exc()}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Novelia 轻小说下载器")
        self.resize(1100, 750)

        self.spider = NovelSpider(download_dir="downloads")
        self.current_novel = None
        self.search_results = []
        self.current_search_page = 0
        self.total_search_pages = 0
        self.has_more = False
        self.current_search_query = ""
        self.current_sort_name = "相关度"

        self.load_thread = None
        self.download_thread = None
        self.search_thread = None
        self.login_thread = None
        self.linovelib_spider = LinovelibSpider()
        self.linovelib_rank_thread = None
        self.linovelib_load_thread = None
        self.linovelib_download_thread = None
        self.linovelib_current_page = 1
        self.linovelib_rank_type = "weekvisit"
        self.linovelib_novel_info = None

        self._init_ui()
        self._update_login_status()
        self._init_linovelib_ui_state()

    def _init_linovelib_ui_state(self):
        self.linovelib_rank_combo.setEnabled(False)
        self.chapter_tree.setVisible(False)
        self.linovelib_vol_widget.setVisible(False)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        top_layout = QHBoxLayout()

        self.login_btn = QPushButton("登录")
        self.login_btn.clicked.connect(self.on_login_clicked)
        top_layout.addWidget(self.login_btn)

        self.user_label = QLabel("未登录")
        self.user_label.setStyleSheet("color: #666;")
        top_layout.addWidget(self.user_label)

        top_layout.addStretch(1)

        self.open_folder_btn = QPushButton("打开下载目录")
        self.open_folder_btn.clicked.connect(self.on_open_download_folder)
        top_layout.addWidget(self.open_folder_btn)

        main_layout.addLayout(top_layout)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs, 1)

        self._init_search_tab()
        self._init_novel_tab()
        self._init_history_tab()

        self.status_label = QLabel("就绪")
        main_layout.addWidget(self.status_label)

    def _init_search_tab(self):
        search_widget = QWidget()
        search_layout = QVBoxLayout(search_widget)
        search_layout.setContentsMargins(0, 0, 0, 0)

        search_bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入小说名或作者名搜索...")
        self.search_input.returnPressed.connect(self.on_search)
        search_bar.addWidget(self.search_input, 1)

        self.search_btn = QPushButton("搜索")
        self.search_btn.clicked.connect(self.on_search)
        search_bar.addWidget(self.search_btn)

        search_layout.addLayout(search_bar)

        filter_group = QGroupBox("筛选条件")
        filter_layout = QHBoxLayout()

        sort_layout = QHBoxLayout()
        sort_layout.addWidget(QLabel("排序:"))
        self.sort_combo = QComboBox()
        self.sort_combo.addItem("相关度", 1)
        self.sort_combo.addItem("更新时间最新", 3)
        self.sort_combo.addItem("章节数最少", 2)
        self.sort_combo.currentIndexChanged.connect(self.on_filter_changed)
        sort_layout.addWidget(self.sort_combo)
        filter_layout.addLayout(sort_layout)

        type_layout = QHBoxLayout()
        type_layout.addWidget(QLabel("状态:"))
        self.type_combo = QComboBox()
        self.type_combo.addItem("全部", 0)
        self.type_combo.addItem("连载中", 1)
        self.type_combo.addItem("已完结", 2)
        self.type_combo.currentIndexChanged.connect(self.on_filter_changed)
        type_layout.addWidget(self.type_combo)
        filter_layout.addLayout(type_layout)

        source_layout = QHBoxLayout()
        source_layout.addWidget(QLabel("来源:"))
        self.source_combo = QComboBox()
        self.source_combo.addItem("成为小说家", "syosetu")
        self.source_combo.addItem("Kakuyomu", "kakuyomu")
        self.source_combo.addItem("全部", ["kakuyomu", "syosetu", "novelup", "hameln", "pixiv", "alphapolis"])
        self.source_combo.addItem("哔哩轻小说", "linovelib")
        self.source_combo.currentIndexChanged.connect(self.on_source_changed)
        source_layout.addWidget(self.source_combo)
        filter_layout.addLayout(source_layout)

        rank_layout = QHBoxLayout()
        rank_layout.addWidget(QLabel("榜单:"))
        self.linovelib_rank_combo = QComboBox()
        self.linovelib_rank_combo.addItem("周点击榜", "weekvisit")
        self.linovelib_rank_combo.addItem("月点击榜", "monthvisit")
        self.linovelib_rank_combo.addItem("总点击榜", "allvisit")
        self.linovelib_rank_combo.addItem("周推荐榜", "weekvote")
        self.linovelib_rank_combo.addItem("总推荐榜", "allvote")
        self.linovelib_rank_combo.addItem("最新更新", "postdate")
        self.linovelib_rank_combo.addItem("字数排行", "size")
        self.linovelib_rank_combo.currentIndexChanged.connect(self.on_linovelib_rank_type_changed)
        rank_layout.addWidget(self.linovelib_rank_combo)
        rank_layout.addStretch(1)
        filter_layout.addLayout(rank_layout)

        chapter_layout = QHBoxLayout()
        chapter_layout.addWidget(QLabel("章节:"))
        self.min_chapter_input = QLineEdit()
        self.min_chapter_input.setPlaceholderText(">")
        self.min_chapter_input.setFixedWidth(50)
        self.min_chapter_input.textChanged.connect(self.on_local_filter_changed)
        chapter_layout.addWidget(self.min_chapter_input)
        filter_layout.addLayout(chapter_layout)

        filter_group.setLayout(filter_layout)
        search_layout.addWidget(filter_group)

        self.login_hint_label = QLabel("请先登录后再使用搜索功能")
        self.login_hint_label.setStyleSheet("color: #dc3545; font-weight: bold; font-size: 14px; padding: 20px;")
        self.login_hint_label.setAlignment(Qt.AlignCenter)
        self.login_hint_label.setVisible(True)
        search_layout.addWidget(self.login_hint_label)

        self.search_result_list = QListWidget()
        self.search_result_list.itemDoubleClicked.connect(self.on_search_result_double_clicked)
        search_layout.addWidget(self.search_result_list, 1)

        page_layout = QHBoxLayout()
        self.prev_page_btn = QPushButton("上一页")
        self.prev_page_btn.clicked.connect(self.on_prev_page)
        self.prev_page_btn.setEnabled(False)
        page_layout.addWidget(self.prev_page_btn)

        self.page_label = QLabel("第 0 页")
        page_layout.addWidget(self.page_label)

        self.next_page_btn = QPushButton("下一页")
        self.next_page_btn.clicked.connect(self.on_next_page)
        self.next_page_btn.setEnabled(False)
        page_layout.addWidget(self.next_page_btn)

        page_layout.addStretch(1)

        self.load_selected_btn = QPushButton("加载选中的小说")
        self.load_selected_btn.clicked.connect(self.on_load_selected_search_result)
        page_layout.addWidget(self.load_selected_btn)

        search_layout.addLayout(page_layout)

        tip = QLabel("提示：登录后可使用搜索功能。双击搜索结果可直接加载小说详情。章节数筛选为本地筛选。")
        tip.setStyleSheet("color: #888; font-size: 12px;")
        tip.setWordWrap(True)
        search_layout.addWidget(tip)

        self.tabs.addTab(search_widget, "搜索")

    def _init_novel_tab(self):
        novel_widget = QWidget()
        novel_layout = QHBoxLayout(novel_widget)
        novel_layout.setContentsMargins(0, 0, 0, 0)

        self.novel_splitter = QSplitter(Qt.Horizontal)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_panel.setMinimumWidth(380)

        url_group = QGroupBox("加载小说")
        url_layout = QVBoxLayout()

        url_input_layout = QHBoxLayout()
        url_input_layout.addWidget(QLabel("URL:"))
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("例如: https://n.novelia.cc/novel/syosetu/n2267be 或 https://www.linovelib.com/novel/3765.html")
        self.url_input.returnPressed.connect(self.on_load_novel)
        url_input_layout.addWidget(self.url_input, 1)
        url_layout.addLayout(url_input_layout)

        self.load_btn = QPushButton("加载小说信息")
        self.load_btn.clicked.connect(self.on_load_novel)
        url_layout.addWidget(self.load_btn)

        url_group.setLayout(url_layout)
        left_layout.addWidget(url_group)

        info_group = QGroupBox("小说信息")
        info_layout = QVBoxLayout()
        self.novel_title_label = QLabel("请加载小说...")
        self.novel_title_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.novel_title_label.setWordWrap(True)
        info_layout.addWidget(self.novel_title_label)

        self.novel_meta_label = QLabel("")
        self.novel_meta_label.setStyleSheet("color: #666; font-size: 12px;")
        self.novel_meta_label.setWordWrap(True)
        info_layout.addWidget(self.novel_meta_label)

        self.novel_status_label = QLabel("")
        self.novel_status_label.setStyleSheet("color: #18a058; font-size: 12px;")
        info_layout.addWidget(self.novel_status_label)

        self.novel_intro_label = QLabel("")
        self.novel_intro_label.setStyleSheet("color: #555; font-size: 12px;")
        self.novel_intro_label.setWordWrap(True)
        self.novel_intro_label.setVisible(False)
        info_layout.addWidget(self.novel_intro_label)

        info_group.setLayout(info_layout)
        left_layout.addWidget(info_group)

        dl_group = QGroupBox("下载设置")
        dl_layout = QVBoxLayout()

        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("语言模式:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("双语版（原文+机翻）", "bilingual")
        self.mode_combo.addItem("仅原文", "jp")
        self.mode_combo.addItem("仅中日双语（机翻）", "zh-jp")
        mode_layout.addWidget(self.mode_combo, 1)
        dl_layout.addLayout(mode_layout)

        trans_mode_layout = QHBoxLayout()
        trans_mode_layout.addWidget(QLabel("翻译模式:"))
        self.trans_mode_combo = QComboBox()
        self.trans_mode_combo.addItem("优先（优先高优先级翻译源）", "priority")
        self.trans_mode_combo.addItem("并列（所有翻译源并列显示）", "parallel")
        trans_mode_layout.addWidget(self.trans_mode_combo, 1)
        dl_layout.addLayout(trans_mode_layout)

        trans_source_layout = QHBoxLayout()
        trans_source_layout.addWidget(QLabel("翻译源:"))
        self.trans_source_group = QButtonGroup(self)
        self.sakura_rb = QRadioButton("Sakura")
        self.sakura_rb.setChecked(True)
        self.trans_source_group.addButton(self.sakura_rb, 0)
        trans_source_layout.addWidget(self.sakura_rb)
        self.gpt_rb = QRadioButton("GPT")
        self.trans_source_group.addButton(self.gpt_rb, 1)
        trans_source_layout.addWidget(self.gpt_rb)
        self.youdao_rb = QRadioButton("有道")
        self.trans_source_group.addButton(self.youdao_rb, 2)
        trans_source_layout.addWidget(self.youdao_rb)
        trans_source_layout.addStretch(1)
        dl_layout.addLayout(trans_source_layout)

        format_layout = QHBoxLayout()
        format_layout.addWidget(QLabel("文件格式:"))
        self.format_combo = QComboBox()
        self.format_combo.addItem("EPUB", "epub")
        self.format_combo.addItem("TXT", "txt")
        format_layout.addWidget(self.format_combo)

        format_layout.addSpacing(20)
        self.chinese_filename_cb = QCheckBox("中文文件名")
        self.chinese_filename_cb.setChecked(True)
        format_layout.addWidget(self.chinese_filename_cb)
        format_layout.addStretch(1)
        dl_layout.addLayout(format_layout)

        self.skip_existing_cb = QCheckBox("跳过已下载（去重）")
        self.skip_existing_cb.setChecked(True)
        dl_layout.addWidget(self.skip_existing_cb)

        self.linovelib_vol_widget = QWidget()
        linovelib_vol_layout = QHBoxLayout(self.linovelib_vol_widget)
        linovelib_vol_layout.setContentsMargins(0, 0, 0, 0)
        linovelib_vol_layout.addWidget(QLabel("下载分卷:"))
        self.linovelib_vol_combo = QComboBox()
        linovelib_vol_layout.addWidget(self.linovelib_vol_combo, 1)
        self.linovelib_vol_widget.setVisible(False)
        dl_layout.addWidget(self.linovelib_vol_widget)

        self.download_btn = QPushButton("一键下载")
        self.download_btn.setStyleSheet(
            "background-color: #18a058; color: white; padding: 10px; font-weight: bold; font-size: 14px;"
        )
        self.download_btn.clicked.connect(self.on_download)
        dl_layout.addWidget(self.download_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        dl_layout.addWidget(self.progress_bar)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(150)
        dl_layout.addWidget(self.log_text)

        dl_group.setLayout(dl_layout)
        left_layout.addWidget(dl_group)

        self.novel_splitter.addWidget(left_panel)

        toc_group = QGroupBox("章节目录")
        toc_layout = QVBoxLayout()

        toc_tools = QHBoxLayout()
        self.search_chapter = QLineEdit()
        self.search_chapter.setPlaceholderText("搜索章节...")
        self.search_chapter.textChanged.connect(self.on_filter_chapters)
        toc_tools.addWidget(self.search_chapter, 1)

        self.select_all_btn = QPushButton("全选")
        self.select_all_btn.clicked.connect(self.on_select_all_chapters)
        toc_tools.addWidget(self.select_all_btn)

        self.select_none_btn = QPushButton("取消")
        self.select_none_btn.clicked.connect(self.on_select_none_chapters)
        toc_tools.addWidget(self.select_none_btn)

        toc_layout.addLayout(toc_tools)

        self.chapter_list = QListWidget()
        self.chapter_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        toc_layout.addWidget(self.chapter_list, 1)

        self.chapter_tree = QTreeWidget()
        self.chapter_tree.setHeaderHidden(True)
        self.chapter_tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.chapter_tree.setVisible(False)
        toc_layout.addWidget(self.chapter_tree, 1)

        toc_note = QLabel("注：Novelia来源仅支持整本下载，章节选择用于浏览。哔哩轻小说支持分卷下载。")
        toc_note.setStyleSheet("color: #888; font-size: 11px;")
        toc_note.setWordWrap(True)
        toc_layout.addWidget(toc_note)

        toc_group.setLayout(toc_layout)
        toc_group.setMinimumWidth(400)
        self.novel_splitter.addWidget(toc_group)

        self.novel_splitter.setSizes([420, 680])

        novel_layout.addWidget(self.novel_splitter)

        self.tabs.addTab(novel_widget, "小说下载")

    def _init_history_tab(self):
        history_widget = QWidget()
        history_layout = QVBoxLayout(history_widget)
        history_layout.setContentsMargins(0, 0, 0, 0)

        tools = QHBoxLayout()
        self.refresh_history_btn = QPushButton("刷新记录")
        self.refresh_history_btn.clicked.connect(self.refresh_history)
        tools.addWidget(self.refresh_history_btn)

        self.clear_record_btn = QPushButton("清空记录")
        self.clear_record_btn.clicked.connect(self.on_clear_records)
        tools.addWidget(self.clear_record_btn)
        tools.addStretch(1)
        history_layout.addLayout(tools)

        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["小说ID", "模式", "文件路径", "下载时间", "文件哈希"])
        self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        history_layout.addWidget(self.history_table, 1)

        self.tabs.addTab(history_widget, "下载记录")
        self.refresh_history()

    def _update_login_status(self):
        source_name = self.source_combo.currentText()

        if self.spider.is_logged_in():
            self.login_btn.setText("退出登录")
            self.user_label.setText(f"已登录: {self.spider.account.username}")
            self.user_label.setStyleSheet("color: #18a058;")
            self.search_btn.setEnabled(True)
            self.login_hint_label.setVisible(False)
            self._load_default_novels()
        else:
            self.login_btn.setText("登录")
            self.user_label.setText("未登录")
            self.user_label.setStyleSheet("color: #999;")
            self.search_btn.setEnabled(False)

            if source_name == "哔哩轻小说":
                self.login_hint_label.setVisible(False)
                self._load_linovelib_rank()
            else:
                self.login_hint_label.setVisible(True)
                self.search_result_list.clear()
                self.page_label.setText("成为小说家")
                self.prev_page_btn.setEnabled(False)
                self.next_page_btn.setEnabled(False)

    def _load_default_novels(self):
        if not self.spider.is_logged_in():
            return

        source_data = self.source_combo.currentData()
        providers = source_data if source_data else ["syosetu"]
        source_name = self.source_combo.currentText()

        if source_name == "哔哩轻小说":
            self._load_linovelib_rank()
            return

        self.status_label.setText(f"正在加载 {source_name}...")
        self.log_text.append(f"加载 {source_name} 列表...")

        self.search_thread = SearchThread(self.spider, "", 0, 1, 0, providers)
        self.search_thread.finished_signal.connect(self._on_default_novels_loaded)
        self.search_thread.error_signal.connect(self._on_default_novels_error)
        self.search_thread.start()

    def _on_default_novels_loaded(self, results, current_page, total_pages, has_more):
        self.search_results = results
        self.current_search_page = current_page
        self.total_search_pages = total_pages
        self.has_more = has_more
        self._display_novel_results(results, current_page, total_pages, has_more, is_default=True)
        source_name = self.source_combo.currentText()
        self.status_label.setText(f"已加载 {source_name}，共 {len(results)} 部")
        self.log_text.append(f"已加载 {source_name}，共 {len(results)} 部")

    def _on_default_novels_error(self, error_msg):
        source_name = self.source_combo.currentText()
        self.status_label.setText("加载失败")
        self.log_text.append(f"加载 {source_name} 失败: {error_msg}")

    def _load_linovelib_rank(self):
        self.status_label.setText("正在加载哔哩轻小说排行榜...")
        self.log_text.append("加载哔哩轻小说排行榜...")
        
        self.linovelib_rank_thread = LinovelibRankThread(
            self.linovelib_spider, self.linovelib_rank_type, self.linovelib_current_page
        )
        self.linovelib_rank_thread.finished_signal.connect(self.on_linovelib_rank_loaded)
        self.linovelib_rank_thread.error_signal.connect(self.on_linovelib_rank_error)
        self.linovelib_rank_thread.start()

    def on_linovelib_rank_loaded(self, items):
        self.search_result_list.clear()
        for rank_item in items:
            display = f"{rank_item.title}\n"
            if rank_item.intro:
                display += f"  简介: {rank_item.intro[:80]}..."
            item = QListWidgetItem(display)
            item.setData(Qt.UserRole, {
                "source": "linovelib",
                "novel_id": rank_item.novel_id,
                "title": rank_item.title,
                "author": rank_item.author,
                "cover": rank_item.cover
            })
            self.search_result_list.addItem(item)

        self.page_label.setText(f"哔哩轻小说 第 {self.linovelib_current_page} 页 (共 {len(items)} 部)")
        self.prev_page_btn.setEnabled(self.linovelib_current_page > 1)
        self.next_page_btn.setEnabled(len(items) >= 30)
        self.status_label.setText(f"已加载哔哩轻小说，共 {len(items)} 部")
        self.log_text.append(f"已加载哔哩轻小说，共 {len(items)} 部")

    def on_linovelib_rank_error(self, error_msg):
        self.status_label.setText("加载失败")
        self.log_text.append(error_msg)
        QMessageBox.critical(self, "错误", error_msg)

    def on_login_clicked(self):
        if self.spider.is_logged_in():
            reply = QMessageBox.question(
                self, "确认", "确定要退出登录吗？",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.spider.logout()
                self._update_login_status()
                self.log_text.append("已退出登录")
        else:
            dialog = LoginDialog(self)
            if dialog.exec_() == QDialog.Accepted:
                username, password = dialog.get_credentials()
                if not username or not password:
                    QMessageBox.warning(self, "提示", "请输入账号和密码")
                    return
                self._do_login(username, password)

    def _do_login(self, username, password):
        self.login_btn.setEnabled(False)
        self.status_label.setText("正在登录...")
        self.log_text.append(f"正在登录: {username}")

        self.login_thread = LoginThread(self.spider, username, password)
        self.login_thread.finished_signal.connect(self.on_login_finished)
        self.login_thread.error_signal.connect(self.on_login_error)
        self.login_thread.start()

    def on_login_finished(self, success):
        self.login_btn.setEnabled(True)
        if success:
            self._update_login_status()
            self.status_label.setText("登录成功")
            self.log_text.append("登录成功！")
            QMessageBox.information(self, "成功", "登录成功！")
        else:
            self.status_label.setText("登录失败")
            self.log_text.append("登录失败")
            QMessageBox.warning(self, "失败", "登录失败，请检查账号密码")

    def on_login_error(self, error_msg):
        self.login_btn.setEnabled(True)
        self.status_label.setText("登录失败")
        self.log_text.append(error_msg)
        QMessageBox.critical(self, "错误", error_msg)

    def on_search(self):
        if not self.spider.is_logged_in():
            QMessageBox.warning(self, "提示", "请先登录后再使用搜索功能")
            return

        source_name = self.source_combo.currentText()
        if source_name == "哔哩轻小说":
            self.status_label.setText("哔哩轻小说来源不支持搜索，请直接浏览排行榜")
            self.log_text.append("哔哩轻小说来源不支持搜索")
            return

        query = self.search_input.text().strip()

        self.current_search_query = query
        self.current_search_page = 0
        self._do_search(query, 0)

    def _do_search(self, query, page):
        sort_name = self.sort_combo.currentText()
        sort = self.sort_combo.currentData()
        type_filter = self.type_combo.currentData()

        source_data = self.source_combo.currentData()
        providers = source_data if source_data else ["syosetu"]

        self.current_sort_name = sort_name

        self.search_btn.setEnabled(False)
        self.prev_page_btn.setEnabled(False)
        self.next_page_btn.setEnabled(False)
        source_name = self.source_combo.currentText()
        self.status_label.setText(f"正在搜索 {source_name}: {query} (第{page + 1}页)...")
        self.log_text.append(f"搜索 {source_name}: {query} (第{page + 1}页, 排序={sort_name}, 状态={type_filter})")

        self.search_thread = SearchThread(self.spider, query, page, sort, type_filter, providers)
        self.search_thread.finished_signal.connect(self.on_search_finished)
        self.search_thread.error_signal.connect(self.on_search_error)
        self.search_thread.start()

    def on_source_changed(self):
        source_name = self.source_combo.currentText()
        is_linovelib = source_name == "哔哩轻小说"

        if is_linovelib:
            self.search_input.setEnabled(False)
            self.search_btn.setEnabled(False)
            self.sort_combo.setEnabled(False)
            self.type_combo.setEnabled(False)
            self.linovelib_rank_combo.setEnabled(True)
            self.min_chapter_input.setEnabled(False)
            self.login_hint_label.setVisible(False)
            self.linovelib_current_page = 1
            self._load_linovelib_rank()
        else:
            self.search_input.setEnabled(True)
            self.linovelib_rank_combo.setEnabled(False)
            self.min_chapter_input.setEnabled(True)

            if self.spider.is_logged_in():
                self.search_btn.setEnabled(True)
                self.sort_combo.setEnabled(True)
                self.type_combo.setEnabled(True)
                self._load_default_novels()
            else:
                self.search_btn.setEnabled(False)
                self.sort_combo.setEnabled(True)
                self.type_combo.setEnabled(True)
                self.login_hint_label.setVisible(True)
                self.search_result_list.clear()

    def on_linovelib_rank_type_changed(self):
        self.linovelib_rank_type = self.linovelib_rank_combo.currentData()
        self.linovelib_current_page = 1
        self._load_linovelib_rank()

    def on_filter_changed(self):
        source_name = self.source_combo.currentText()

        if source_name == "哔哩轻小说":
            self.linovelib_current_page = 1
            self._load_linovelib_rank()
            return

        if not self.spider.is_logged_in():
            return

        if self.search_results:
            self.current_search_page = 0
            query = self.search_input.text().strip()
            self._do_search(query, 0)

    def on_local_filter_changed(self):
        if not self.spider.is_logged_in():
            return

        if self.search_results:
            self._display_novel_results(self.search_results, self.current_search_page,
                                       self.total_search_pages, self.has_more,
                                       is_default=not self.current_search_query)

    def on_search_finished(self, results, current_page, total_pages, has_more):
        self.search_btn.setEnabled(True)
        self.search_results = results
        self.current_search_page = current_page
        self.total_search_pages = total_pages
        self.has_more = has_more

        self._display_novel_results(results, current_page, total_pages, has_more, is_default=False)

        filtered_count = len(self._apply_local_filters(results))
        self.status_label.setText(f"搜索完成，本页显示 {filtered_count} 条结果")
        self.log_text.append(f"搜索完成，第{current_page + 1}/{total_pages}页，本页显示{filtered_count}/{len(results)}条")

    def _display_novel_results(self, results, current_page, total_pages, has_more, is_default=False):
        self.login_hint_label.setVisible(False)

        filtered_results = self._apply_local_filters(results)

        self.search_result_list.clear()
        for item in filtered_results:
            title = item.title_zh or item.title_jp
            display = f"{title}\n"
            display += f"  来源: {item.provider_id} | 章节: {item.total} | 状态: {item.type} | 更新: {self._format_timestamp(item.update_at)}"
            list_item = QListWidgetItem(display)
            list_item.setData(Qt.UserRole, item)
            self.search_result_list.addItem(list_item)

        source_name = self.source_combo.currentText()
        if is_default:
            self.page_label.setText(f"{source_name} (共 {len(filtered_results)} 部)")
        else:
            self.page_label.setText(f"{source_name} 第 {current_page + 1} / {total_pages} 页 (本页{len(filtered_results)}/{len(results)}条)")

        self.prev_page_btn.setEnabled(not is_default and current_page > 0)
        self.next_page_btn.setEnabled(not is_default and has_more)

    def _apply_local_filters(self, results):
        min_chapter_str = self.min_chapter_input.text().strip()
        min_chapter = 0

        if min_chapter_str:
            try:
                min_chapter = int(min_chapter_str)
            except ValueError:
                pass

        if min_chapter <= 0:
            return results

        filtered = []
        for item in results:
            if item.total >= min_chapter:
                filtered.append(item)
        return filtered

    def on_search_error(self, error_msg):
        self.search_btn.setEnabled(True)
        self.prev_page_btn.setEnabled(True)
        self.next_page_btn.setEnabled(True)
        self.status_label.setText("搜索失败")
        self.log_text.append(error_msg)
        QMessageBox.critical(self, "错误", error_msg)

    def on_prev_page(self):
        source_name = self.source_combo.currentText()
        if source_name == "哔哩轻小说":
            if self.linovelib_current_page > 1:
                self.linovelib_current_page -= 1
                self._load_linovelib_rank()
            return
        if self.current_search_page > 0:
            self._do_search(self.current_search_query, self.current_search_page - 1)

    def on_next_page(self):
        source_name = self.source_combo.currentText()
        if source_name == "哔哩轻小说":
            self.linovelib_current_page += 1
            self._load_linovelib_rank()
            return
        if self.has_more:
            self._do_search(self.current_search_query, self.current_search_page + 1)

    def on_search_result_double_clicked(self, item):
        self._load_search_result(item)

    def on_load_selected_search_result(self):
        current = self.search_result_list.currentItem()
        if current:
            self._load_search_result(current)
        else:
            QMessageBox.warning(self, "提示", "请先选择一个搜索结果")

    def _load_search_result(self, item):
        result = item.data(Qt.UserRole)
        if not result:
            return
        if isinstance(result, dict) and result.get("source") == "linovelib":
            self.url_input.setText(f"https://www.linovelib.com/novel/{result['novel_id']}.html")
            self.tabs.setCurrentIndex(1)
            self.on_load_novel()
        elif hasattr(result, "novel_url"):
            url = result.novel_url()
            self.url_input.setText(url)
            self.tabs.setCurrentIndex(1)
            self.on_load_novel()

    def _format_timestamp(self, ts):
        if not ts:
            return "未知"
        from datetime import datetime
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")

    def on_load_novel(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "提示", "请输入小说URL")
            return

        self.load_btn.setEnabled(False)
        self.status_label.setText("正在加载小说信息...")
        self.log_text.append(f"正在加载: {url}")

        # 检测是否是 linovelib URL
        if "linovelib.com" in url:
            self.load_thread = LinovelibLoadThread(self.linovelib_spider, url)
            self.load_thread.finished_signal.connect(self.on_novel_loaded)
            self.load_thread.error_signal.connect(self.on_load_error)
            self.load_thread.start()
        else:
            self.load_thread = LoadNovelThread(self.spider, url)
            self.load_thread.finished_signal.connect(self.on_novel_loaded)
            self.load_thread.error_signal.connect(self.on_load_error)
            self.load_thread.start()

    def _is_linovelib_novel(self, info):
        return hasattr(info, 'volumes') and hasattr(info, 'tags')

    def on_novel_loaded(self, info):
        self.current_novel = info
        self.load_btn.setEnabled(True)

        if self._is_linovelib_novel(info):
            self._on_linovelib_novel_loaded(info)
        else:
            self._on_normal_novel_loaded(info)

    def _on_normal_novel_loaded(self, info):
        self.status_label.setText(f"加载成功: {info.title_zh or info.title_jp}")

        self.novel_title_label.setText(info.title_zh or info.title_jp)
        author_str = "、".join(info.authors) if info.authors else "未知"
        self.novel_meta_label.setText(
            f"作者: {author_str}\n总章节: {info.total_chapters}  |  ID: {info.novel_id}  |  来源: {info.site}"
        )

        jp_exists = self.spider.download_manager.is_downloaded(info.novel_id, "jp", "epub", "jp")
        zh_exists = self.spider.download_manager.is_downloaded(info.novel_id, "zh-jp", "epub", "zh-jp")
        status_parts = []
        if jp_exists:
            status_parts.append("原文已下载")
        if zh_exists:
            status_parts.append("机翻已下载")
        if status_parts:
            self.novel_status_label.setText("下载状态: " + "、".join(status_parts))
        else:
            self.novel_status_label.setText("尚未下载")

        self.novel_intro_label.setText(info.intro_zh or info.intro_jp)
        self.novel_intro_label.setVisible(bool(info.intro_zh or info.intro_jp))

        self.chapter_list.setVisible(True)
        self.chapter_tree.setVisible(False)
        self.linovelib_vol_widget.setVisible(False)

        self.chapter_list.clear()
        for chap in info.toc:
            item = QListWidgetItem(chap.display_name())
            item.setData(Qt.UserRole, chap)
            self.chapter_list.addItem(item)

        self.log_text.append(
            f"成功加载《{info.title_zh or info.title_jp}》，共 {info.total_chapters} 章"
        )

    def _on_linovelib_novel_loaded(self, info):
        self.linovelib_novel_info = info
        self.status_label.setText(f"加载成功: {info.title}")

        self.novel_title_label.setText(info.title)
        meta_parts = []
        if info.author:
            meta_parts.append(f"作者: {info.author}")
        meta_parts.append(f"总章节: {info.total_chapters}")
        meta_parts.append(f"ID: {info.novel_id}")
        meta_parts.append("来源: 哔哩轻小说")
        self.novel_meta_label.setText("\n".join(meta_parts))

        status_parts = []
        if info.status:
            status_parts.append(f"状态: {info.status}")
        if info.word_count:
            status_parts.append(f"字数: {info.word_count}")
        if info.publisher:
            status_parts.append(f"出版: {info.publisher}")
        if status_parts:
            self.novel_status_label.setText(" | ".join(status_parts))
        else:
            self.novel_status_label.setText("")

        intro_text = info.intro
        if info.tags:
            intro_text = f"标签: {', '.join(info.tags)}\n\n{intro_text}"
        self.novel_intro_label.setText(intro_text)
        self.novel_intro_label.setVisible(bool(intro_text))

        self.chapter_list.setVisible(False)
        self.chapter_tree.setVisible(True)
        self.linovelib_vol_widget.setVisible(True)

        self._populate_linovelib_chapter_tree(info)
        self._populate_linovelib_vol_combo(info)

        self.log_text.append(
            f"成功加载《{info.title}》，共 {len(info.volumes)} 卷 {info.total_chapters} 章"
        )

    def _populate_linovelib_chapter_tree(self, info):
        self.chapter_tree.clear()
        for vol_idx, vol in enumerate(info.volumes):
            vol_item = QTreeWidgetItem(self.chapter_tree)
            vol_item.setText(0, f"📖 {vol.name} ({len(vol.chapters)}章)")
            vol_item.setData(0, Qt.UserRole, {"type": "volume", "volume": vol, "vol_idx": vol_idx})
            vol_item.setExpanded(False)

            for chap_idx, chap in enumerate(vol.chapters):
                chap_item = QTreeWidgetItem(vol_item)
                chap_item.setText(0, chap.title)
                chap_item.setData(0, Qt.UserRole, {
                    "type": "chapter",
                    "chapter": chap,
                    "volume": vol,
                    "vol_idx": vol_idx,
                    "chap_idx": chap_idx
                })

    def _populate_linovelib_vol_combo(self, info):
        self.linovelib_vol_combo.clear()
        self.linovelib_vol_combo.addItem("全本下载", None)
        for i, vol in enumerate(info.volumes):
            self.linovelib_vol_combo.addItem(f"第{i+1}卷: {vol.name}", vol)

    def on_load_error(self, error_msg):
        self.load_btn.setEnabled(True)
        self.status_label.setText("加载失败")
        self.log_text.append(error_msg)
        QMessageBox.critical(self, "错误", error_msg)

    def on_filter_chapters(self, text):
        source_name = self.source_combo.currentText()
        if source_name == "哔哩轻小说" and self.chapter_tree.isVisible():
            self._filter_chapter_tree(text)
        else:
            text = text.lower()
            for i in range(self.chapter_list.count()):
                item = self.chapter_list.item(i)
                chap = item.data(Qt.UserRole)
                if text in chap.title_zh.lower() or text in chap.title_jp.lower():
                    item.setHidden(False)
                else:
                    item.setHidden(True)

    def _filter_chapter_tree(self, text):
        text = text.lower()
        for i in range(self.chapter_tree.topLevelItemCount()):
            vol_item = self.chapter_tree.topLevelItem(i)
            vol_visible = False
            for j in range(vol_item.childCount()):
                chap_item = vol_item.child(j)
                chap_title = chap_item.text(0).lower()
                if text in chap_title:
                    chap_item.setHidden(False)
                    vol_visible = True
                else:
                    chap_item.setHidden(True)
            vol_item.setHidden(not vol_visible)
            if vol_visible and text:
                vol_item.setExpanded(True)

    def on_select_all_chapters(self):
        source_name = self.source_combo.currentText()
        if source_name == "哔哩轻小说" and self.chapter_tree.isVisible():
            self._select_all_tree_items(True)
        else:
            for i in range(self.chapter_list.count()):
                item = self.chapter_list.item(i)
                if not item.isHidden():
                    item.setSelected(True)

    def on_select_none_chapters(self):
        source_name = self.source_combo.currentText()
        if source_name == "哔哩轻小说" and self.chapter_tree.isVisible():
            self._select_all_tree_items(False)
        else:
            self.chapter_list.clearSelection()

    def _select_all_tree_items(self, select):
        for i in range(self.chapter_tree.topLevelItemCount()):
            vol_item = self.chapter_tree.topLevelItem(i)
            vol_item.setSelected(select)
            for j in range(vol_item.childCount()):
                chap_item = vol_item.child(j)
                if not chap_item.isHidden():
                    chap_item.setSelected(select)

    def on_download(self):
        if not self.current_novel:
            QMessageBox.warning(self, "提示", "请先加载小说")
            return

        if self._is_linovelib_novel(self.current_novel):
            self._on_linovelib_download()
        else:
            self._on_normal_download()

    def _on_normal_download(self):
        info = self.current_novel
        mode = self.mode_combo.currentData()
        file_type = self.format_combo.currentData()
        translations_mode = self.trans_mode_combo.currentData()

        translations = []
        if self.sakura_rb.isChecked():
            translations = ["sakura"]
        elif self.gpt_rb.isChecked():
            translations = ["gpt"]
        elif self.youdao_rb.isChecked():
            translations = ["youdao"]

        if mode != "jp" and not translations:
            QMessageBox.warning(self, "提示", "请选择一个翻译源")
            return

        chinese_filename = self.chinese_filename_cb.isChecked()
        skip_existing = self.skip_existing_cb.isChecked()

        selected_count = len(self.chapter_list.selectedItems())
        if selected_count > 0 and selected_count < info.total_chapters:
            reply = QMessageBox.information(
                self, "提示",
                f"您选择了 {selected_count} 个章节。\n\n注意：网站API目前仅支持整本下载，将下载完整的小说文件。",
                QMessageBox.Ok | QMessageBox.Cancel
            )
            if reply != QMessageBox.Ok:
                return

        self.download_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("下载中...")
        self.log_text.append(f"开始下载，模式: {self.mode_combo.currentText()}")

        self.download_thread = DownloadThread(
            self.spider, info, mode, file_type,
            translations, translations_mode, chinese_filename, skip_existing
        )
        self.download_thread.progress_signal.connect(self.on_download_progress)
        self.download_thread.finished_signal.connect(self.on_download_finished)
        self.download_thread.error_signal.connect(self.on_download_error)
        self.download_thread.start()

    def _on_linovelib_download(self):
        info = self.current_novel
        file_type = self.format_combo.currentData()
        volume = self.linovelib_vol_combo.currentData()

        vol_desc = volume.name if volume else "全本"
        reply = QMessageBox.question(
            self, "确认下载",
            f"确定要下载《{info.title}》\n - {vol_desc} \n格式: {file_type.upper()} 吗？",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        self.download_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("下载中...")
        self.log_text.append(f"开始下载哔哩轻小说: {info.title} ({vol_desc})")

        self.linovelib_download_thread = LinovelibDownloadThread(
            self.linovelib_spider, info, file_type, volume, "downloads"
        )
        self.linovelib_download_thread.progress_signal.connect(self.on_download_progress)
        self.linovelib_download_thread.finished_signal.connect(self.on_linovelib_download_finished)
        self.linovelib_download_thread.error_signal.connect(self.on_download_error)
        self.linovelib_download_thread.start()

    def on_linovelib_download_finished(self, filepath, file_type):
        self.download_btn.setEnabled(True)
        self.progress_bar.setValue(100)
        self.status_label.setText("下载完成")
        self.log_text.append(f"下载完成: {filepath}")
        self.refresh_history()
        QMessageBox.information(self, "完成", f"下载完成！\n\n文件路径: {filepath}")

    def on_download_progress(self, percent, msg):
        self.progress_bar.setValue(percent)
        self.status_label.setText(msg)
        if percent == 0 or percent == 100:
            self.log_text.append(msg)

    def on_download_finished(self, results):
        self.download_btn.setEnabled(True)
        self.progress_bar.setValue(100)
        self.status_label.setText("下载完成")

        summary = []
        for mode, info in results.items():
            mode_name = {"jp": "原文", "zh-jp": "机翻双语"}.get(mode, mode)
            status = "已跳过" if info.get("skipped") else "已下载"
            summary.append(f"{mode_name}: {status} - {info.get('path', '')}")

        self.log_text.append("=" * 40)
        self.log_text.append("下载完成:")
        for s in summary:
            self.log_text.append("  " + s)
        self.log_text.append("=" * 40)

        self.refresh_history()

        if self.current_novel:
            jp_exists = self.spider.download_manager.is_downloaded(
                self.current_novel.novel_id, "jp", "epub", "jp"
            )
            zh_exists = self.spider.download_manager.is_downloaded(
                self.current_novel.novel_id, "zh-jp", "epub", "zh-jp"
            )
            status_parts = []
            if jp_exists:
                status_parts.append("原文已下载")
            if zh_exists:
                status_parts.append("机翻已下载")
            if status_parts:
                self.novel_status_label.setText("下载状态: " + "、".join(status_parts))

        QMessageBox.information(self, "完成", "下载完成！\n\n" + "\n".join(summary))

    def on_download_error(self, error_msg):
        self.download_btn.setEnabled(True)
        self.status_label.setText("下载失败")
        self.log_text.append(error_msg)
        QMessageBox.critical(self, "错误", error_msg)

    def refresh_history(self):
        records = self.spider.download_manager.records
        self.history_table.setRowCount(0)

        for key, record in sorted(
            records.items(),
            key=lambda x: x[1].get("download_time", ""),
            reverse=True
        ):
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)

            mode_name = {
                "jp": "原文",
                "zh-jp": "机翻双语"
            }.get(record.get("mode", ""), record.get("mode", ""))

            self.history_table.setItem(row, 0, QTableWidgetItem(record.get("novel_id", "")))
            self.history_table.setItem(row, 1, QTableWidgetItem(mode_name))
            self.history_table.setItem(row, 2, QTableWidgetItem(record.get("filepath", "")))
            self.history_table.setItem(row, 3, QTableWidgetItem(record.get("download_time", "")))
            self.history_table.setItem(row, 4, QTableWidgetItem(record.get("file_hash", "")[:16] + "..."))

    def on_open_download_folder(self):
        path = os.path.abspath(self.spider.download_dir)
        os.makedirs(path, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def on_clear_records(self):
        reply = QMessageBox.question(
            self, "确认", "确定要清空所有下载记录吗？（不会删除已下载的文件）",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.spider.download_manager.records = {}
            self.spider.download_manager._save_records()
            self.refresh_history()
            self.log_text.append("已清空下载记录")

    def closeEvent(self, event):
        try:
            self.spider.close()
            self.linovelib_spider.close()
        except Exception:
            pass
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    font = QFont("Microsoft YaHei", 9)
    app.setFont(font)

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

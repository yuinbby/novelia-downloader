# Novelia 轻小说下载器

一个轻小说下载工具

## ✨ 功能特性

### 📚 支持
- **Novelia** 
- **哔哩轻小说** 

## 📦 安装

```bash
# 克隆仓库
git clone https://github.com/yourusername/novelia-downloader.git
cd novelia-downloader

# 安装依赖
pip install -r requirements.txt

# 安装 EPUB 支持（可选）
pip install ebooklib
```

## 🚀 运行
py main.py
## 📁 项目结构

```
novelia-downloader/
├── main.py              # GUI主程序
├── main_cli.py          # 命令行工具
├── novel_spider.py      # 爬虫核心模块
├── requirements.txt     # 依赖列表
├── downloads/           # 下载目录
│   └── download_record.json  # 下载记录
└── bili_novel_packer-master/  # 参考项目（哔哩轻小说解析）
```

## 🎯 使用说明

### 1. 登录
- 点击右上角"登录"按钮
- 输入 Novelia 账号密码
- 登录状态自动保存

### 2. 搜索小说
- 在搜索框输入小说名或作者名
- 选择来源平台
- 点击搜索或按回车键

### 3. 下载小说
- 选择要下载的章节（支持全选/多选）
- 选择文件格式（EPUB/TXT）
- 点击"一键下载"

- [bili_novel_packer](https://github.com/montaro2017/bili_novel_packer) - 参考了哔哩轻小说的解析逻辑
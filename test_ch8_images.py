from novel_spider import LinovelibSpider
from bs4 import BeautifulSoup

s = LinovelibSpider()
info = s.get_novel_info('3765')

# 检查第8章"终章"的图片位置
chap = info.volumes[0].chapters[7]  # 第8章（索引从0开始）
print(f'章节: {chap.title}')

content_data = s.get_chapter_content_with_images(info.novel_id, chap.chapter_id)
html = content_data.get('html', '')

soup = BeautifulSoup(html, 'html.parser')
elements = soup.find_all(['p', 'img', 'div'])
print(f'\n元素总数: {len(elements)}')
print('--- 元素序列 ---')
for i, elem in enumerate(elements):
    if elem.name == 'img':
        print(f'{i}. [图片] src={elem.get("src", "")[:60]}...')
    else:
        text = elem.get_text(strip=True)[:60]
        print(f'{i}. [{elem.name}] {text}')
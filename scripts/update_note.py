#!/usr/bin/env python3
"""noteのRSSを読み、public/index.html の記事一覧(NOTE:START〜NOTE:END)を書き換える。

使い方: python3 scripts/update_note.py [手元のRSSファイル]
取得や解析に失敗したら index.html には触らず、エラーで終了する。
"""
import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

NOTE_URL = "https://note.com/dream_tact_2026"
MAX_ITEMS = 12
EXCERPT_LEN = 80
INDEX = Path(__file__).resolve().parent.parent / "public" / "index.html"
THUMB = "{http://search.yahoo.com/mrss/}thumbnail"
GREETING = re.compile(r"^こんにちは、\s*DreamTact[^。]*です。\s*")


def load_rss():
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).read_bytes()
    req = urllib.request.Request(NOTE_URL + "/rss", headers={"User-Agent": "DreamTactHP"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read()


def excerpt(raw):
    text = re.sub(r"<a [^>]*>続きをみる</a>\s*$", "", raw)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"(?<=[^\x00-\x7f]) | (?=[^\x00-\x7f])", "", text)
    text = GREETING.sub("", text)
    return text if len(text) <= EXCERPT_LEN else text[:EXCERPT_LEN] + "…"


def parse(data):
    items = {}
    for node in ET.fromstring(data).iter("item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not title or not link.startswith("https://note.com/"):
            continue
        thumb = (node.findtext(THUMB) or "").strip()
        if not thumb.startswith("https://assets.st-note.com/"):
            thumb = ""
        # 同じタイトルの記事が重複していたら、画像のあるほうを1つだけ載せる
        if title in items and (items[title]["thumb"] or not thumb):
            continue
        items[title] = {
            "title": title,
            "link": link,
            "thumb": thumb,
            "date": parsedate_to_datetime(node.findtext("pubDate")),
            "text": excerpt(node.findtext("description") or ""),
        }
    return sorted(items.values(), key=lambda i: i["date"], reverse=True)[:MAX_ITEMS]


def card(item):
    e = html.escape
    if item["thumb"]:
        img = f'<img src="{e(item["thumb"])}" alt="" loading="lazy" width="800" height="418">'
    else:
        img = '<span class="note-noimg">NO IMAGE</span>'
    return f"""          <a class="note-card" href="{e(item['link'])}" target="_blank" rel="noopener noreferrer">
            <div class="note-thumb">{img}</div>
            <div class="note-body">
              <time class="note-date" datetime="{item['date']:%Y-%m-%d}">{item['date']:%Y.%m.%d}</time>
              <h3 class="note-title">{e(item['title'])}</h3>
              <p class="note-text">{e(item['text'])}</p>
              <span class="note-more">続きをnoteで読む &gt;</span>
            </div>
          </a>"""


def main():
    items = parse(load_rss())
    if not items:
        sys.exit("記事が1件も取れなかったため、更新を中止しました")
    page = INDEX.read_text(encoding="utf-8")
    block = "\n".join(card(i) for i in items)
    page, count = re.subn(
        r"(<!-- NOTE:START[^>]*-->\n).*?([ ]*<!-- NOTE:END -->)",
        lambda m: m[1] + block + "\n" + m[2],
        page,
        flags=re.S,
    )
    if count != 1:
        sys.exit("index.html に NOTE:START / NOTE:END の目印が見つかりません")
    INDEX.write_text(page, encoding="utf-8")
    print(f"{len(items)}件の記事を反映しました")


if __name__ == "__main__":
    main()

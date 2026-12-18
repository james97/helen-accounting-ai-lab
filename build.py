#!/usr/bin/env python3
"""Static site generator for Helen's Accounting AI Lab.

Reads episodes.json and generates:
  - index.html (static crawlable hub with <a> links to every episode page)
  - <slug>/index.html (dedicated SEO landing page per episode with VideoObject + HowTo JSON-LD)
  - sitemap.xml
  - robots.txt
"""

from __future__ import annotations

import datetime
import html
import json
import pathlib
import re
import subprocess
from urllib.parse import parse_qs, urlparse

BASE_URL = "https://james97.github.io/helen-accounting-ai-lab"
CHANNEL_URL = "https://www.youtube.com/@HelenAccountingLab"
GA_ID = "G-K2X6G90F31"
SITE_DIR = pathlib.Path(__file__).resolve().parent


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def extract_youtube_id(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "youtu.be" in host:
        return parsed.path.strip("/").split("/")[0]
    if "youtube.com" in host:
        if parsed.path.startswith("/shorts/"):
            return parsed.path.split("/shorts/")[1].split("/")[0]
        qs = parse_qs(parsed.query)
        if "v" in qs:
            return qs["v"][0]
    raise ValueError(f"Unsupported YouTube URL format: {url}")


def duration_to_iso8601(duration: str) -> str:
    parts = [int(p) for p in duration.strip().split(":")]
    if len(parts) == 2:
        m, s = parts
        return f"PT{m}M{s}S"
    if len(parts) == 3:
        h, m, s = parts
        return f"PT{h}H{m}M{s}S"
    raise ValueError(f"Unsupported duration format: {duration}")


def jsonld_script(data: dict) -> str:
    raw = json.dumps(data, indent=2, ensure_ascii=False).replace("</", "<\\/")
    return f'  <script type="application/ld+json">\n{raw}\n  </script>'


def ga_snippet() -> str:
    return f"""  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{GA_ID}');
  </script>"""


def privacy_notice_html() -> str:
    return """    <div class="notice">
      <strong>Privacy &amp; Audit Note:</strong> Every practice file uses <strong>100% synthetic data</strong> for safe testing. For real company books, remove sensitive columns (like vendor names, employee emails, or bank/card numbers), lock <code>Row_ID</code>, use only a company-approved AI workspace, and always verify flagged leads against source PDFs and bank records.
    </div>"""


def render_file_buttons(ep: dict, prefix: str) -> str:
    items = []
    for f in ep["files"]:
        fn = f["filename"]
        ext = fn[fn.rfind(".") :].lower() if "." in fn else ".file"
        href = f'{prefix}{f["path"]}'
        items.append(
            f"""          <a class="file-btn" href="{esc(href)}" download="{esc(fn)}" data-episode-id="{esc(ep['id'])}" data-episode-number="{esc(ep['number'])}" data-filename="{esc(fn)}" data-ext="{esc(ext.lstrip('.'))}">
            <div>
              <span class="file-name">{esc(f['label'])}</span>
              <span class="file-sub">{esc(fn)} · {esc(f['size'])} · SHA-256 {esc(f['sha256'])}</span>
            </div>
            <span class="dl-tag" aria-hidden="true">⬇ {esc(ext)}</span>
          </a>"""
        )
    return "\n".join(items)


def render_homepage(episodes: list[dict]) -> str:
    page_url = f"{BASE_URL}/"
    og_image = f"{BASE_URL}/assets/helen-avatar.png"
    meta_desc = (
        "Download 100% synthetic Excel and PDF accounting practice files with copy-paste "
        "deterministic ChatGPT & Claude prompts — PDF invoices, bank reconciliations, "
        "trial balance statements, and multi-sheet merges."
    )

    item_list = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Helen's Accounting AI Lab — Free Practice Files & Prompts",
        "url": page_url,
        "description": meta_desc,
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx,
                    "name": ep["seoTitle"],
                    "url": f"{BASE_URL}/{ep['slug']}/",
                }
                for idx, ep in enumerate(episodes, start=1)
            ],
        },
    }

    cards = []
    for idx, ep in enumerate(episodes):
        ep_href = f"{ep['slug']}/"
        prompt_id = f"prompt-code-{ep['id']}"
        prompt_heading_id = f"prompt-heading-{ep['id']}"
        img_attrs = 'fetchpriority="high"' if idx == 0 else 'loading="lazy"'
        files_html = render_file_buttons(ep, prefix="")
        yt_btn_html = (
            f'<a class="yt-inline-link" href="{esc(ep["youtubeUrl"])}" target="_blank" rel="noopener" data-track="watch_video" data-episode-id="{esc(ep["id"])}" data-episode-number="{esc(ep["number"])}">▶ Watch on YouTube</a>'
            if ep.get("youtubeUrl")
            else f'<a class="yt-inline-link" href="{esc(CHANNEL_URL)}" target="_blank" rel="noopener">▶ Releasing {esc(ep["date"])} on YouTube</a>'
        )
        cards.append(
            f"""      <article class="episode-card" id="{esc(ep['id'])}">
        <div class="ep-top">
          <a class="ep-thumb-link" href="{esc(ep_href)}">
            <img src="{esc(ep['thumb'])}" alt="{esc(ep['number'])}: {esc(ep['seoTitle'])}" width="1280" height="720" {img_attrs}>
            <span class="ep-duration">{esc(ep['duration'])}</span>
          </a>
          <div class="ep-info">
            <div class="ep-meta">
              <span class="badge">{esc(ep['number'])}</span>
              <span class="badge neutral">{esc(ep['category'])}</span>
              <span class="badge neutral">{esc(ep['date'])}</span>
            </div>
            <h2><a class="ep-title-link" href="{esc(ep_href)}">{esc(ep['seoTitle'])}</a></h2>
            <p>{esc(ep['summary'])}</p>
            <div class="ep-result">✓ {esc(ep['keyResult'])}</div>
            <div class="ep-actions">
              <a class="kit-link-btn" href="{esc(ep_href)}">Open Full Guide, Video &amp; Prompt →</a>
              {yt_btn_html}
            </div>
          </div>
        </div>
        <div class="ep-body">
          <div>
            <h3 class="section-title">1. Download Synthetic Practice Files</h3>
            <div class="files-grid">
{files_html}
            </div>
          </div>
          <div>
            <div class="prompt-head">
              <h3 class="section-title" id="{esc(prompt_heading_id)}" style="margin:0;">2. Copy-Paste AI Prompt (ChatGPT / Claude / Gemini)</h3>
              <span class="copy-wrap">
                <button class="copy-btn" type="button" command="--copy" commandfor="{esc(prompt_id)}" data-episode-id="{esc(ep['id'])}" data-episode-number="{esc(ep['number'])}">Copy Prompt</button>
                <span class="copy-status" role="status"></span>
              </span>
            </div>
            <pre class="prompt-box" role="region" aria-labelledby="{esc(prompt_heading_id)}" tabindex="0"><code id="{esc(prompt_id)}">{esc(ep['prompt'])}</code></pre>
          </div>
        </div>
      </article>"""
        )

    cards_html = "\n\n".join(cards)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Helen's Accounting AI Lab — Free Excel &amp; PDF Practice Files + ChatGPT Prompts</title>
  <meta name="description" content="{esc(meta_desc)}">
  <link rel="canonical" href="{esc(page_url)}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="Helen's Accounting AI Lab — Free Practice Files &amp; Prompts">
  <meta property="og:description" content="{esc(meta_desc)}">
  <meta property="og:url" content="{esc(page_url)}">
  <meta property="og:image" content="{esc(og_image)}">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" type="image/png" href="assets/helen-avatar.png">
  <link rel="stylesheet" href="styles.css">
{ga_snippet()}
{jsonld_script(item_list)}
</head>
<body>
  <div class="wrap">
    <header>
      <div class="brand">
        <img src="assets/helen-avatar.png" alt="Helen's Accounting AI Lab" width="64" height="64">
        <div>
          <h1>Helen's Accounting AI Lab</h1>
          <p>Free 100% synthetic Excel &amp; PDF practice files + copy-paste deterministic AI prompts — zero formulas required.</p>
        </div>
      </div>
      <a class="yt-btn" href="{esc(CHANNEL_URL)}" target="_blank" rel="noopener">
        ▶ Watch on YouTube
      </a>
    </header>

{privacy_notice_html()}

    <main id="episodes-root">
{cards_html}
    </main>

    <footer>
      Helen's Accounting AI Lab · 100% synthetic educational workflow templates only — not tax, audit, or legal advice.
    </footer>
  </div>

  <script src="app.js" defer></script>
</body>
</html>
"""


def render_episode_page(ep: dict, episodes: list[dict], index: int) -> str:
    yt_url = (ep.get("youtubeUrl") or "").strip()
    video_id = extract_youtube_id(yt_url) if yt_url else ""
    embed_url = f"https://www.youtube-nocookie.com/embed/{video_id}" if video_id else ""
    canonical_url = f"{BASE_URL}/{ep['slug']}/"
    thumb_abs = f"{BASE_URL}/{ep['thumb']}"
    iso_duration = duration_to_iso8601(ep["duration"])
    prompt_id = f"prompt-code-{ep['id']}"
    prompt_heading_id = f"prompt-heading-{ep['id']}"

    graph = []
    if video_id:
        graph.append(
            {
                "@type": "VideoObject",
                "name": ep["seoTitle"],
                "description": ep["metaDescription"],
                "thumbnailUrl": [thumb_abs],
                "uploadDate": f"{ep['date']}T09:00:00-05:00",
                "duration": iso_duration,
                "embedUrl": f"https://www.youtube.com/embed/{video_id}",
                "contentUrl": yt_url,
                "publisher": {
                    "@type": "Organization",
                    "name": "Helen's Accounting AI Lab",
                    "url": f"{BASE_URL}/",
                },
            }
        )
    graph.extend(
        [
            {
                "@type": "HowTo",
                "name": ep["seoTitle"],
                "description": ep["summary"],
                "totalTime": iso_duration,
                "step": [
                    {
                        "@type": "HowToStep",
                        "position": pos,
                        "name": f"Step {pos}",
                        "text": step_text,
                    }
                    for pos, step_text in enumerate(ep["howToSteps"], start=1)
                ],
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "All Practice Kits",
                        "item": f"{BASE_URL}/",
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": f"{ep['number']}: {ep['category']}",
                        "item": canonical_url,
                    },
                ],
            },
        ]
    )
    json_ld = {"@context": "https://schema.org", "@graph": graph}

    if video_id:
        video_section_html = f"""        <section class="detail-section" aria-labelledby="video-heading">
          <h2 id="video-heading">3. Video Walkthrough ({esc(ep['duration'])})</h2>
          <div class="video-embed">
            <iframe
              src="{esc(embed_url)}"
              title="{esc(ep['seoTitle'])}"
              loading="lazy"
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
              referrerpolicy="strict-origin-when-cross-origin"
              allowfullscreen
            ></iframe>
          </div>
          <div class="video-caption">
            <span>Prefer watching on YouTube with chapters and comments?</span>
            <a class="yt-inline-link" href="{esc(yt_url)}" target="_blank" rel="noopener" data-track="watch_video" data-episode-id="{esc(ep['id'])}" data-episode-number="{esc(ep['number'])}">▶ Open {esc(ep['number'])} on YouTube</a>
          </div>
        </section>"""
    else:
        video_section_html = f"""        <section class="detail-section" aria-labelledby="video-heading">
          <h2 id="video-heading">3. Video Walkthrough ({esc(ep['duration'])})</h2>
          <div class="video-caption">
            <span>Scheduled for release on {esc(ep['date'])} at 9:00 AM EST. Download the practice workbooks and prompt above to test immediately.</span>
            <a class="yt-inline-link" href="{esc(CHANNEL_URL)}" target="_blank" rel="noopener">▶ Visit Helen's Accounting AI Lab on YouTube</a>
          </div>
        </section>"""

    files_html = render_file_buttons(ep, prefix="../")
    steps_html = "\n".join(f"          <li>{esc(s)}</li>" for s in ep["howToSteps"])

    # Pick up to 3 related episodes (neighbors first, then latest others)
    related_indices = []
    for candidate in (index - 1, index + 1, 0, 1, 2, 3):
        if 0 <= candidate < len(episodes) and candidate != index and candidate not in related_indices:
            related_indices.append(candidate)
        if len(related_indices) == 3:
            break

    related_cards = []
    for r_idx in related_indices:
        rel = episodes[r_idx]
        related_cards.append(
            f"""          <a class="related-card" href="../{esc(rel['slug'])}/">
            <span class="badge">{esc(rel['number'])}</span>
            <span class="rel-title">{esc(rel['seoTitle'])}</span>
            <span class="rel-meta">{esc(rel['category'])} · {esc(rel['duration'])}</span>
          </a>"""
        )
    related_html = "\n".join(related_cards)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(ep['seoTitle'])}</title>
  <meta name="description" content="{esc(ep['metaDescription'])}">
  <link rel="canonical" href="{esc(canonical_url)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(ep['seoTitle'])}">
  <meta property="og:description" content="{esc(ep['metaDescription'])}">
  <meta property="og:url" content="{esc(canonical_url)}">
  <meta property="og:image" content="{esc(thumb_abs)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(ep['seoTitle'])}">
  <meta name="twitter:description" content="{esc(ep['metaDescription'])}">
  <meta name="twitter:image" content="{esc(thumb_abs)}">
  <link rel="icon" type="image/png" href="../assets/helen-avatar.png">
  <link rel="stylesheet" href="../styles.css">
{ga_snippet()}
{jsonld_script(json_ld)}
</head>
<body>
  <div class="wrap">
    <header>
      <div class="brand">
        <a class="brand-link" href="../">
          <img src="../assets/helen-avatar.png" alt="Helen's Accounting AI Lab" width="64" height="64">
          <div>
            <p class="brand-title">Helen's Accounting AI Lab</p>
            <p>Free 100% synthetic Excel &amp; PDF practice files + copy-paste AI prompts.</p>
          </div>
        </a>
      </div>
      <a class="yt-btn" href="{esc(CHANNEL_URL)}" target="_blank" rel="noopener">
        ▶ Watch on YouTube
      </a>
    </header>

    <nav class="breadcrumb" aria-label="Breadcrumb">
      <ol>
        <li><a href="../">All Practice Kits</a></li>
        <li aria-current="page">{esc(ep['number'])} · {esc(ep['category'])}</li>
      </ol>
    </nav>

    <main>
      <article>
        <section class="detail-hero">
          <div class="ep-meta">
            <span class="badge">{esc(ep['number'])}</span>
            <span class="badge neutral">{esc(ep['category'])}</span>
            <span class="badge neutral">{esc(ep['date'])}</span>
            <span class="badge neutral">{esc(ep['duration'])}</span>
          </div>
          <h1>{esc(ep['seoTitle'])}</h1>
          <p class="lead">{esc(ep['summary'])}</p>
          <div class="ep-result">✓ Verified Result: {esc(ep['keyResult'])}</div>
        </section>

{privacy_notice_html()}

        <section class="detail-section" aria-labelledby="downloads-heading">
          <h2 id="downloads-heading">1. Download Free Synthetic Practice Files</h2>
          <div class="files-grid">
{files_html}
          </div>
        </section>

        <section class="detail-section" aria-labelledby="{esc(prompt_heading_id)}">
          <div class="prompt-head">
            <h2 id="{esc(prompt_heading_id)}" style="margin:0;">2. Copy-Paste AI Prompt (ChatGPT / Claude / Gemini)</h2>
            <span class="copy-wrap">
              <button class="copy-btn" type="button" command="--copy" commandfor="{esc(prompt_id)}" data-episode-id="{esc(ep['id'])}" data-episode-number="{esc(ep['number'])}">Copy Prompt</button>
              <span class="copy-status" role="status"></span>
            </span>
          </div>
          <pre class="prompt-box" role="region" aria-labelledby="{esc(prompt_heading_id)}" tabindex="0"><code id="{esc(prompt_id)}">{esc(ep['prompt'])}</code></pre>
        </section>

{video_section_html}

        <section class="detail-section" aria-labelledby="steps-heading">
          <h2 id="steps-heading">4. Step-by-Step Verification Workflow</h2>
          <ol class="steps-list">
{steps_html}
          </ol>
        </section>

        <section class="detail-section" aria-labelledby="more-heading">
          <h2 id="more-heading">More Free Accounting AI Practice Kits</h2>
          <div class="related-grid">
{related_html}
          </div>
          <div class="ep-actions" style="margin-top:16px;">
            <a class="kit-link-btn" href="../">← Back to All {len(episodes)} Practice Kits</a>
          </div>
        </section>
      </article>
    </main>

    <footer>
      Helen's Accounting AI Lab · 100% synthetic educational workflow templates only — not tax, audit, or legal advice.
    </footer>
  </div>

  <script src="../app.js" defer></script>
</body>
</html>
"""


def git_lastmod_date(rel_path: str, today_iso: str) -> str:
    try:
        out = subprocess.check_output(
            ["git", "log", "-1", "--format=%cs", "--", rel_path],
            cwd=SITE_DIR,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", out):
            return min(out, today_iso)
    except Exception:
        pass
    return today_iso


def write_if_changed(target: pathlib.Path, content: str, today_iso: str) -> str:
    rel = target.relative_to(SITE_DIR).as_posix()
    existed = target.is_file()
    changed = (not existed) or (target.read_text(encoding="utf-8") != content)
    if changed:
        target.write_text(content, encoding="utf-8")
        return today_iso
    return git_lastmod_date(rel, today_iso)


def render_sitemap(episodes: list[dict], lastmod_map: dict[str, str], today_iso: str) -> str:
    home_lastmod = min(lastmod_map["index.html"], today_iso)
    entries = [
        f"""  <url>
    <loc>{BASE_URL}/</loc>
    <lastmod>{home_lastmod}</lastmod>
    <priority>1.0</priority>
  </url>"""
    ]
    for ep in episodes:
        rel = f"{ep['slug']}/index.html"
        ep_lastmod = min(lastmod_map[rel], today_iso)
        entries.append(
            f"""  <url>
    <loc>{BASE_URL}/{ep['slug']}/</loc>
    <lastmod>{ep_lastmod}</lastmod>
    <priority>0.9</priority>
  </url>"""
        )
    body = "\n".join(entries)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{body}
</urlset>
"""


def render_robots() -> str:
    return f"""User-agent: *
Allow: /

Sitemap: {BASE_URL}/sitemap.xml
"""


def main() -> None:
    episodes = json.loads((SITE_DIR / "episodes.json").read_text(encoding="utf-8"))
    seen_slugs = set()
    for ep in episodes:
        slug = ep["slug"]
        if not re.fullmatch(r"ep\d{2}-[a-z0-9-]+", slug):
            raise ValueError(f"Invalid slug format: {slug}")
        if slug in seen_slugs:
            raise ValueError(f"Duplicate slug: {slug}")
        seen_slugs.add(slug)

        thumb_path = SITE_DIR / ep["thumb"]
        if not thumb_path.is_file():
            raise FileNotFoundError(f"Missing thumbnail: {thumb_path}")
        for f in ep["files"]:
            fp = SITE_DIR / f["path"]
            if not fp.is_file():
                raise FileNotFoundError(f"Missing practice file: {fp}")

    today_iso = datetime.date.today().isoformat()
    lastmod_map: dict[str, str] = {}

    lastmod_map["index.html"] = write_if_changed(
        SITE_DIR / "index.html", render_homepage(episodes), today_iso
    )

    for idx, ep in enumerate(episodes):
        ep_dir = SITE_DIR / ep["slug"]
        ep_dir.mkdir(parents=True, exist_ok=True)
        rel = f"{ep['slug']}/index.html"
        lastmod_map[rel] = write_if_changed(
            ep_dir / "index.html",
            render_episode_page(ep, episodes, idx),
            today_iso,
        )

    (SITE_DIR / "sitemap.xml").write_text(
        render_sitemap(episodes, lastmod_map, today_iso), encoding="utf-8"
    )
    (SITE_DIR / "robots.txt").write_text(render_robots(), encoding="utf-8")

    print(f"Built index.html, {len(episodes)} episode pages, sitemap.xml (cap {today_iso}), and robots.txt.")
    for ep in episodes:
        print(f"  /{ep['slug']}/ -> {ep['seoTitle']} (lastmod={lastmod_map[ep['slug'] + '/index.html']})")


if __name__ == "__main__":
    main()

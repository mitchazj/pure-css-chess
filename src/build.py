#!/usr/bin/env python3
"""Build standalone chess.html from the stage emitters."""
import sys
from pathlib import Path

from .stages import clock, board, systolic, movegen, search, human, latch, ui


def build_html() -> str:
    props: list[str] = []
    props += clock.emit_props()
    props += latch.emit_props()
    props += board.emit_props()
    props += systolic.emit_props()
    props += movegen.emit_props()
    props += search.emit_props()
    props += human.emit_props()
    props += ui.emit_props()

    fns: list[str] = []
    fns += board.emit_fns()
    fns += systolic.emit_fns()
    fns += movegen.emit_fns()
    fns += search.emit_fns()
    fns += human.emit_fns()
    fns += latch.emit_fns()

    engine_decls: list[str] = []
    engine_decls += board.emit_engine_decls()
    engine_decls += systolic.emit_engine_decls()
    engine_decls += search.emit_engine_decls()
    engine_decls += movegen.emit_engine_decls()
    engine_decls += human.emit_engine_decls()
    engine_decls += latch.emit_engine_decls()

    css_parts: list[str] = []
    css_parts.append("\n".join(props))
    css_parts.append("\n".join(fns))
    css_parts += clock.emit_css()
    css_parts.append(".engine {\n" + "\n".join(f"  {d}" for d in engine_decls) + "\n}")
    css_parts += latch.emit_css()
    css_parts += ui.emit_css()

    css = "\n".join(css_parts)
    body = ui.emit_html_body()

    site_url = "https://canyoubeatastylesheet.com/"
    og_image = "https://canyoubeatastylesheet.com/og.png"
    og_title = "Can you beat a stylesheet?"
    desc = (
        "Play chess against an engine written entirely in CSS. "
        "No JavaScript, just a stylesheet that thinks a few moves ahead."
    )
    img_alt = (
        "Can you beat a stylesheet? A chess engine written entirely in CSS, "
        "beside a wooden chessboard in a middlegame position."
    )

    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{og_title} | Pure CSS Chess Engine</title>\n"
        f"<meta name=\"description\" content=\"{desc}\">\n"
        "<meta name=\"author\" content=\"Mitchell Johnson (@mitchazj)\">\n"
        "<meta name=\"robots\" content=\"index, follow, max-image-preview:large\">\n"
        "<meta name=\"theme-color\" content=\"#14171c\">\n"
        "<meta name=\"color-scheme\" content=\"dark\">\n"
        f"<link rel=\"canonical\" href=\"{site_url}\">\n"
        "<link rel=\"icon\" href=\"/favicon.ico\" sizes=\"any\">\n"
        "<link rel=\"icon\" href=\"/favicon.svg\" type=\"image/svg+xml\">\n"
        "<link rel=\"apple-touch-icon\" href=\"/apple-touch-icon.png\">\n"
        "<meta property=\"og:type\" content=\"website\">\n"
        "<meta property=\"og:site_name\" content=\"Pure CSS Chess Engine\">\n"
        "<meta property=\"og:locale\" content=\"en_US\">\n"
        f"<meta property=\"og:url\" content=\"{site_url}\">\n"
        f"<meta property=\"og:title\" content=\"{og_title}\">\n"
        f"<meta property=\"og:description\" content=\"{desc}\">\n"
        f"<meta property=\"og:image\" content=\"{og_image}\">\n"
        f"<meta property=\"og:image:secure_url\" content=\"{og_image}\">\n"
        "<meta property=\"og:image:type\" content=\"image/png\">\n"
        "<meta property=\"og:image:width\" content=\"1200\">\n"
        "<meta property=\"og:image:height\" content=\"630\">\n"
        f"<meta property=\"og:image:alt\" content=\"{img_alt}\">\n"
        "<meta name=\"twitter:card\" content=\"summary_large_image\">\n"
        "<meta name=\"twitter:site\" content=\"@mitchazj\">\n"
        "<meta name=\"twitter:creator\" content=\"@mitchazj\">\n"
        f"<meta name=\"twitter:title\" content=\"{og_title}\">\n"
        f"<meta name=\"twitter:description\" content=\"{desc}\">\n"
        f"<meta name=\"twitter:image\" content=\"{og_image}\">\n"
        f"<meta name=\"twitter:image:alt\" content=\"{img_alt}\">\n"
        "<style>\n"
        f"{css}\n"
        "</style>\n"
        "</head>\n"
        f"{body}\n"
        "</html>\n"
    )


def main() -> int:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("chess.html")
    html = build_html()
    out_path.write_text(html, encoding="utf-8")
    print(f"Built {out_path} ({len(html):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Site notes

Notes are dated observations. General rules (pagination end, open status, access errors, dedupe) live in SKILL.md and take precedence.

## Youthall (youthall.com)
- Hub: `/tr/is-ilanlari/`, paginated with `?page=2`, `?page=3`, ... Apply the SKILL.md Scan limits: a zero-card `web_extract` page does not end the scan; confirm end in a browser (last-page indicator or zero rendered cards) or by the repeated-page check. Footer shows "en son DD.MM.YYYY tarihinde güncellendi" — cite it.
- Categories: `/tr/is-ilanlari/yeni-mezun/`, `/tam-zamanli/`, `/genc-profesyonel/`, `/stajyer/`, `/management-trainee/`; city variants like `/istanbul-yeni-mezun/`. Observed 2026-12-13: these category pages showed "Şu an açık ilan yok" in `web_extract`, reportedly matching the browser. Treat that text as a signal, not proof — still scan the all-listings hub.
- Detail URL shape: `/{tr|en}/{company}/{slug}_{id}/`; the trailing number is the listing ID for dedupe (tr/en variants compared by ID). Open signal on detail page: "N gün kaldı" / "N days left" + "Hemen Başvur"/"Apply Now"; title tag contains "Son Başvuru: DD.MM.YYYY".
- Card parse in execute_code: regex over markdown blocks `[![img](...) <body> ](URL_ending_in__N/)`; title is the `**bold**` line; type (Stajyer, Tam Zamanlı, Gönüllü, Serbest Zamanlı...) and deadline (DD.MM.YYYY) are separate lines. If the parse returns 0 cards, check the extract length and raw text before concluding the page is empty.
- `/yetenek-programlari/...` pages are program summary pages, often stale — not job postings. Programs found there (e.g. Workintech, Code2Work: paid training) go to the Training & programs section as bootcamps.
- Observed 2026-12-13: very few new-grad software jobs on Youthall; also check the other sources listed in the user's Career Radar Protocol.

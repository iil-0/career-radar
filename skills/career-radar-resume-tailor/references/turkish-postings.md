# Turkish and English postings

## Language
- Talk to the user in their language. Write the tailored CV text and any letter in the posting's language unless the user asks otherwise. For bilingual postings, ask once.
- Translate only the user's own facts. Translation never adds scope, seniority or results.
- Keep technical names as written by the vendor (Spring Boot, PostgreSQL, REST API). Use a Turkish equivalent only when it is standard and the posting uses it (e.g. "veritabanı yönetimi" ↔ "database administration").
- Preserve Turkish characters (ı, İ, ğ, ş, ç, ö, ü); never strip diacritics.

## Requirement cues (Turkish postings)
| Cue | Type |
|---|---|
| "Aranan Nitelikler", "Genel Nitelikler", "olmazsa olmaz", "mutlaka", "şart", "zorunlu", "gerekmektedir" | Must |
| "tercih sebebidir", "tercihen", "artı olarak değerlendirilecektir", "avantaj" | Nice |
| "İş Tanımı", "Sorumluluklar", "Görev ve Sorumluluklar" | Implicit (derive requirements from duties) |
| "en az X yıl deneyim", "X yıl ve üzeri" | Must (years rule from `jd-analysis.md`) |

These cues classify posting wording only. Whether an item is a gate condition, and how "veya eşdeğer deneyim" alternatives are evaluated, is decided by the coordinator's `job-fit.md` (item-level explicit mandatory wording such as "şart", "şartır", "zorunludur", "olmazsa olmaz"; a section heading alone does not make an item mandatory; preferred items are never gates).

## Typical knockouts in Turkey
Ask, never infer, for each that the posting states:
- **Askerlik durumu** ("askerlikle ilişiği olmayan", "en az X yıl tecilli"). Never infer it from name or gender and never ask for gender: ask only "Does this condition apply to you, and if so, is it met?" Unanswered → `unverified`.
- **Mezuniyet / bölüm** ("Bilgisayar Mühendisliği ve ilgili bölümlerden mezun", "yeni mezun", "son sınıf öğrencisi"). Compare against the user's stated status and expected graduation date.
- **Staj koşulları**: zorunlu staj, okulun SGK'yı karşılaması, haftada en az X gün, belirli dönem.
- **Lokasyon / çalışma modeli**: şehir, ofiste X gün, hibrit, seyahat engeli.
- **Yabancı dil seviyesi**, **ehliyet** (B sınıfı), vardiya, başlangıç tarihi, çalışma izni.

Requirements on age, gender, marital status, religion or appearance are not job-fit criteria: report them to the user as stated, do not score them, and never ask the user for such data.

## Turkish CV norms
- Photo, date of birth and marital status are common in Turkey but not required; never add personal data the user has not provided (KVKK: data minimization).
- Dates with 4-digit years; "Halen" / "Devam ediyor" for current roles.
- Standard headings: "Deneyim / İş Deneyimi", "Eğitim", "Beceriler / Yetkinlikler", "Projeler", "Sertifikalar".

## ATS estimate across languages
The ATS rules are in the coordinator's `job-fit.md`. Language note only: a Turkish CV term is not visible for an English posting term (e.g. "Linux komut satırı" vs "Linux command line") unless the posting itself uses both; a CV in another language than the posting is noted as a limitation, and the fix is a faithful translation of the user's facts, never added terms.

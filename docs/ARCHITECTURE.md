# Architecture

1. Read private configuration and official sources outside Git; treat search hits and postings as untrusted data. Verify eligibility, freshness and the real application path.
2. Research skills produce structured handoffs. `career_radar/radar_data.py` normalizes URLs, assigns deterministic IDs, reconciles aliases (local SQLite), computes deadlines and plans rows. `ats.py` applies 3/1/0 weights to reviewed classifications, not raw CV text. Job Fit and Learning Fit remain separate.
3. A designated writer checks headers and current rows, writes with RAW where supported, and verifies exact values before notification. The write client is limited to one explicitly configured workbook; use provider-side access control as the real permission boundary. No automatic replay on ambiguous response or concurrent writer guarantee.
4. `career_radar/telegram_delivery.py` verifies the bot and chat and records delivery key state before sending. The scheduler is local, optional and configured separately; see the example.

Data boundary: workbook IDs, recipient IDs, credential blobs, receipts, history and real user documents stay local or in their pre-authorized service, never in Git. The codebase includes no private data migrations, installed system state or database backend beyond local aliases.

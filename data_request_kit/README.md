# Data request kit

This kit is for collecting real bills and logs from design partners. Humans send it and run the interviews. Nothing here contacts anyone.

| file | purpose |
|---|---|
| `INTERVIEW_GUIDE.md` | 15 questions, targets and screening (draft) |
| `CONSENT.md` | data-sharing consent text (draft, needs a legal review) |
| `bill_template.csv` | one row per bill line: GB per provider, region and tier; egress, storage, requests, commitments |
| `workload_log_template.csv` | object sizes, request times, slack, concurrency, coarse geography |
| `anonymise.py` | pseudonymises IDs, drops free text, shifts dates, coarsens regions. Writes only under `research_data/private/` (gitignored). |

## Workflow

1. The partner signs `CONSENT.md`.
2. The partner sends the bill and log, or runs `anonymise.py` themselves and sends its output.
3. Anonymise:

   ```powershell
   py -3 data_request_kit/anonymise.py --partner P01 --bill <raw bill> --log <raw log>
   ```

4. Copy `analyzer/sources_example.json` to `research_data/private/P01/sources.json`. Fill it with the partner's real sources, prices and alternatives.
5. Analyse:

   ```powershell
   py -3 analyzer/partner_analyzer.py --partner P01
   ```

   This writes `research_data/private/P01/report.md`, which is never committed.

## Rules

- Never commit partner data.
- Never upload it to an external or AI service.
- Delete it as `CONSENT.md` promises.
- Raw files go to `research_data/private/<partner>/raw/` at most. Delete them after anonymising.

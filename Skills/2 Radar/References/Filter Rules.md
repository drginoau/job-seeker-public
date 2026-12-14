# Filter rules

Source of truth: `Profile/Job Filters.md`, section **User rules** (the Chinese heading is also accepted). Code in `Lib/Filters.py` turns those bullets into:

- target locations (a clearly different known city is a hard no; remote / nationwide / blank is not)
- reject ads that require PR or citizenship, when the user said they do not have it
- reject university employers or roles, when the user asked for that
- reject clearly site-based roles; weak "on-site" wording is flagged `needs_ai`
- any leftover bullet is treated as a case-insensitive reject keyword

Do not invent industry-specific defaults. If a rule cannot be decided from the title, company, and location alone, mark `needs_ai` and let the assistant read the JD.

After those rules, titles are matched against `Config.yaml` `target_roles`. A title with no shared discipline words (for example Accountant vs Engineer) is a hard no (`role_mismatch`). A partial overlap (Engineer, Bridge, Building, or a different seniority) stays for discussion with a note.

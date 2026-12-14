# 3 Writer documents

The fixed parts of a tailored CV and cover letter are code. The bot only supplies judgement: the Summary, which skill rows match the ad, which skill items the ad names, which experience bullets match, and the Skill 1–3 / strongest-skill sentences.

```
python "Skills/3 Writer/Scripts/BuildDocuments.py" --folder "<company folder>" --choices choices.yaml
```

`--cv` overrides the base CV (default `CV Template/CV.yaml`). `--choices` is JSON or YAML. The command writes only:

- `CV - <Company> (Highlighted).pdf` (2 pages for the standard CV)
- `Cover Letter - <Company>.pdf` (exactly one page, or the command fails)

## What the bot fills in

Letter fields are the same ones `MakePDF.py` already requires (`company`, `job_title`, `requirements`, three `skills`, `strongest`, `degree`, `school`, `name`, `city`, `date`, `contribute_sentence`).

CV fields:

- `summary`: 3 or 4 sentences. No `recent`, no years, no university names, no digits outside a source bracket such as `(Point 1 in Northwind)`. `Northwind` is allowed only inside that kind of bracket. Write `VIC`, not `Victorian`, and `council` in lowercase.
- `hard_rows`: skill-row labels that match a hard requirement, most important first.
- `role_rows`: skill-row labels that match the rest of the role, in the order they should appear.
- `bold_items`: skill items the ad names. The code bolds them and moves them to the front of the row. Row labels are never bold. `Data Analysis` and `Drafting & Modelling` are never bold, except that `AutoCAD` bolds `AutoCAD (AutoLISP)`.
- `matched_bullets`: exact experience-bullet texts that match the ad. The code moves them to the top of their own entry. Both the matched group and the rest keep their original order. Bullet text is not rewritten and is not bold.
- `jd` (optional): if this text says AutoCAD, `AutoCAD (AutoLISP)` is bold even when it is not listed in `bold_items`.

Rows the bot does not list stay in the default order: Structural Analysis & Design, Drafting & Modelling, Estimating, Data Analysis, Working Rights & Licences. Hard rows come first, then role rows. The Working Rights items stay in a fixed order (full working rights, full VIC driver licence, WWCC) and then bold items move to the front. The Skill section is placed directly under Summary. The Internships section is named `Internships` and sits after Academic and before Education.

The cover letter is the fixed template. The experience-summary sentence ends with `(Paragraph 2)` and the strongest-skill sentence ends with `(Paragraph 3)`. The closing states full working rights, a driver licence, and a Working with Children Check. The letter must not name the most recent employer (write `my last company`) and must not say `in China`. Skill bullets use a larger bullet and a hanging indent.

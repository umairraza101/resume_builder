# Command-Line Resume Builder

Generate a resume as HTML, PDF, or both from a JSON profile. Keep one private master profile and tailor each export with command-line options.

## Quick start

Requires Python 3.10 or newer. HTML works with the standard library.

```bash
cp profile.example.json profile.json
./resume-builder --format html --output output/resume
```

Open `output/resume.html` in a browser. Replace the fictional values in `profile.json` with your details. For a one-off export, use `--profile path/to/profile.json`.

## Generate a PDF

The builder uses `wkhtmltopdf` if installed on your PATH. For styled PDF output without it, install WeasyPrint in a virtual environment:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
./resume-builder --format both --output output/resume
```

If neither renderer is installed, the builder produces a basic text PDF. WeasyPrint may need additional system libraries depending on your operating system.

## Tailor an application

```bash
./resume-builder --company "Example Company" --job-title "Backend Engineer" \
  --title "Backend Engineer | Ruby on Rails" \
  --about "Backend engineer building Rails APIs and PostgreSQL applications." \
  --skill "Ruby on Rails,PostgreSQL,Redis" --replace-skills \
  --format both --output output/example-company/Muhammad_Example_Resume
```

Omit `--replace-skills` to add skills to the existing list. Overrides apply only to that export. Edit the JSON to change employment dates, projects, education or speaking entries. Run `./resume-builder --help` for all options.

The personal `profile.json` and generated files in `output/` are ignored by Git. Keep any additional private profile files outside the repository.

## Configure skill categories

Edit `skill_categories.json` to rename or reorder categories and change their keyword lists. Matching ignores case. If a skill matches multiple categories, the first one in the file wins. Unmatched skills appear under Additional skills. The keywords classify skills from your profile, so adding a keyword does not add it to your resume.

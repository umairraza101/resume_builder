# Command-Line Resume Builder

Create an ATS-friendly resume from `profile.json` and simple command-line overrides. Its default template matches the approved two-page CV: one Work Experience section, single-column Selected Projects and Technical Skills, blue section rules, and ATS-safe non-breaking date ranges.

```bash
cd /home/umair/PycharmProjects/resume_builder
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./resume-builder --company "Example Company" --job-title "Senior Ruby Engineer" \
  --about "Senior Rails engineer focused on APIs, payments and AI integrations." \
  --skill "Kafka,OpenAI APIs,Observability"
```

Replace skills and produce HTML plus PDF:

```bash
./resume-builder --job-title "Backend Engineer" --replace-skills \
  --skill "Ruby on Rails,PostgreSQL,Redis,Sidekiq,AWS" --format both \
  --output ./output/backend_resume
```

Use `./resume-builder --help` for every option. Edit `profile.json` for permanent changes. Ordinary CLI options never alter employment dates.

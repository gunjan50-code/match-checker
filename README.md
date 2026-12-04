# Match Checker

Match Checker compares a resume with a job post. It shows which requirements are
met, partly met or missing, and the exact resume line that proves each match.

This is still in progress.

## The idea
If you ask an AI whether a resume fits a job, it can say the person knows
something that isn't written anywhere in the resume. So here the AI has to quote
a line as proof, and normal Python code checks that the line is really there.

## How it works
1. Gemini reads the job post and lists the requirements.
2. Gemini checks each requirement against the resume and quotes a line as proof.
3. Python looks for that line in the resume. If it isn't there, Gemini gets one
   more try. If that fails too, the requirement is marked missing.
4. Python works out the score, so the same result always gives the same score.

The quote has to be a full line. Otherwise "experience with Docker" could be
taken out of "no experience with Docker".

You can upload a PDF, DOCX or TXT resume, or paste the text. There is a login, and
each user sees only their own past checks.

## Running it
You need Python 3.11 and a Gemini API key from Google AI Studio. In PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File start.ps1
```
It installs what it needs, asks for the key and starts the app at
http://localhost:8501. The key is not saved to a file.

To run the tests:
```powershell
.venv\Scripts\python -m pytest
```

## What is left to do
- Check the 48 test labels in `evals/pairs.json` by hand. They are drafts for now.
- Run the evals and add the accuracy results here.
- See if searching with embeddings helps. It is built but turned off.
- Test the Docker setup.

## Good to know
- The check proves a line is in the resume. It doesn't prove that the AI judged
  the line correctly.
- Scanned PDFs don't work.
- The resume and job post are sent to Google's API and saved in a local database
  until you delete the check.

## Built with
Python, Gemini API, Pydantic, FastAPI, SQLite, Streamlit, pytest.

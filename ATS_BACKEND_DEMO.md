# ATS Backend Demo - For HOD Presentation

## Quick Start (5 minutes)

### Step 1: Start the Backend Server
Open **PowerShell** in the project root:

```powershell
cd backend
$env:DISABLE_MONGODB='1'
python manage.py runserver 8000
```

Wait for the message: `Starting development server at http://127.0.0.1:8000/`

### Step 2: Run the Demo Script
Open **another PowerShell** in the project root and run:

```powershell
.\demo_ats_backend.ps1
```

The script will:
- ✓ Check backend is running
- ✓ Verify test_resume.txt exists
- ✓ Send a resume + job description to the ATS API
- ✓ Display the returned ATS score, match %, keywords matched
- ✓ Explain the backend flow
- ✓ Show how to test resume-only mode

### Step 3: See the Output

You'll see something like:

```
================================
ATS Backend Live Demo
================================

[Step 1] Checking if backend is running...
✓ Backend is HEALTHY

[Step 2] Checking resume file...
✓ Resume file found: test_resume.txt

[Step 4] Sending request to backend...
✓ Request successful (HTTP 200)

[Step 5] ATS Score Result:
================================
Score: 89/100
Type: resume_and_job_description
Match Percentage: 12%
Keywords Matched: 12
Matched Keywords: python, data structures, algorithms, computer science
Resume Phrases Analyzed: 220
JD Phrases Analyzed: 180
Message: ATS score based on resume content analysis and keyword matching.
================================

[Step 7] Backend Flow Explanation:
1. Request received at:
   → backend/candidates/ats_views.py::ats_score_file_view()

2. File decoding:
   → Tries: utf-8-sig, utf-8, utf-16, utf-16-le, utf-16-be, latin-1

3. Scoring algorithm called:
   → backend/candidates/ats.py::generate_ats_score(resume_text, job_description)

4. Algorithm steps:
   a) Extract normalized phrases (unigrams, bigrams, trigrams)
   b) Match against TECH_SKILLS set
   c) Match against CONCEPT_KEYWORDS (data structures, algorithms, etc.)
   d) Calculate match_percentage (overlap % of JD phrases)
   e) Apply JD-based boost proportional to match %
   f) Return score (0-100) and metadata

5. Response logged to:
   → ats_debug.json
```

---

## What The Demo Shows

| Component | Location | What It Does |
|-----------|----------|--------------|
| **API Endpoint** | `backend/candidates/ats_views.py::ats_score_file_view()` | Receives multipart POST (resume file + JD), decodes file, calls scorer |
| **File Decoding** | `backend/candidates/ats_views.py::_decode_bytes()` | Robust encoding detection (UTF-8, UTF-16, Latin-1) |
| **Scoring Logic** | `backend/candidates/ats.py::generate_ats_score()` | Extracts phrases, matches keywords, calculates match %, returns score |
| **Keyword Matching** | `backend/candidates/ats.py::TECH_SKILLS, CONCEPT_KEYWORDS` | Pre-defined skill/concept sets for matching |
| **Debug Log** | `ats_debug.json` | Server-side request/response log for troubleshooting |

---

## Key Points to Explain to HOD

1. **Real-time Processing**: No database storage; resume is processed in-memory and scored instantly.

2. **Resume Quality Score (0-100)**:
   - Base score: 30 (starting point)
   - +5 per tech skill match (python, django, aws, etc.)
   - +5 each for experience/education keywords
   - +3 each for concept matches (data structures, algorithms, OOP)
   - +3 for contact info / section headers
   - JD boost: +5 to +40 based on match %

3. **Match Percentage**: Percentage of meaningful JD phrases found in resume (helps show resume tailoring to JD).

4. **Matched Keywords**: Actual keywords/concepts found in both resume and JD (transparent to user).

5. **Robust File Handling**: 
   - Supports PDF (extracts text per page)
   - Supports TXT files
   - Handles multiple encodings (UTF-16, BOM, Latin-1)

6. **Stateless Design**: 
   - No persistence to MongoDB
   - No file saved to disk
   - Can scale horizontally

---

## Testing Other Resumes Manually

### Test 1: Resume + Job Description
```bash
curl -F "resume=@your_resume.pdf" \
     -F "jobDescription=$(cat job_desc.txt)" \
     http://localhost:8000/api/candidates/ats/score-file/
```

### Test 2: Resume Only (no JD)
```bash
curl -F "resume=@your_resume.pdf" \
     http://localhost:8000/api/candidates/ats/score-file/
```

### Test 3: JSON Endpoint (text-based, for demo)
```bash
curl -X POST http://localhost:8000/api/candidates/ats/score/ \
  -H "Content-Type: application/json" \
  -d '{
    "resumeText": "John Doe with Python and Django experience...",
    "jobDescription": "Looking for Python developer with..."
  }'
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Backend won't start | Ensure `DISABLE_MONGODB=1` is set and Python 3.12+ is installed |
| `ERR_CONNECTION_REFUSED` | Backend not running; start it in another terminal |
| `FileNotFoundError: test_resume.txt` | Place your resume file in the project root |
| `Could not extract text from resume file` | File may be corrupted; try a different PDF or TXT file |

---

## Files Referenced

- **Demo script**: `demo_ats_backend.ps1` (this file)
- **Backend scorer**: `backend/candidates/ats.py`
- **API views**: `backend/candidates/ats_views.py`
- **URL routes**: `backend/candidates/urls.py`
- **Debug log**: `ats_debug.json` (created after first request)

---

**Ready to present to HOD!** 🚀

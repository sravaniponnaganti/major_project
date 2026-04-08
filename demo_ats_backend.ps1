# ============================================================================
# ATS Backend Demo Script for HOD Presentation
# Shows: Resume upload → Backend processing → ATS Score returned
# ============================================================================

Write-Host "================================" -ForegroundColor Cyan
Write-Host "ATS Backend Live Demo" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# Configuration
$API_URL = "http://localhost:8000/api/candidates/ats/score-file/"
$RESUME_FILE = "test_resume.txt"
$JD_TEXT = @"
As a Software Engineering Intern, you will work with teammates to solve problems and build innovative software solutions.
Qualifications
Currently pursuing Bachelor's or Master's degree in Computer Science, Engineering, or related field
Must have at least 1 semester/term remaining following the completion of the internship
One year of programming experience in an object-oriented language
Preferred Qualifications
Ability to demonstrate an understanding of computer science fundamentals, including data structures and algorithms
"@

# Step 1: Verify backend is running
Write-Host "[Step 1] Checking if backend is running..." -ForegroundColor Yellow
$health = $null
try {
    $response = Invoke-WebRequest -Uri "http://localhost:8000/api/health/" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
    $health = $response.Content | ConvertFrom-Json
    Write-Host "✓ Backend is HEALTHY" -ForegroundColor Green
    Write-Host "  Status: $($health.status)" -ForegroundColor Green
    Write-Host ""
} catch {
    Write-Host "✗ Backend is DOWN - Start it first:" -ForegroundColor Red
    Write-Host "  PowerShell:" -ForegroundColor Yellow
    Write-Host '    cd backend' -ForegroundColor White
    Write-Host '    `$env:DISABLE_MONGODB="1"' -ForegroundColor White
    Write-Host '    python manage.py runserver 8000' -ForegroundColor White
    exit 1
}

# Step 2: Check if resume file exists
Write-Host "[Step 2] Checking resume file..." -ForegroundColor Yellow
if (Test-Path $RESUME_FILE) {
    $fileSize = (Get-Item $RESUME_FILE).Length
    Write-Host "✓ Resume file found: $RESUME_FILE ($fileSize bytes)" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host "✗ Resume file NOT found: $RESUME_FILE" -ForegroundColor Red
    Write-Host "  Please ensure test_resume.txt exists in the current directory." -ForegroundColor Yellow
    exit 1
}

# Step 3: Show what we're about to send
Write-Host "[Step 3] Preparing request..." -ForegroundColor Yellow
Write-Host "  Endpoint: POST $API_URL" -ForegroundColor Cyan
Write-Host "  Resume file: $RESUME_FILE" -ForegroundColor Cyan
Write-Host "  Job Description: <provided>" -ForegroundColor Cyan
Write-Host ""

# Step 4: Send the request
Write-Host "[Step 4] Sending request to backend..." -ForegroundColor Yellow
Write-Host "  (This calls: backend/candidates/ats_views.py::ats_score_file_view)" -ForegroundColor DarkGray
Write-Host ""

$result = $null
try {
    # Build multipart form
    $form = @{
        resume            = Get-Item -Path $RESUME_FILE
        jobDescription = $JD_TEXT
    }
    
    $response = Invoke-RestMethod -Uri $API_URL -Method Post -Form $form -TimeoutSec 10
    $result = $response
    Write-Host "✓ Request successful (HTTP 200)" -ForegroundColor Green
    Write-Host ""
} catch {
    Write-Host "✗ Request failed:" -ForegroundColor Red
    Write-Host "  $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Step 5: Display the ATS Score result
Write-Host "[Step 5] ATS Score Result:" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan

Write-Host "Score:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.score)/100" -ForegroundColor Green

Write-Host "Type:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.type)" -ForegroundColor Green

Write-Host "Match Percentage:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.match_percentage)%" -ForegroundColor Green

Write-Host "Keywords Matched:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.keywords_matched)" -ForegroundColor Green

Write-Host "Matched Keywords:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.matched_keywords -join ', ')" -ForegroundColor Green

Write-Host "Resume Phrases Analyzed:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.resume_phrases_count)" -ForegroundColor Green

Write-Host "JD Phrases Analyzed:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.total_jd_phrases)" -ForegroundColor Green

Write-Host "Message:" -ForegroundColor Yellow -NoNewline
Write-Host " $($result.message)" -ForegroundColor Green

Write-Host ""
Write-Host "================================" -ForegroundColor Cyan

# Step 6: Show the full JSON response
Write-Host "[Step 6] Full JSON Response:" -ForegroundColor Yellow
Write-Host $result | ConvertTo-Json -Depth 10 | Write-Host -ForegroundColor DarkGray
Write-Host ""

# Step 7: Show where the logic happens
Write-Host "[Step 7] Backend Flow Explanation:" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Request received at:" -ForegroundColor Yellow
Write-Host "   → backend/candidates/ats_views.py::ats_score_file_view()" -ForegroundColor White
Write-Host ""
Write-Host "2. File decoding:" -ForegroundColor Yellow
Write-Host "   → Tries: utf-8-sig, utf-8, utf-16, utf-16-le, utf-16-be, latin-1" -ForegroundColor White
Write-Host ""
Write-Host "3. Scoring algorithm called:" -ForegroundColor Yellow
Write-Host "   → backend/candidates/ats.py::generate_ats_score(resume_text, job_description)" -ForegroundColor White
Write-Host ""
Write-Host "4. Algorithm steps:" -ForegroundColor Yellow
Write-Host "   a) Extract normalized phrases (unigrams, bigrams, trigrams)" -ForegroundColor White
Write-Host "   b) Match against TECH_SKILLS set" -ForegroundColor White
Write-Host "   c) Match against CONCEPT_KEYWORDS (data structures, algorithms, etc.)" -ForegroundColor White
Write-Host "   d) Calculate match_percentage (overlap % of JD phrases)" -ForegroundColor White
Write-Host "   e) Apply JD-based boost proportional to match %" -ForegroundColor White
Write-Host "   f) Return score (0-100) and metadata" -ForegroundColor White
Write-Host ""
Write-Host "5. Response logged to:" -ForegroundColor Yellow
Write-Host "   → ats_debug.json (for server-side debugging)" -ForegroundColor White
Write-Host ""

# Step 8: Show how to test resume-only mode
Write-Host "[Step 8] To test RESUME-ONLY mode (no JD):" -ForegroundColor Yellow
Write-Host ""
Write-Host 'curl -F "resume=@test_resume.txt" http://localhost:8000/api/candidates/ats/score-file/' -ForegroundColor White
Write-Host ""

Write-Host "[Demo Complete]" -ForegroundColor Green
Write-Host "You can now explain to HOD:" -ForegroundColor Cyan
Write-Host "  1. How the resume is uploaded and processed" -ForegroundColor White
Write-Host "  2. Real-time scoring without database storage" -ForegroundColor White
Write-Host "  3. How keyword matching and JD alignment works" -ForegroundColor White
Write-Host "  4. The actual score, match %, and matched keywords" -ForegroundColor White
Write-Host ""

@echo off
REM ============================================================================
REM ATS Backend Live Demo - Simple Batch/PowerShell Script
REM Quick way to show HOD the ATS backend working
REM ============================================================================

REM Check if backend is running
echo.
echo Checking backend health...
powershell -Command "try { $r = Invoke-WebRequest 'http://localhost:8000/api/health/' -UseBasicParsing -TimeoutSec 3; Write-Host 'Backend is running!' -ForegroundColor Green } catch { Write-Host 'Backend is DOWN. Start it first!' -ForegroundColor Red; exit 1 }"

if %errorlevel% neq 0 (
    echo.
    echo Start backend in another terminal:
    echo   cd backend
    echo   set DISABLE_MONGODB=1
    echo   python manage.py runserver 8000
    echo.
    pause
    exit /b 1
)

REM Show what we're testing
echo.
echo ============================================================================
echo ATS Backend Demo - Resume + Job Description
echo ============================================================================
echo.

REM Check if test_resume.txt exists
if not exist "test_resume.txt" (
    echo ERROR: test_resume.txt not found in current directory
    echo Please ensure the resume file is in the project root
    pause
    exit /b 1
)

REM Show request details
echo [Request Details]
echo Endpoint:  POST http://localhost:8000/api/candidates/ats/score-file/
echo Resume:    test_resume.txt
echo JD:        Microsoft Software Engineering Internship (see below)
echo.

REM Send the request with curl
echo [Sending Request...]
echo.

curl -X POST http://localhost:8000/api/candidates/ats/score-file/ ^
  -F "resume=@test_resume.txt" ^
  -F "jobDescription=As a Software Engineering Intern, you will work with teammates to solve problems and build innovative software solutions. Qualifications: Currently pursuing Bachelor's or Master's degree in Computer Science, Engineering, or related field. Must have at least 1 semester/term remaining following the completion of the internship. One year of programming experience in an object-oriented language. Preferred Qualifications: Ability to demonstrate an understanding of computer science fundamentals, including data structures and algorithms."

echo.
echo.
echo ============================================================================
echo Demo Complete!
echo ============================================================================
echo.
echo Key files:
echo   - Backend logic: backend\candidates\ats.py
echo   - API endpoint:  backend\candidates\ats_views.py
echo   - Debug log:     ats_debug.json
echo.
pause

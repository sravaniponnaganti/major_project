import json
import os
import re
import uuid
from datetime import datetime
"""Used for logging request/response into a file with timestamp."""
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
"""These are Django REST Framework tools to:
create APIs, return JSON responses, handle file uploads ,send HTTP status codes"""
from pypdf import PdfReader
"""Used to read PDF resume and extract text."""
from .ats import generate_ats_score
"""actual scoring function. This code just prepares input and calls it."""

try:
    from groq import Groq
except Exception:
    Groq = None

from .ats import TECH_SKILLS, extract_phrases, normalize_phrase

def log_ats_request_response(request_data, response_data):
    """Log ATS requests and responses to a debug file for troubleshooting.
    It stores:timestamp, what request came (resume length etc.), what response was generated (ATS score output)"""
    try:
        log_file = os.path.join(os.path.dirname(__file__), '..', '..', 'ats_debug.json')
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'request': request_data,
            'response': response_data
        }
        with open(log_file, 'w') as f:
            json.dump(log_entry, f, indent=2)
    except Exception as e:
        print(f"Failed to log ATS request/response: {e}")


@api_view(['POST'])
@permission_classes([])
def ats_score_view(request):
    """Accept JSON with `resumeText` (string) and optional `jobDescription`.
    This view is intentionally free of any MongoDB or GridFS imports.
    """
    try:
        data = request.data
        resume = data.get('resumeText') or data.get('resume')
        jd = data.get('jobDescription') or data.get('job_description')

        if not resume or not isinstance(resume, str) or not resume.strip():
            return Response({'error': 'resumeText is required'}, status=status.HTTP_400_BAD_REQUEST)
        """We allow empty jobDescription, but if provided, it must be a string.
        resume must exist
        must be a string
        must not be empty"""

        payload = generate_ats_score(resume, jd)
        """Call the actual scoring function with the provided resume text and job description."""
        log_ats_request_response(
            {'endpoint': 'ats_score_view', 'resumeText_length': len(resume) if resume else 0, 'jobDescription': jd},
            payload
        )
        return Response(payload, status=status.HTTP_200_OK)
    except ValueError as ve:
        log_ats_request_response(
            {'endpoint': 'ats_score_view', 'resumeText': resume, 'jobDescription': jd},
            {'error': str(ve), 'error_type': 'ValueError'}
        )
        return Response({'error': str(ve)}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([])
@parser_classes([MultiPartParser, FormParser])
def ats_score_file_view(request):
    """Accepts a resume file (PDF or TXT) and optional jobDescription; returns ATS score.

    This endpoint does NOT store the file or use MongoDB.
    """
    try:
        resume_file = request.FILES.get('resume')
        jd = request.data.get('jobDescription') or request.data.get('job_description')

        if not resume_file:
            return Response({'error': 'resume file is required (field name: resume)'}, status=status.HTTP_400_BAD_REQUEST)

        # Read file contents without saving
        content_type = (resume_file.content_type or '').lower()
        text = ''

        def _decode_bytes(b: bytes) -> str:
            # Try common encodings: BOM-aware utf-8-sig, utf-8, utf-16 variants, latin-1
            for enc in ('utf-8-sig', 'utf-8', 'utf-16', 'utf-16-le', 'utf-16-be', 'latin-1'):
                try:
                    return b.decode(enc)
                except Exception:
                    continue
            # As a last resort, use errors='ignore' utf-8
            try:
                return b.decode('utf-8', errors='ignore')
            except Exception:
                return ''

        if 'pdf' in content_type or resume_file.name.lower().endswith('.pdf'):
            try:
                reader = PdfReader(resume_file)
                pages = []
                for p in reader.pages:
                    pages.append(p.extract_text() or '')
                text = '\n'.join(pages)
            except Exception:
                # Fallback: try reading as text with robust encoding detection
                try:
                    resume_file.seek(0)
                    raw = resume_file.read()
                    text = _decode_bytes(raw)
                except Exception:
                    text = ''
        else:
            # Assume text file
            resume_file.seek(0)
            try:
                raw = resume_file.read()
                text = _decode_bytes(raw)
            except Exception:
                text = ''

        if not text.strip():
            return Response({'error': 'Could not extract text from resume file'}, status=status.HTTP_400_BAD_REQUEST)

        payload = generate_ats_score(text, jd)
        log_ats_request_response(
            {
                'endpoint': 'ats_score_file_view',
                'resume_filename': resume_file.name,
                'resume_text_length': len(text),
                'jobDescription_length': len(jd) if jd else 0,
                'jobDescription': jd
            },
            payload
        )
        return Response(payload, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def _decode_bytes(b: bytes) -> str:
    for enc in ('utf-8-sig', 'utf-8', 'utf-16', 'utf-16-le', 'utf-16-be', 'latin-1'):
        try:
            return b.decode(enc)
        except Exception:
            continue
    try:
        return b.decode('utf-8', errors='ignore')
    except Exception:
        return ''


def _extract_resume_text(resume_file) -> str:
    content_type = (resume_file.content_type or '').lower()
    text = ''

    if 'pdf' in content_type or resume_file.name.lower().endswith('.pdf'):
        try:
            reader = PdfReader(resume_file)
            pages = []
            for p in reader.pages:
                pages.append(p.extract_text() or '')
            text = '\n'.join(pages)
        except Exception:
            try:
                resume_file.seek(0)
                raw = resume_file.read()
                text = _decode_bytes(raw)
            except Exception:
                text = ''
    else:
        resume_file.seek(0)
        try:
            raw = resume_file.read()
            text = _decode_bytes(raw)
        except Exception:
            text = ''

    return text


def _extract_resume_insights(resume_text: str):
    phrases = set(p for p in extract_phrases(resume_text, max_n=3) if len(p) > 2)
    normalized_skills = set(normalize_phrase(s) for s in TECH_SKILLS)
    matched_skills = sorted(list(phrases & normalized_skills))

    lines = [ln.strip() for ln in resume_text.splitlines() if ln.strip()]
    lower_text = resume_text.lower()

    cert_patterns = [
        r'\bcertified\b', r'\bcertification\b', r'\bcertificate\b',
        r'\baws\s+certified\b', r'\bazure\s+certified\b', r'\bgcp\s+certified\b',
        r'\bscrum\s+master\b', r'\bpmp\b', r'\bcissp\b', r'\bccna\b', r'\boracle\s+certified\b'
    ]
    certification_lines = [
        ln for ln in lines
        if any(re.search(p, ln.lower()) for p in cert_patterns)
    ]
    has_certification = len(certification_lines) > 0
    depth = 'deep' if has_certification else 'medium'

    project_lines = [
        ln for ln in lines
        if ('project' in ln.lower()) and len(ln) >= 10
    ]

    education_keywords = ('bachelor', 'master', 'phd', 'degree', 'university', 'college')
    education_lines = [ln for ln in lines if any(k in ln.lower() for k in education_keywords)]

    experience_keywords = ('experience', 'worked', 'engineer', 'developer', 'intern', 'company')
    experience_lines = [ln for ln in lines if any(k in ln.lower() for k in experience_keywords)]

    years = re.findall(r'(\d+)\+?\s*(?:years?|yrs?)', lower_text)
    years_of_experience = max([int(y) for y in years], default=0)

    primary_skill = matched_skills[0] if matched_skills else 'programming fundamentals'

    return {
        'skills': matched_skills[:8],
        'primary_skill': primary_skill,
        'has_certification': has_certification,
        'depth': depth,
        'projects': project_lines[:3],
        'education': education_lines[:2],
        'experience': experience_lines[:2],
        'years_of_experience': years_of_experience,
        'certifications': certification_lines[:3],
    }


def _coding_prompt_for_skill(skill: str) -> str:
    s = (skill or '').lower()
    if 'python' in s:
        return 'Write a Python function to find the first non-repeating character in a string and explain time and space complexity.'
    if 'java' in s:
        return 'Write a Java method to check whether two strings are anagrams and explain complexity and edge cases.'
    if 'javascript' in s or 'typescript' in s:
        return 'Write a JavaScript/TypeScript function to debounce an input handler and explain how it works.'
    if 'sql' in s:
        return 'Write an SQL query to find the second highest salary from an Employees table and explain alternatives.'
    return 'Write a program to reverse a linked list and explain your approach, complexity, and test cases.'


def _fallback_questions(insights):
    skills = insights.get('skills') or []
    depth = insights.get('depth') or 'medium'
    project = (insights.get('projects') or [None])[0]
    primary_skill = insights.get('primary_skill') or 'programming fundamentals'

    questions = []
    idx = 1
    questions.append({
        'id': f'q_{idx}',
        'text': 'Could you start with a brief self-introduction covering your background and current focus?',
        'topic': 'introduction',
        'difficulty': 'medium',
        'type': 'self_intro',
        'source_area': 'summary',
        'expected_answer': 'A concise introduction including background, current focus, and strengths.',
        'key_points': ['background', 'current focus', 'strengths'],
    })
    idx += 1

    questions.append({
        'id': f'q_{idx}',
        'text': 'Walk me through your resume highlights and the progression of your experience.',
        'topic': 'resume_overview',
        'difficulty': 'medium',
        'type': 'resume_walkthrough',
        'source_area': 'experience',
        'expected_answer': 'A chronological walkthrough with major roles, responsibilities, and measurable outcomes.',
        'key_points': ['timeline', 'roles', 'outcomes'],
    })
    idx += 1

    selected_skills = skills[:3] if skills else ['problem solving', 'data structures']
    for skill in selected_skills:
        questions.append({
            'id': f'q_{idx}',
            'text': f'Basic question on {skill}: what is it, and where did you use it in your work or projects?',
            'topic': skill,
            'difficulty': 'medium',
            'type': 'skill_basic',
            'source_area': 'skills',
            'expected_answer': f'Define {skill} and provide one practical usage example.',
            'key_points': [skill, 'definition', 'example'],
        })
        idx += 1
        medium_q = (
            f'Medium question on {skill}: describe a practical challenge you solved with {skill}, '
            f'what trade-offs you considered, and what you would improve next time.'
        )
        if depth == 'deep' and insights.get('has_certification'):
            medium_q = (
                f'Medium-to-deep question on {skill}: describe a production-level scenario where {skill} failed or scaled poorly, '
                f'how you diagnosed root cause, and what metrics you used to validate your fix.'
            )
        questions.append({
            'id': f'q_{idx}',
            'text': medium_q,
            'topic': skill,
            'difficulty': 'deep' if (depth == 'deep' and insights.get('has_certification')) else 'medium',
            'type': 'skill_medium',
            'source_area': 'skills',
            'expected_answer': f'Explain a non-trivial {skill} challenge, trade-offs considered, and outcome.',
            'key_points': [skill, 'challenge', 'trade-offs', 'outcome'],
        })
        idx += 1

    if insights.get('experience'):
        questions.append({
            'id': f'q_{idx}',
            'text': 'From your experience section, describe one difficult situation and how you solved it step by step.',
            'topic': 'experience',
            'difficulty': 'medium',
            'type': 'experience_scenario',
            'source_area': 'experience',
            'expected_answer': 'Problem context, actions taken, and measurable result.',
            'key_points': ['problem', 'actions', 'result'],
        })
        idx += 1

    if insights.get('education'):
        questions.append({
            'id': f'q_{idx}',
            'text': 'Which concept from your education do you apply most in real projects, and can you give one example?',
            'topic': 'education',
            'difficulty': 'medium',
            'type': 'education_application',
            'source_area': 'education',
            'expected_answer': 'Name a concept and connect it to one practical implementation.',
            'key_points': ['concept', 'practical use', 'example'],
        })
        idx += 1

    if insights.get('certifications'):
        questions.append({
            'id': f'q_{idx}',
            'text': 'Pick one certification from your resume and explain how it influenced a technical decision you made.',
            'topic': 'certification',
            'difficulty': 'medium',
            'type': 'certification_application',
            'source_area': 'certifications',
            'expected_answer': 'Certification topic, key learning, and one practical decision influenced by it.',
            'key_points': ['certification', 'learning', 'decision'],
        })
        idx += 1

    project_question = (
        f'Pick one project from your resume ({project}) and explain the problem statement, architecture, your contributions, and measurable impact.'
        if project else
        'Choose one project you are most proud of and explain the problem, your role, tech decisions, and impact.'
    )
    questions.append({
        'id': f'q_{idx}',
        'text': project_question,
        'topic': 'project',
        'difficulty': 'medium',
        'type': 'project_deep_dive',
        'source_area': 'projects',
        'expected_answer': 'Problem, architecture, contribution, and measurable impact.',
        'key_points': ['problem', 'architecture', 'contribution', 'impact'],
    })
    idx += 1

    questions.append({
        'id': f'q_{idx}',
        'text': _coding_prompt_for_skill(primary_skill),
        'topic': 'coding',
        'difficulty': 'medium',
        'type': 'coding',
        'source_area': 'coding',
        'expected_answer': 'Clear approach, correct logic, complexity discussion, and edge cases.',
        'key_points': ['approach', 'logic', 'complexity', 'edge cases'],
    })
    idx += 1

    questions.append({
        'id': f'q_{idx}',
        'text': 'Before we close, what role or team are you targeting next, and why are you a strong fit?',
        'topic': 'closing',
        'difficulty': 'medium',
        'type': 'closing',
        'source_area': 'motivation',
        'expected_answer': 'Role preference, motivation, and fit with strengths and experience.',
        'key_points': ['role preference', 'motivation', 'fit'],
    })

    return questions


def _ai_questions(resume_text, insights):
    api_key = os.getenv('GROQ_API_KEY')
    if not api_key or Groq is None:
        return None

    client = Groq(api_key=api_key)
    skills = insights.get('skills') or []
    projects = insights.get('projects') or []
    certs = insights.get('certifications') or []
    depth = insights.get('depth') or 'medium'
    skills_text = ', '.join(skills[:8]) if skills else 'general software engineering fundamentals'
    project_text = '; '.join(projects[:2]) if projects else 'Not explicitly listed'
    cert_text = '; '.join(certs[:2]) if certs else 'None detected'
    resume_excerpt = resume_text[:4500]

    prompt = f"""
You are conducting a realistic conversational technical interview.

Use the full resume context below and produce JSON only in this exact shape:
{{
  "interviewer_intro": "...",
  "questions": [
        {{
            "id":"q_1",
            "text":"...",
            "topic":"...",
            "difficulty":"medium",
            "type":"self_intro",
            "source_area":"summary|experience|education|skills|projects|certifications|coding|motivation",
            "expected_answer":"...",
            "key_points":["point1","point2","point3"]
        }}
  ]
}}

Resume excerpt:
{resume_excerpt}

Detected skills: {skills_text}
Detected projects: {project_text}
Detected certifications: {cert_text}
Depth hint: {depth}

Interview requirements:
1) Start with a professional interviewer introduction sentence.
2) Ask candidate self introduction as first question.
3) Ask resume walkthrough touching overall profile.
4) For each top 3 skills: ask one basic and one medium question.
5) Ask one project deep-dive question (only one project question).
6) Ask one coding/programming question.
7) Include at least one question from experience and one from education.
8) If certifications exist, include one certification application question.
9) Ask a closing fit/motivation question.
10) Keep questions conversational and natural (real interviewer style).
11) Return 10-12 questions total.

Difficulty values must be only medium or deep.
"""

    response = client.chat.completions.create(
        model='llama-3.3-70b-versatile',
        messages=[
            {'role': 'system', 'content': 'You are an AI interviewer. Return strict JSON only, no markdown.'},
            {'role': 'user', 'content': prompt},
        ],
        temperature=0.2,
        max_tokens=1400,
    )

    content = (response.choices[0].message.content or '').strip()

    try:
        parsed = json.loads(content)
    except Exception:
        match = re.search(r'\[.*\]', content, re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
        except Exception:
            return None

    if not isinstance(parsed, dict):
        return None

    questions_raw = parsed.get('questions')
    if not isinstance(questions_raw, list) or not questions_raw:
        return None

    interviewer_intro = str(parsed.get('interviewer_intro') or '').strip()
    questions = []
    for idx, item in enumerate(questions_raw, start=1):
        if not isinstance(item, dict):
            continue
        questions.append({
            'id': str(item.get('id') or f'q_{idx}'),
            'text': str(item.get('text') or '').strip(),
            'topic': str(item.get('topic') or 'general').strip(),
            'difficulty': 'deep' if str(item.get('difficulty')).lower() == 'deep' else 'medium',
            'type': str(item.get('type') or 'general').strip(),
            'source_area': str(item.get('source_area') or 'general').strip(),
            'expected_answer': str(item.get('expected_answer') or '').strip(),
            'key_points': [str(p).strip() for p in (item.get('key_points') or []) if str(p).strip()],
        })

    questions = [q for q in questions if q['text']]
    if not questions:
        return None

    return {
        'interviewer_intro': interviewer_intro,
        'questions': questions[:12],
    }


def _jd_resume_interview_questions(resume_text: str, job_description: str):
    score_payload = generate_ats_score(resume_text, job_description)
    matched_keywords = score_payload.get('matched_keywords') or []
    matched_keywords = [str(k).strip() for k in matched_keywords if str(k).strip()]
    top_matches = matched_keywords[:4]

    # Fallback when there are very few lexical matches.
    if not top_matches:
        resume_phrases = set(extract_phrases(resume_text, max_n=2))
        jd_phrases = set(extract_phrases(job_description, max_n=2))
        overlap = sorted([p for p in (resume_phrases & jd_phrases) if len(p) > 3])
        top_matches = overlap[:4]

    if not top_matches:
        top_matches = ['problem solving', 'communication']

    interviewer_intro = (
        'Hi, I am your interviewer today. We reviewed your resume against the job description, '
        'and I will focus on the strongest matched areas first, followed by applied and coding questions.'
    )

    questions = []
    idx = 1
    questions.append({
        'id': f'q_{idx}',
        'text': 'Please start with a short self-introduction and explain why this role matches your profile.',
        'topic': 'introduction',
        'difficulty': 'medium',
        'type': 'self_intro',
        'source_area': 'summary',
        'expected_answer': 'Concise introduction with role fit and motivation.',
        'key_points': ['background', 'role fit', 'motivation'],
    })
    idx += 1

    questions.append({
        'id': f'q_{idx}',
        'text': 'Walk me through the parts of your resume that best align with this job description.',
        'topic': 'resume_jd_alignment',
        'difficulty': 'medium',
        'type': 'resume_walkthrough',
        'source_area': 'alignment',
        'expected_answer': 'Specific resume sections mapped to JD responsibilities.',
        'key_points': ['alignment', 'relevant experience', 'impact'],
    })
    idx += 1

    for kw in top_matches[:3]:
        questions.append({
            'id': f'q_{idx}',
            'text': f'Basic check on {kw}: explain the concept briefly and where you used it.',
            'topic': kw,
            'difficulty': 'medium',
            'type': 'match_basic',
            'source_area': 'matched_keywords',
            'expected_answer': f'Define {kw} and provide one practical usage example.',
            'key_points': [kw, 'definition', 'usage'],
        })
        idx += 1
        questions.append({
            'id': f'q_{idx}',
            'text': f'Medium scenario on {kw}: describe a challenge, your approach, trade-offs, and measurable result.',
            'topic': kw,
            'difficulty': 'medium',
            'type': 'match_medium',
            'source_area': 'matched_keywords',
            'expected_answer': f'Challenge context for {kw}, decision process, trade-offs, and measurable outcome.',
            'key_points': [kw, 'challenge', 'trade-offs', 'outcome'],
        })
        idx += 1

    questions.append({
        'id': f'q_{idx}',
        'text': 'Pick one project from your resume that is most relevant to this JD and explain architecture, your contribution, and impact.',
        'topic': 'project',
        'difficulty': 'medium',
        'type': 'project_deep_dive',
        'source_area': 'projects',
        'expected_answer': 'Project context, architecture choices, individual contribution, and impact metrics.',
        'key_points': ['project context', 'architecture', 'contribution', 'impact'],
    })
    idx += 1

    coding_focus = top_matches[0] if top_matches else 'data structures'
    questions.append({
        'id': f'q_{idx}',
        'text': f'Coding question: write a program related to {coding_focus} and explain complexity plus edge cases.',
        'topic': 'coding',
        'difficulty': 'medium',
        'type': 'coding',
        'source_area': 'coding',
        'expected_answer': 'Correct approach, complexity analysis, and edge-case handling.',
        'key_points': ['approach', 'complexity', 'edge cases'],
    })
    idx += 1

    questions.append({
        'id': f'q_{idx}',
        'text': 'Finally, what gaps do you see between your profile and this JD, and how will you close them quickly?',
        'topic': 'closing',
        'difficulty': 'medium',
        'type': 'closing',
        'source_area': 'motivation',
        'expected_answer': 'Honest gap analysis, practical upskilling plan, and confidence in execution.',
        'key_points': ['gaps', 'plan', 'timeline'],
    })

    return {
        'interviewer_intro': interviewer_intro,
        'questions': questions,
        'matched_keywords': top_matches,
        'match_score': score_payload.get('score'),
    }


@api_view(['POST'])
@permission_classes([])
@parser_classes([MultiPartParser, FormParser])
def resume_interview_questions_view(request):
    """Generate conversational interview script from the full resume."""
    try:
        resume_file = request.FILES.get('resume')
        if not resume_file:
            return Response({'error': 'resume file is required (field name: resume)'}, status=status.HTTP_400_BAD_REQUEST)

        resume_text = _extract_resume_text(resume_file)
        if not resume_text.strip():
            return Response({'error': 'Could not extract text from resume file'}, status=status.HTTP_400_BAD_REQUEST)

        insights = _extract_resume_insights(resume_text)
        ai_payload = _ai_questions(resume_text=resume_text, insights=insights)
        interviewer_intro = (
            ai_payload.get('interviewer_intro')
            if ai_payload and isinstance(ai_payload, dict)
            else "Hi, I am your interviewer today. We will have a conversational technical interview based on your resume."
        )
        questions = (
            ai_payload.get('questions')
            if ai_payload and isinstance(ai_payload, dict)
            else None
        )

        if not questions:
            questions = _fallback_questions(insights)

        return Response({
            'session_id': str(uuid.uuid4()),
            'interviewer_intro': interviewer_intro,
            'questions': questions,
            'insights': insights,
            'message': 'Interview questions generated successfully.'
        }, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([])
@parser_classes([MultiPartParser, FormParser])
def jd_resume_interview_questions_view(request):
    """Generate conversational interview from JD+Resume matched areas."""
    try:
        resume_file = request.FILES.get('resume')
        jd = request.data.get('jobDescription') or request.data.get('job_description')

        if not resume_file:
            return Response({'error': 'resume file is required (field name: resume)'}, status=status.HTTP_400_BAD_REQUEST)
        if not jd or not str(jd).strip():
            return Response({'error': 'jobDescription is required for JD+Resume interview'}, status=status.HTTP_400_BAD_REQUEST)

        resume_text = _extract_resume_text(resume_file)
        if not resume_text.strip():
            return Response({'error': 'Could not extract text from resume file'}, status=status.HTTP_400_BAD_REQUEST)

        payload = _jd_resume_interview_questions(resume_text=resume_text, job_description=str(jd))

        return Response({
            'session_id': str(uuid.uuid4()),
            'interviewer_intro': payload['interviewer_intro'],
            'questions': payload['questions'],
            'insights': {
                'matched_keywords': payload.get('matched_keywords', []),
                'match_score': payload.get('match_score'),
            },
            'message': 'JD+Resume interview questions generated successfully.'
        }, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

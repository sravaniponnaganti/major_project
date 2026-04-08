"""
ATS scoring utility (demo).

Provides a single function `generate_ats_score(resume_text, job_description)` that
returns a realistic score based on keyword matching and content analysis.
This module intentionally does not use any database or external service.
"""
import re
from typing import Optional, Dict, Set


# Common technical skills and keywords
TECH_SKILLS = {
    'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'golang', 'rust',
    'sql', 'mysql', 'postgresql', 'mongodb', 'redis', 'elasticsearch',
    'react', 'angular', 'vue', 'django', 'flask', 'fastapi', 'spring',
    'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'jenkins',
    'git', 'linux', 'windows', 'macos', 'unix', 'bash', 'shell',
    'html', 'css', 'rest', 'graphql', 'api', 'microservices',
    'agile', 'scrum', 'devops', 'ci/cd', 'testing', 'unit test',
    'machine learning', 'deep learning', 'tensorflow', 'pytorch',
    'data science', 'analytics', 'tableau', 'power bi'
}

EXPERIENCE_KEYWORDS = {
    'year', 'years', 'month', 'months', 'experience', 'senior', 'lead',
    'manager', 'architect', 'engineer', 'developer', 'specialist'
}

EDUCATION_KEYWORDS = {
    'bachelor', 'master', 'phd', 'degree', 'university', 'college',
    'certification', 'certified', 'bootcamp', 'course'
}

CONCEPT_KEYWORDS = {
    'data structures', 'algorithms', 'object-oriented', 'oop', 'programming',
    'software engineering', 'software development', 'computer science',
    'fundamentals', 'design patterns', 'database', 'web development'
}

# Stop words that are too generic
STOP_WORDS = {
    'and', 'or', 'the', 'a', 'is', 'are', 'be', 'we', 'in', 'on', 'at',
    'to', 'for', 'of', 'with', 'by', 'as', 'from', 'up', 'about', 'out',
    'this', 'that', 'it', 'your', 'you', 'our', 'their', 'will', 'do'
}


def normalize_phrase(s: str) -> str:
    """Normalize a phrase by lowercasing and removing non-alphanumeric characters (collapse to spaces)."""
    s = s.lower()
    # replace non-alphanumeric characters with spaces
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def extract_phrases(text: str, max_n: int = 3) -> Set[str]:
    """Extract unigrams, bigrams, and up to `max_n`-grams from the text, normalized.

    This helps match multi-word skills like 'machine learning' or 'power bi'.
    """
    if not text:
        return set()

    text_lower = text.lower()
    # tokenise on words and keep plus/hash characters used in names like c++ or c#
    tokens = re.findall(r"[a-z0-9+#]+", text_lower)

    phrases = set()
    n_tokens = len(tokens)
    for n in range(1, min(max_n, n_tokens) + 1):
        for i in range(n_tokens - n + 1):
            phrase = ' '.join(tokens[i:i + n])
            phrases.add(normalize_phrase(phrase))

    return phrases


def calculate_realistic_score(
    resume_text: str,
    job_description: Optional[str] = None
) -> Dict:
    """Calculate a realistic ATS score based on resume-JD matching."""
    
    if not resume_text or not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError('resumeText is required')

    resume_lower = resume_text.lower()
    resume_phrases = extract_phrases(resume_text)
    
    # Filter out stop words from phrases (keep phrases with real meaning)
    resume_phrases_filtered = set(p for p in resume_phrases if p not in STOP_WORDS and len(p) > 2)
    
    # Base score calculation
    base_score = 30
    
    # Check for tech skills (each match +5)
    TECH_SKILLS_NORMALIZED = set(normalize_phrase(s) for s in TECH_SKILLS)
    tech_matches = len(resume_phrases_filtered & TECH_SKILLS_NORMALIZED)
    base_score += min(tech_matches * 5, 25)
    
    # Check for experience keywords (+5)
    exp_matches = len(resume_phrases_filtered & set(normalize_phrase(s) for s in EXPERIENCE_KEYWORDS))
    if exp_matches > 0:
        base_score += 5
    
    # Check for education keywords (+5)
    edu_matches = len(resume_phrases_filtered & set(normalize_phrase(s) for s in EDUCATION_KEYWORDS))
    if edu_matches > 0:
        base_score += 5
    
    # Check for concept keywords like "data structures", "algorithms", etc. (+3 each)
    CONCEPT_KEYWORDS_NORMALIZED = set(normalize_phrase(s) for s in CONCEPT_KEYWORDS)
    concept_matches = len(resume_phrases_filtered & CONCEPT_KEYWORDS_NORMALIZED)
    base_score += min(concept_matches * 3, 10)
    
    # Check for email/contact info (+3)
    if re.search(r'\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b', resume_lower):
        base_score += 3
    
    # Check for phone (+2)
    if re.search(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', resume_text):
        base_score += 2
    
    # Check for common sections (+2 for each)
    if re.search(r'\b(experience|work\s+history|employment)\b', resume_lower):
        base_score += 2
    if re.search(r'\b(education|academic)\b', resume_lower):
        base_score += 2
    if re.search(r'\b(skills|competencies)\b', resume_lower):
        base_score += 2
    
    result_type = 'resume_only'
    keywords_matched = tech_matches + concept_matches
    match_percentage = min(base_score, 100)
    matched_keywords_list = []
    
    # Job description matching
    if job_description and isinstance(job_description, str) and job_description.strip():
        result_type = 'resume_and_job_description'
        jd_phrases = extract_phrases(job_description)
        jd_phrases_filtered = set(p for p in jd_phrases if p not in STOP_WORDS and len(p) > 2)

        # Calculate meaningful phrase overlap (filtered stop words)
        all_phrase_matches = resume_phrases_filtered & jd_phrases_filtered
        
        # Track specific skill/concept matches
        jd_tech_skills = jd_phrases_filtered & TECH_SKILLS_NORMALIZED
        jd_resume_tech_matches = resume_phrases_filtered & jd_tech_skills
        
        jd_concepts = jd_phrases_filtered & CONCEPT_KEYWORDS_NORMALIZED
        jd_resume_concept_matches = resume_phrases_filtered & jd_concepts
        
        # Calculate match percentage based on meaningful phrases in JD
        if len(jd_phrases_filtered) > 0:
            match_percentage = min(100, int((len(all_phrase_matches) / len(jd_phrases_filtered)) * 100))
        else:
            match_percentage = 50

        # Apply JD boost based on match percentage (not flat)
        # Match %: 0-20% = +5, 20-40% = +10, 40-60% = +20, 60-80% = +30, 80%+ = +40
        if match_percentage >= 80:
            jd_boost = 40
        elif match_percentage >= 60:
            jd_boost = 30
        elif match_percentage >= 40:
            jd_boost = 20
        elif match_percentage >= 20:
            jd_boost = 10
        else:
            jd_boost = 5
        
        base_score += jd_boost

        # Build keyword list: tech skills first, then concepts, then other matches
        matched_keywords_list = sorted(list(jd_resume_tech_matches))
        matched_keywords_list.extend(sorted(list(jd_resume_concept_matches)))
        
        # If we found good matches, show them; otherwise just show tech skills
        if not matched_keywords_list:
            matched_keywords_list = sorted(list(all_phrase_matches))[:10]
        
        keywords_matched = len(all_phrase_matches)
    
    # Cap score at 100
    final_score = min(base_score, 100)
    
    return {
        'score': final_score,
        'max_score': 100,
        'type': result_type,
        'keywords_matched': keywords_matched,
        'match_percentage': match_percentage,
        'message': 'ATS score based on resume content analysis and keyword matching.',
        # Debug fields to help frontend understand matching (safe to include)
        'resume_phrases_count': len(resume_phrases_filtered),
        'total_jd_phrases': len(jd_phrases_filtered) if job_description and isinstance(job_description, str) and job_description.strip() else 0,
        'matched_keywords': matched_keywords_list
    }


def generate_ats_score(resume_text: str, job_description: Optional[str] = None) -> Dict:
    """Generate a realistic ATS score."""
    return calculate_realistic_score(resume_text, job_description)


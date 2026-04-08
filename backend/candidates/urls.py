from django.urls import path
from .views import (
    CandidateListCreateView, 
    validate_candidate_id, 
    download_resume, 
    ResumeUploadView, 
    auto_generate_questions,
    get_candidate_questions,
    transcribe_audio_view,
    save_audio_response,
    manual_evaluate_candidate,
    get_detailed_report,
    start_interview,
    complete_interview,
    terminate_interview
)
from .ats_views import ats_score_view, ats_score_file_view, resume_interview_questions_view, jd_resume_interview_questions_view

urlpatterns = [
    path('', CandidateListCreateView.as_view(), name='candidate-list-create'),
    path('validate/', validate_candidate_id, name='validate-candidate-id'),
    path('upload-resume/', ResumeUploadView.as_view(), name='upload-resume'),
    path('download-resume/<str:candidate_id>/', download_resume, name='download-resume'),
    path('auto-generate-questions/', auto_generate_questions, name='auto-generate-questions'),
    path('questions/<str:candidate_id>/', get_candidate_questions, name='get-candidate-questions'),
    path('transcribe-audio/', transcribe_audio_view, name='transcribe-audio'),
     path('ats/score/', ats_score_view, name='ats-score'),
     path('ats/score-file/', ats_score_file_view, name='ats-score-file'),
    path('ats/interview-questions/', resume_interview_questions_view, name='resume-interview-questions'),
    path('ats/jd-interview-questions/', jd_resume_interview_questions_view, name='jd-resume-interview-questions'),
    path('save-audio-response/', save_audio_response, name='save-audio-response'),
    path('manual-evaluate/', manual_evaluate_candidate, name='manual-evaluate-candidate'),
    path('detailed-report/<str:candidate_id>/', get_detailed_report, name='detailed-report'),
    path('start-interview/', start_interview, name='start-interview'),
    path('complete-interview/', complete_interview, name='complete-interview'),
    path('terminate-interview/', terminate_interview, name='terminate-interview'),
]
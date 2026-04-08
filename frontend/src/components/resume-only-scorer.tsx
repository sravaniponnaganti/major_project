import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTheme } from '../contexts/ThemeContext';

interface InterviewQuestion {
  id: string;
  text: string;
  topic: string;
  difficulty: 'medium' | 'deep';
  type?: string;
  source_area?: string;
  expected_answer?: string;
  key_points?: string[];
}

interface AnswerEvaluation {
  verdict: 'Correct' | 'Partially Correct' | 'Incorrect';
  score: number;
  feedback: string;
  missingPoints: string[];
}

interface InterviewAnswer {
  questionId: string;
  questionText: string;
  answer: string;
  topic: string;
  difficulty: 'medium' | 'deep';
  timeSpentSec: number;
  evaluation: AnswerEvaluation;
}

interface InterviewInsights {
  skills: string[];
  has_certification: boolean;
  depth: 'medium' | 'deep';
  projects?: string[];
  education?: string[];
  experience?: string[];
  years_of_experience?: number;
  certifications?: string[];
}

const ResumeOnlyScorer: React.FC = () => {
  const navigate = useNavigate();
  const { isDarkMode, toggleDarkMode } = useTheme();

  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [resumeFileName, setResumeFileName] = useState<string>('');
  const [atsResult, setAtsResult] = useState<any>(null);
  const [loadingAts, setLoadingAts] = useState<boolean>(false);

  const [interviewLoading, setInterviewLoading] = useState<boolean>(false);
  const [interviewError, setInterviewError] = useState<string>('');
  const [interviewQuestions, setInterviewQuestions] = useState<InterviewQuestion[]>([]);
  const [interviewerIntro, setInterviewerIntro] = useState<string>('');
  const [interviewInsights, setInterviewInsights] = useState<InterviewInsights | null>(null);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState<number>(0);
  const [currentAnswer, setCurrentAnswer] = useState<string>('');
  const [answers, setAnswers] = useState<InterviewAnswer[]>([]);
  const [questionTimeSec, setQuestionTimeSec] = useState<number>(0);
  const [interviewCompleted, setInterviewCompleted] = useState<boolean>(false);
  const [currentEvaluation, setCurrentEvaluation] = useState<AnswerEvaluation | null>(null);
  const [isListening, setIsListening] = useState<boolean>(false);
  const [micError, setMicError] = useState<string>('');
  const [speechSupported, setSpeechSupported] = useState<boolean>(false);
  const interviewPanelRef = useRef<HTMLDivElement | null>(null);
  const recognitionRef = useRef<any>(null);
  const speechPrefixRef = useRef<string>('');

  const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000/api';

  const handleResumeFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.name.toLowerCase().match(/\.(pdf|txt)$/)) {
      alert('Please upload a PDF or TXT file');
      return;
    }

    setResumeFileName(file.name);
    setResumeFile(file);
    setInterviewError('');
  };

  const getAtsScore = async () => {
    setLoadingAts(true);
    setAtsResult(null);
    setInterviewError('');
    try {
      if (!resumeFile) {
        setAtsResult({ error: 'No resume file uploaded' });
        setLoadingAts(false);
        return;
      }

      const form = new FormData();
      form.append('resume', resumeFile);

      const res = await fetch(`${API_BASE_URL}/candidates/ats/score-file/`, {
        method: 'POST',
        body: form,
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.error || `ATS API request failed (${res.status})`);
      }
      setAtsResult(data);
      setInterviewQuestions([]);
      setInterviewerIntro('');
      setInterviewCompleted(false);
      setAnswers([]);
      setCurrentAnswer('');
      setCurrentQuestionIndex(0);
      setQuestionTimeSec(0);
    } catch (err) {
      const isNetworkError = err instanceof TypeError;
      setAtsResult({
        error: isNetworkError
          ? `Cannot connect to ATS backend at ${process.env.REACT_APP_API_URL || 'http://localhost:8000/api'}. Start Django server with: python manage.py runserver`
          : (err as Error).message || 'Failed to fetch ATS score',
      });
    } finally {
      setLoadingAts(false);
    }
  };

  const startInterview = async () => {
    setInterviewLoading(true);
    setInterviewError('');

    try {
      if (!resumeFile) {
        setInterviewError('Upload and score a resume before starting interview.');
        setInterviewLoading(false);
        return;
      }

      const form = new FormData();
      form.append('resume', resumeFile);

      const res = await fetch(`${API_BASE_URL}/candidates/ats/interview-questions/`, {
        method: 'POST',
        body: form,
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.error || `Interview API request failed (${res.status})`);
      }

      const questions = (data.questions || []) as InterviewQuestion[];
      if (!questions.length) {
        throw new Error('No interview questions were generated.');
      }

      setInterviewQuestions(questions);
      setInterviewerIntro(
        data.interviewer_intro ||
          'Hi, I am your interviewer today. Let us begin with a quick introduction and then walk through your resume.'
      );
      setInterviewInsights(data.insights || null);
      setCurrentQuestionIndex(0);
      setCurrentAnswer('');
      setAnswers([]);
      setQuestionTimeSec(0);
      setInterviewCompleted(false);
      setCurrentEvaluation(null);
      setMicError('');
      setTimeout(() => {
        interviewPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 100);
    } catch (err) {
      setInterviewError((err as Error).message || 'Unable to start interview.');
    } finally {
      setInterviewLoading(false);
    }
  };

  useEffect(() => {
    const hasSpeech = typeof window !== 'undefined' && !!((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition);
    setSpeechSupported(hasSpeech);
  }, []);

  useEffect(() => {
    if (!interviewQuestions.length || interviewCompleted) return;

    const timer = setInterval(() => {
      setQuestionTimeSec((prev) => prev + 1);
    }, 1000);

    return () => clearInterval(timer);
  }, [interviewQuestions, currentQuestionIndex, interviewCompleted]);

  useEffect(() => {
    if (!interviewQuestions.length || interviewCompleted) return;
    const currentQuestion = interviewQuestions[currentQuestionIndex];
    if (!currentQuestion || typeof window === 'undefined' || !window.speechSynthesis) return;

    try {
      window.speechSynthesis.cancel();
      const prefix = currentQuestionIndex === 0 && interviewerIntro
        ? `${interviewerIntro} First question: `
        : '';
      const utterance = new SpeechSynthesisUtterance(`${prefix}${currentQuestion.text}`);
      utterance.rate = 0.95;
      utterance.pitch = 1;
      window.speechSynthesis.speak(utterance);
    } catch (e) {
      // No-op if speech synthesis is unavailable in browser.
    }
  }, [interviewQuestions, currentQuestionIndex, interviewCompleted, interviewerIntro]);

  useEffect(() => {
    return () => {
      try {
        if (recognitionRef.current) {
          recognitionRef.current.stop();
        }
      } catch (e) {
        // no-op
      }
    };
  }, []);

  const startListening = () => {
    setMicError('');
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setMicError('Speech recognition is not supported in this browser. Please use Chrome/Edge.');
      return;
    }

    try {
      const recognition = new SR();
      recognitionRef.current = recognition;
      recognition.lang = 'en-US';
      recognition.continuous = true;
      recognition.interimResults = true;

      speechPrefixRef.current = currentAnswer ? `${currentAnswer.trim()} ` : '';

      recognition.onresult = (event: any) => {
        let finalText = '';
        let interimText = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const transcript = event.results[i][0]?.transcript || '';
          if (event.results[i].isFinal) {
            finalText += transcript;
          } else {
            interimText += transcript;
          }
        }

        const merged = `${speechPrefixRef.current}${finalText}${interimText}`.trim();
        setCurrentAnswer(merged);
      };

      recognition.onerror = (event: any) => {
        setMicError(`Microphone error: ${event?.error || 'unknown error'}`);
        setIsListening(false);
      };

      recognition.onend = () => {
        setIsListening(false);
      };

      recognition.start();
      setIsListening(true);
    } catch (e) {
      setMicError('Unable to start microphone. Please allow microphone permission and try again.');
      setIsListening(false);
    }
  };

  const stopListening = () => {
    try {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      setIsListening(false);
    } catch (e) {
      setIsListening(false);
    }
  };

  const resetAll = () => {
    setAtsResult(null);
    setResumeFileName('');
    setResumeFile(null);
    setInterviewLoading(false);
    setInterviewError('');
    setMicError('');
    setInterviewQuestions([]);
    setInterviewerIntro('');
    setInterviewInsights(null);
    setCurrentQuestionIndex(0);
    setCurrentAnswer('');
    setAnswers([]);
    setQuestionTimeSec(0);
    setInterviewCompleted(false);
    setCurrentEvaluation(null);
    stopListening();
  };

  const tokenize = (text: string) =>
    (text || '')
      .toLowerCase()
      .replace(/[^a-z0-9\s]/g, ' ')
      .split(/\s+/)
      .filter((w) => w.length > 2);

  const evaluateAnswer = (question: InterviewQuestion, answer: string): AnswerEvaluation => {
    const answerLower = (answer || '').toLowerCase();
    const keyPoints = (question.key_points || []).map((k) => k.toLowerCase());
    const expected = (question.expected_answer || '').toLowerCase();

    if (!answer.trim()) {
      return {
        verdict: 'Incorrect',
        score: 0,
        feedback: 'No answer captured. Please provide a complete response.',
        missingPoints: keyPoints,
      };
    }

    let matched = 0;
    const missing: string[] = [];

    keyPoints.forEach((kp) => {
      const kpTokens = tokenize(kp);
      const tokenHit = kpTokens.some((t) => answerLower.includes(t));
      if (answerLower.includes(kp) || tokenHit) {
        matched += 1;
      } else {
        missing.push(kp);
      }
    });

    const expectedTokens = tokenize(expected);
    const expectedHits = expectedTokens.filter((t) => answerLower.includes(t)).length;
    const expectedRatio = expectedTokens.length ? expectedHits / expectedTokens.length : 0;
    const keyRatio = keyPoints.length ? matched / keyPoints.length : 0;

    const lengthBonus = answer.trim().split(/\s+/).length >= 25 ? 0.1 : 0;
    const raw = Math.min(1, keyRatio * 0.7 + expectedRatio * 0.2 + lengthBonus);
    const score = Math.round(raw * 100);

    let verdict: AnswerEvaluation['verdict'] = 'Incorrect';
    if (score >= 70) verdict = 'Correct';
    else if (score >= 40) verdict = 'Partially Correct';

    const feedback =
      verdict === 'Correct'
        ? 'Good answer. You covered the expected points clearly.'
        : verdict === 'Partially Correct'
          ? 'Decent answer, but include more concrete details and cover missing points.'
          : 'This answer missed key points. Try to structure your response with context, approach, and outcome.';

    return { verdict, score, feedback, missingPoints: missing };
  };

  const submitCurrentAnswer = () => {
    if (isListening) {
      stopListening();
    }
    if (!currentAnswer.trim()) {
      setInterviewError('Please answer using microphone (or text) before submission.');
      return;
    }
    const q = interviewQuestions[currentQuestionIndex];
    const evaluation = evaluateAnswer(q, currentAnswer);
    const newAnswer: InterviewAnswer = {
      questionId: q.id,
      questionText: q.text,
      answer: currentAnswer.trim(),
      topic: q.topic,
      difficulty: q.difficulty,
      timeSpentSec: questionTimeSec,
      evaluation,
    };
    setAnswers([...answers, newAnswer]);
    setCurrentEvaluation(evaluation);
    setInterviewError('');
  };

  const goToNextAfterEvaluation = () => {
    if (currentQuestionIndex === interviewQuestions.length - 1) {
      setInterviewCompleted(true);
      return;
    }
    setCurrentQuestionIndex((prev) => prev + 1);
    setCurrentAnswer('');
    setQuestionTimeSec(0);
    setCurrentEvaluation(null);
    setMicError('');
  };

  const currentQuestion = interviewQuestions[currentQuestionIndex];
  const avgAnswerLength = answers.length
    ? Math.round(answers.reduce((sum, a) => sum + a.answer.length, 0) / answers.length)
    : 0;

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-100 dark:from-gray-900 dark:via-slate-900 dark:to-indigo-950 transition-colors duration-300">
      <header className="bg-surface-white/95 dark:bg-gray-900/80 backdrop-blur-premium shadow-premium py-6 px-8 flex justify-between items-center sticky top-0 z-50 transition-colors duration-300 border-b border-professional-400/10">
        <div className="flex items-center gap-3">
          <button onClick={() => navigate('/')} className="hover:opacity-70 transition-opacity">
            <div className="bg-gradient-to-r from-indigo-600 to-blue-600 p-2 rounded-xl">
              <svg className="h-8 w-8 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
              </svg>
            </div>
          </button>
          <span className="text-3xl font-bold bg-gradient-to-r from-indigo-700 to-blue-600 bg-clip-text text-transparent tracking-wide">HireIQ</span>
        </div>
        <div className="flex items-center space-x-4">
          <button
            onClick={toggleDarkMode}
            className="p-2 rounded-lg bg-gray-100 dark:bg-gray-800 hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors duration-200"
            aria-label="Toggle dark mode"
          >
            {isDarkMode ? (
              <svg className="w-5 h-5 text-yellow-500" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z" clipRule="evenodd" />
              </svg>
            ) : (
              <svg className="w-5 h-5 text-gray-700" fill="currentColor" viewBox="0 0 20 20">
                <path d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z" />
              </svg>
            )}
          </button>
          <button
            onClick={() => navigate('/')}
            className="px-6 py-2 bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors font-medium"
          >
            Back to Home
          </button>
        </div>
      </header>

      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="mb-12 text-center">
          <div className="flex items-center justify-center gap-3 mb-4">
            <div className="bg-gradient-to-r from-indigo-600 to-blue-600 p-3 rounded-2xl">
              <svg className="h-8 w-8 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
            </div>
            <h1 className="text-4xl font-bold bg-gradient-to-r from-indigo-700 to-blue-600 bg-clip-text text-transparent">Resume Score Analysis</h1>
          </div>
          <p className="text-xl text-gray-600 dark:text-gray-400">Upload your resume to get ATS score, then start an AI real-time interview.</p>
        </div>

        <div className="bg-surface-white/95 dark:bg-gray-800 rounded-2xl p-8 shadow-elevated border border-professional-300/10">
          <div className="mb-6">
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">Upload Resume <span className="text-red-500">*</span></label>
            <div className="flex items-center gap-3">
              <label className="flex-1 flex items-center justify-center px-4 py-8 border-2 border-dashed border-indigo-300 dark:border-indigo-600 rounded-lg cursor-pointer hover:border-indigo-500 dark:hover:border-indigo-500 bg-indigo-50 dark:bg-indigo-900/20 transition-colors">
                <span className="text-center">
                  <svg className="mx-auto h-12 w-12 text-indigo-600 dark:text-indigo-400 mb-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                  </svg>
                  <div className="text-sm font-medium text-indigo-700 dark:text-indigo-300">{resumeFileName ? `✓ ${resumeFileName}` : 'Upload Resume'}</div>
                  <div className="text-xs text-indigo-600 dark:text-indigo-400">PDF or TXT</div>
                </span>
                <input type="file" accept=".pdf,.txt" onChange={handleResumeFileUpload} className="hidden" />
              </label>
              {resumeFileName && (
                <button
                  onClick={() => {
                    setResumeFileName('');
                    setResumeFile(null);
                  }}
                  className="px-4 py-2 bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 rounded-lg font-medium hover:bg-red-200 dark:hover:bg-red-900/50 transition-colors"
                >
                  Remove
                </button>
              )}
            </div>
          </div>

          <div className="flex gap-3 mb-6">
            <button
              onClick={getAtsScore}
              disabled={loadingAts || !resumeFile}
              className="flex-1 bg-indigo-600 text-white px-6 py-3 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed hover:bg-indigo-700 transition-colors font-semibold text-lg shadow-md hover:shadow-lg"
            >
              {loadingAts ? 'Analyzing...' : 'Score Resume'}
            </button>
            <button
              onClick={resetAll}
              className="px-6 py-3 bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-gray-100 rounded-lg hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors font-semibold"
            >
              Clear
            </button>
          </div>

          {atsResult && (
            <div className="p-6 bg-gradient-to-br from-slate-50 to-blue-50 dark:from-gray-900 dark:to-gray-800 rounded-lg border-2 border-indigo-200 dark:border-indigo-700">
              {atsResult.error ? (
                <div className="text-red-600 dark:text-red-400 font-medium">{atsResult.error}</div>
              ) : (
                <div className="space-y-6">
                  <div className="bg-white dark:bg-gray-800 rounded-lg p-6 border border-gray-200 dark:border-gray-700">
                    <div className="flex items-center justify-between mb-4">
                      <span className="text-gray-700 dark:text-gray-300 font-semibold">Resume Score</span>
                      <div className="flex items-baseline gap-2">
                        <span className="text-5xl font-bold text-indigo-600 dark:text-indigo-400">{atsResult.score}</span>
                        <span className="text-2xl text-gray-600 dark:text-gray-400">/100</span>
                      </div>
                    </div>
                    <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-3 overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-indigo-500 to-blue-600 rounded-full transition-all duration-500" style={{ width: `${Math.min(atsResult.score, 100)}%` }}></div>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    {atsResult.type && (
                      <div className="bg-white dark:bg-gray-800 rounded-lg p-4 border border-gray-200 dark:border-gray-700">
                        <span className="text-sm text-gray-600 dark:text-gray-400 font-medium">Scoring Type</span>
                        <p className="text-lg font-bold text-gray-900 dark:text-white mt-1">{atsResult.type === 'resume_only' ? 'Resume Only' : 'Resume + JD'}</p>
                      </div>
                    )}
                    {atsResult.keywords_matched !== undefined && atsResult.keywords_matched !== null && (
                      <div className="bg-white dark:bg-gray-800 rounded-lg p-4 border border-gray-200 dark:border-gray-700">
                        <span className="text-sm text-gray-600 dark:text-gray-400 font-medium">Keywords Matched</span>
                        <p className="text-lg font-bold text-blue-600 dark:text-blue-400 mt-1">{atsResult.keywords_matched}</p>
                      </div>
                    )}
                  </div>

                  {atsResult.message && (
                    <div className="bg-blue-50 dark:bg-blue-900/20 border-l-4 border-blue-500 dark:border-blue-600 p-4 rounded">
                      <p className="text-blue-800 dark:text-blue-300 text-sm italic">{atsResult.message}</p>
                    </div>
                  )}

                  <button
                    onClick={startInterview}
                    disabled={interviewLoading}
                    className="w-full bg-gradient-to-r from-purple-600 to-pink-600 text-white px-6 py-3 rounded-lg hover:from-purple-700 hover:to-pink-700 transition-colors font-semibold text-lg shadow-md hover:shadow-lg disabled:opacity-60 disabled:cursor-not-allowed"
                  >
                    {interviewLoading ? 'Preparing AI Interview...' : 'Take Interview Now'}
                  </button>

                  {interviewLoading && (
                    <div className="text-sm text-purple-700 dark:text-purple-300 font-medium">
                      Generating resume-based interview questions. This may take a few seconds...
                    </div>
                  )}

                  {interviewError && <div className="text-red-600 dark:text-red-400 text-sm font-medium">{interviewError}</div>}
                </div>
              )}
            </div>
          )}
        </div>

        {interviewQuestions.length > 0 && (
          <div ref={interviewPanelRef} className="mt-8 bg-surface-white/95 dark:bg-gray-800 rounded-2xl p-8 shadow-elevated border border-professional-300/10">
            {!interviewCompleted ? (
              <>
                <div className="flex items-center justify-between mb-6">
                  <h2 className="text-2xl font-bold text-gray-900 dark:text-white">AI Real-Time Interview</h2>
                  <div className="text-sm font-semibold text-indigo-700 dark:text-indigo-300">
                    Question {currentQuestionIndex + 1} / {interviewQuestions.length}
                  </div>
                </div>

                {interviewerIntro && (
                  <div className="mb-4 p-4 rounded-lg bg-purple-50 dark:bg-purple-900/20 border border-purple-200 dark:border-purple-700">
                    <div className="text-sm font-semibold text-purple-800 dark:text-purple-300 mb-1">Interviewer Introduction</div>
                    <p className="text-sm text-purple-700 dark:text-purple-200">{interviewerIntro}</p>
                  </div>
                )}

                {interviewInsights && (
                  <div className="mb-4 p-4 rounded-lg bg-indigo-50 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-700">
                    <div className="text-sm text-indigo-800 dark:text-indigo-300 font-medium">
                      Interview depth: {interviewInsights.depth === 'deep' ? 'Deep' : 'Medium'}
                    </div>
                    {interviewInsights.skills.length > 0 && (
                      <div className="text-xs text-indigo-700 dark:text-indigo-400 mt-1">
                        Skill focus: {interviewInsights.skills.slice(0, 6).join(', ')}
                      </div>
                    )}
                  </div>
                )}

                {currentQuestion && (
                  <div className="space-y-4">
                    <div className="bg-gray-50 dark:bg-gray-900 rounded-lg p-5 border border-gray-200 dark:border-gray-700">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs uppercase tracking-wide font-semibold text-gray-500 dark:text-gray-400">{currentQuestion.topic}</span>
                        <span className={`text-xs px-2 py-1 rounded-full font-semibold ${currentQuestion.difficulty === 'deep' ? 'bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-300' : 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300'}`}>
                          {currentQuestion.difficulty}
                        </span>
                      </div>
                      {currentQuestion.source_area && (
                        <div className="text-xs text-gray-500 dark:text-gray-400 mb-2">Source: {currentQuestion.source_area}</div>
                      )}
                      <p className="text-gray-900 dark:text-gray-100 text-lg leading-relaxed">{currentQuestion.text}</p>
                    </div>

                    <div className="text-sm text-gray-600 dark:text-gray-400 font-medium">Time on this question: {questionTimeSec}s</div>

                    <textarea
                      value={currentAnswer}
                      onChange={(e) => setCurrentAnswer(e.target.value)}
                      placeholder="Use Start Mic and speak your answer. Live transcript appears here."
                      className="w-full min-h-[160px] p-4 rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 text-gray-800 dark:text-gray-100"
                    />

                    <div className="flex gap-3">
                      <button
                        onClick={isListening ? stopListening : startListening}
                        className={`px-5 py-3 rounded-lg font-semibold transition-colors ${isListening ? 'bg-red-600 text-white hover:bg-red-700' : 'bg-purple-600 text-white hover:bg-purple-700'}`}
                      >
                        {isListening ? 'Stop Mic' : 'Start Mic'}
                      </button>
                      <div className="text-sm self-center font-medium text-gray-600 dark:text-gray-300">
                        {speechSupported ? (isListening ? 'Listening... speak naturally.' : 'Microphone ready.') : 'Speech recognition not supported in this browser.'}
                      </div>
                    </div>

                    {micError && <div className="text-sm text-red-600 dark:text-red-400 font-medium">{micError}</div>}

                    {currentEvaluation && (
                      <div className={`p-4 rounded-lg border ${
                        currentEvaluation.verdict === 'Correct'
                          ? 'bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-700'
                          : currentEvaluation.verdict === 'Partially Correct'
                            ? 'bg-yellow-50 dark:bg-yellow-900/20 border-yellow-200 dark:border-yellow-700'
                            : 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-700'
                      }`}>
                        <div className="flex items-center justify-between mb-2">
                          <span className="font-semibold text-gray-900 dark:text-gray-100">Result: {currentEvaluation.verdict}</span>
                          <span className="font-bold text-gray-900 dark:text-gray-100">{currentEvaluation.score}/100</span>
                        </div>
                        <p className="text-sm text-gray-700 dark:text-gray-300 mb-2">{currentEvaluation.feedback}</p>
                        {currentQuestion.expected_answer && (
                          <div className="text-sm text-gray-700 dark:text-gray-300 mb-2">
                            <span className="font-semibold">Expected answer hint:</span> {currentQuestion.expected_answer}
                          </div>
                        )}
                        {currentEvaluation.missingPoints.length > 0 && (
                          <div className="text-sm text-gray-700 dark:text-gray-300">
                            <span className="font-semibold">Missing points:</span> {currentEvaluation.missingPoints.join(', ')}
                          </div>
                        )}
                      </div>
                    )}

                    <div className="flex gap-3">
                      {!currentEvaluation ? (
                        <button
                          onClick={submitCurrentAnswer}
                          className="flex-1 bg-green-600 text-white px-6 py-3 rounded-lg hover:bg-green-700 transition-colors font-semibold"
                        >
                          Submit Answer
                        </button>
                      ) : (
                        <button
                          onClick={goToNextAfterEvaluation}
                          className="flex-1 bg-emerald-600 text-white px-6 py-3 rounded-lg hover:bg-emerald-700 transition-colors font-semibold"
                        >
                          {currentQuestionIndex === interviewQuestions.length - 1 ? 'Finish Interview' : 'Next Question'}
                        </button>
                      )}
                      <button
                        onClick={() => {
                          if (window.speechSynthesis) {
                            window.speechSynthesis.cancel();
                            const u = new SpeechSynthesisUtterance(currentQuestion.text);
                            u.rate = 0.95;
                            window.speechSynthesis.speak(u);
                          }
                        }}
                        className="px-5 py-3 bg-indigo-100 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 rounded-lg hover:bg-indigo-200 dark:hover:bg-indigo-900/50 transition-colors font-semibold"
                      >
                        Replay Question
                      </button>
                    </div>
                  </div>
                )}
              </>
            ) : (
              <div className="space-y-4">
                <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Interview Completed</h2>
                <p className="text-gray-700 dark:text-gray-300">Great job. You completed a real-time AI-guided interview based on your resume profile.</p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div className="p-4 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-700">
                    <div className="text-sm text-green-700 dark:text-green-300">Questions Answered</div>
                    <div className="text-2xl font-bold text-green-800 dark:text-green-200">{answers.length}</div>
                  </div>
                  <div className="p-4 rounded-lg bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-700">
                    <div className="text-sm text-blue-700 dark:text-blue-300">Average Answer Length</div>
                    <div className="text-2xl font-bold text-blue-800 dark:text-blue-200">{avgAnswerLength}</div>
                  </div>
                  <div className="p-4 rounded-lg bg-purple-50 dark:bg-purple-900/20 border border-purple-200 dark:border-purple-700">
                    <div className="text-sm text-purple-700 dark:text-purple-300">Interview Depth</div>
                    <div className="text-2xl font-bold text-purple-800 dark:text-purple-200">{interviewInsights?.depth || 'medium'}</div>
                  </div>
                </div>
                <button
                  onClick={() => {
                    setInterviewQuestions([]);
                    setInterviewCompleted(false);
                    setAnswers([]);
                    setCurrentQuestionIndex(0);
                    setCurrentAnswer('');
                    setQuestionTimeSec(0);
                    setCurrentEvaluation(null);
                  }}
                  className="mt-2 px-6 py-3 bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-gray-100 rounded-lg hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors font-semibold"
                >
                  Close Interview Panel
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default ResumeOnlyScorer;

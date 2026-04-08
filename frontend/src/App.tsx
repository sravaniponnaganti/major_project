import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { GoogleOAuthProvider } from '@react-oauth/google';
import { ThemeProvider } from './contexts/ThemeContext';
import HomePage from './components/HomePage';
import RecruiterDashboard from './components/RecruiterDashboard';
import CandidateAccess from './components/CandidateAccess';
import ATSScorer from './components/ats-scorer';
import ResumeOnlyScorer from './components/resume-only-scorer';
import './App.css';

const GOOGLE_CLIENT_ID = process.env.REACT_APP_GOOGLE_CLIENT_ID || '';

function App() {
  const appRoutes = (
    <Router>
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 transition-colors duration-300">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/ats-score" element={<ATSScorer />} />
          <Route path="/resume-score" element={<ResumeOnlyScorer />} />
          <Route path="/recruiter" element={<RecruiterDashboard />} />
          <Route path="/candidate" element={<CandidateAccess />} />
        </Routes>
      </div>
    </Router>
  );

  if (!GOOGLE_CLIENT_ID) {
    console.warn(
      'Google OAuth disabled: REACT_APP_GOOGLE_CLIENT_ID is not set. ATS and non-Google flows will still work.'
    );

    return <ThemeProvider>{appRoutes}</ThemeProvider>;
  }

  return (
    <ThemeProvider>
      <GoogleOAuthProvider clientId={GOOGLE_CLIENT_ID}>
        {appRoutes}
      </GoogleOAuthProvider>
    </ThemeProvider>
  );
}

export default App;

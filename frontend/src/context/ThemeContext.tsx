import React, { createContext, useContext, useEffect, useState } from 'react';

export type ThemeMode = 'light' | 'dark';
export type UiLanguage = 'en' | 'hi' | 'mr';

interface ThemeContextValue {
  theme: ThemeMode;
  toggleTheme: () => void;
  reducedMotion: boolean;
  toggleReducedMotion: () => void;
  fontScale: 'normal' | 'large';
  toggleFontScale: () => void;
  language: UiLanguage;
  setLanguage: (lang: UiLanguage) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export const UI_COPY: Record<UiLanguage, Record<string, string>> = {
  en: {
    heroTitle: 'Your city. Your voice.',
    heroSub: 'Report local issues, track progress and help improve your neighbourhood.',
    reportCta: 'Report an Issue',
    trackCta: 'Track a Complaint',
    navHome: 'Home',
    navReport: 'Report an Issue',
    navTrack: 'Track Complaint',
    navMy: 'My Complaints',
    navCommunity: 'Community Issues',
    navHelp: 'Help & FAQs',
  },
  hi: {
    heroTitle: 'आपका शहर। आपकी आवाज़।',
    heroSub: 'स्थानीय नागरिक समस्याओं की रिपोर्ट करें, प्रगति ट्रैक करें और अपने मोहल्ले को बेहतर बनाएं।',
    reportCta: 'शिकायत दर्ज करें',
    trackCta: 'शिकायत ट्रैक करें',
    navHome: 'होम',
    navReport: 'शिकायत दर्ज करें',
    navTrack: 'शिकायत ट्रैक करें',
    navMy: 'मेरी शिकायतें',
    navCommunity: 'सामुदायिक मुद्दे',
    navHelp: 'सहायता व प्रश्न',
  },
  mr: {
    heroTitle: 'तुमचे शहर. तुमचा आवाज.',
    heroSub: 'स्थानिक नागरी समस्या नोंदवा, प्रगती तपासा आणि आपला परिसर सुधारण्यास मदत करा.',
    reportCta: 'तक्रार नोंदवा',
    trackCta: 'तक्रार ट्रॅक करा',
    navHome: 'मुख्यपृष्ठ',
    navReport: 'तक्रार नोंदवा',
    navTrack: 'तक्रार ट्रॅक करा',
    navMy: 'माझ्या तक्रारी',
    navCommunity: 'सार्वजनिक समस्या',
    navHelp: 'मदत व प्रश्न',
  },
};

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem('civicflow_theme');
    return saved === 'dark' ? 'dark' : 'light';
  });
  const [reducedMotion, setReducedMotion] = useState<boolean>(
    () => localStorage.getItem('civicflow_reduced_motion') === 'true'
  );
  const [fontScale, setFontScale] = useState<'normal' | 'large'>(() =>
    localStorage.getItem('civicflow_font_scale') === 'large' ? 'large' : 'normal'
  );
  const [language, setLanguageState] = useState<UiLanguage>(() => {
    const saved = localStorage.getItem('civicflow_lang');
    return saved === 'hi' || saved === 'mr' ? saved : 'en';
  });

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('dark', theme === 'dark');
    root.classList.toggle('reduced-motion', reducedMotion);
    root.style.fontSize = fontScale === 'large' ? '17px' : '16px';
    localStorage.setItem('civicflow_theme', theme);
    localStorage.setItem('civicflow_reduced_motion', String(reducedMotion));
    localStorage.setItem('civicflow_font_scale', fontScale);
  }, [theme, reducedMotion, fontScale]);

  const setLanguage = (lang: UiLanguage) => {
    setLanguageState(lang);
    localStorage.setItem('civicflow_lang', lang);
  };

  return (
    <ThemeContext.Provider
      value={{
        theme,
        toggleTheme: () => setTheme((t) => (t === 'light' ? 'dark' : 'light')),
        reducedMotion,
        toggleReducedMotion: () => setReducedMotion((r) => !r),
        fontScale,
        toggleFontScale: () => setFontScale((s) => (s === 'normal' ? 'large' : 'normal')),
        language,
        setLanguage,
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
};

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider');
  return ctx;
}

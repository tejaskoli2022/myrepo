import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../api';
import type { AuthUser, SystemInfo } from '../types';

interface AuthContextValue {
  user: AuthUser | null;
  authenticated: boolean;
  loading: boolean;
  demoMode: boolean;
  systemInfo: SystemInfo | null;
  refreshAuth: () => Promise<void>;
  refreshSystemInfo: () => Promise<void>;
  login: (email: string, password: string) => Promise<AuthUser>;
  register: (email: string, fullName: string, password: string) => Promise<AuthUser>;
  demoLogin: (email: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
  isStaff: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [demoMode, setDemoMode] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(true);
  const [systemInfo, setSystemInfo] = useState<SystemInfo | null>(null);

  const refreshSystemInfo = async () => {
    try {
      const info = await api.getSystemInfo();
      setSystemInfo(info);
      setDemoMode(info.demo_mode);
    } catch {
      // ignore startup hiccup
    }
  };

  const refreshAuth = async () => {
    try {
      const res = await api.getMe();
      setUser(res.user);
      setDemoMode(res.demo_mode);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    Promise.all([refreshAuth(), refreshSystemInfo()]);
  }, []);

  const login = async (email: string, password: string) => {
    const res = await api.login({ email, password });
    setUser(res.user);
    return res.user;
  };

  const register = async (email: string, fullName: string, password: string) => {
    const res = await api.register({ email, full_name: fullName, password });
    setUser(res.user);
    return res.user;
  };

  const demoLogin = async (email: string) => {
    const res = await api.demoLogin(email);
    setUser(res.user);
    return res.user;
  };

  const logout = async () => {
    await api.logout();
    setUser(null);
  };

  const isStaff =
    user !== null &&
    ['operator', 'department_officer', 'department_manager', 'admin'].includes(user.role);

  return (
    <AuthContext.Provider
      value={{
        user,
        authenticated: user !== null,
        loading,
        demoMode,
        systemInfo,
        refreshAuth,
        refreshSystemInfo,
        login,
        register,
        demoLogin,
        logout,
        isStaff,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
